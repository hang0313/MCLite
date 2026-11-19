"""网络请求 / 文件下载 / 哈希校验。"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

UA = "MCLiteLauncher/1.0 (+local)"
TIMEOUT = 30

_hdr = {"User-Agent": UA}


def _req(url: str, data: bytes | None = None, headers: dict | None = None,
         method: str | None = None) -> urllib.request.Request:
    h = dict(_hdr)
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    return req


def get_bytes(url: str, headers: dict | None = None, timeout: int = TIMEOUT) -> bytes:
    """下载并返回原始字节（用于图片等非 JSON 资源）。"""
    req = _req(url, None, headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def get_json(url: str, data: dict | None = None, headers: dict | None = None,
             timeout: int = TIMEOUT) -> dict:
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        headers = {**(headers or {}), "Content-Type": "application/json",
                   "Accept": "application/json"}
    req = _req(url, body, headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def get_json_allow_error(url: str, data: dict | None = None, headers: dict | None = None,
                         timeout: int = TIMEOUT) -> tuple[int, dict]:
    """返回 (status_code, body)。4xx 也当正常结果返回，用于 OAuth 轮询。"""
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        headers = {**(headers or {}), "Content-Type": "application/json",
                   "Accept": "application/json"}
    req = _req(url, body, headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8") or "{}")
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"error": str(e)}


def post_form(url: str, data: dict, headers: dict | None = None,
              timeout: int = TIMEOUT) -> tuple[int, dict]:
    """OAuth 端点通常使用 application/x-www-form-urlencoded。返回 (status, json)。"""
    body = urllib.parse.urlencode(data).encode("utf-8")
    h = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}
    if headers:
        h.update(headers)
    req = _req(url, body, h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw) if raw else {}
        except Exception:
            return e.code, {"error_description": raw[:400]}
    except Exception as e:
        return 0, {"error": str(e)}


def sha1_of(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def download(url: str, dest: Path, expected_sha1: str | None = None,
             retries: int = 3, timeout: int = 60,
             alts: list[str] | None = None, counter: "ByteCounter | None" = None) -> int:
    """下载到 .part 再改名，支持断点续传与备用源回退。

    - 已经存在且 sha1 对得上：直接跳过，返回 0
    - 存在但内容不对：删掉重下
    - alts：备用地址（镜像挂了回退官方源），每个文件都按 [主地址, 备用…] 依次试
    - counter：字节计数器，用于汇总整个批次的进度与速度
    返回 1 表示实际下载过，0 表示本来就完整。
    """
    dest.parent.mkdir(parents=True, exist_ok=True)

    if dest.exists():
        if not expected_sha1:
            return 0
        try:
            if sha1_of(dest) == expected_sha1:
                return 0
        except OSError:
            pass
        try:
            dest.unlink()
        except OSError:
            pass

    part = dest.with_name(dest.name + ".part")
    urls: list[str] = []
    for u in [url] + list(alts or []):
        if u and u not in urls:
            urls.append(u)

    last: Exception | None = None
    for attempt in range(retries):
        for u in urls:
            try:
                _stream(u, part, timeout, counter)
                if expected_sha1 and sha1_of(part) != expected_sha1:
                    try:
                        part.unlink()
                    except OSError:
                        pass
                    raise ValueError(f"sha1 不匹配: {dest.name}")
                os.replace(part, dest)
                return 1
            except Exception as e:  # noqa: BLE001
                last = e
        if attempt < retries - 1:
            time.sleep(0.4 * (attempt + 1))
    try:
        part.unlink()
    except OSError:
        pass
    raise RuntimeError(f"下载失败 {url} -> {dest} :: {last}")


def _stream(url: str, part: Path, timeout: int, counter: "ByteCounter | None") -> None:
    """把 url 写进 part，已有内容就发 Range 接着下。"""
    have = part.stat().st_size if part.exists() else 0
    req = _req(url)
    if have:
        req.add_header("Range", f"bytes={have}-")

    try:
        resp = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code == 416 and have:  # 断点位置越界，从头来
            try:
                part.unlink()
            except OSError:
                pass
            have = 0
            resp = urllib.request.urlopen(_req(url), timeout=timeout)
        else:
            raise

    code = getattr(resp, "status", 200)
    resumed = bool(have) and code == 206
    if have and not resumed:
        # 服务器不支持 Range，只能重头写
        have = 0
        if counter:
            counter.retreat(_peek_size(part))

    mode = "ab" if resumed else "wb"
    with resp, open(part, mode) as f:
        while True:
            chunk = resp.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            if counter:
                counter.add(len(chunk))


def _peek_size(p: Path) -> int:
    try:
        return p.stat().st_size
    except OSError:
        return 0


class ByteCounter:
    """跨线程累加已下载字节，并按 0.25 秒节流回调 (done, total, speed_bps)。"""

    def __init__(self, total: int, cb=None):
        self.total = max(0, total)
        self.done = 0
        self.cb = cb
        self.lock = threading.Lock()
        self.t0 = time.time()
        self._last = 0.0
        self._skipped = 0

    def add(self, n: int) -> None:
        if not self.cb:
            with self.lock:
                self.done += n
            return
        with self.lock:
            self.done += n
        self._maybe_emit()

    def retreat(self, n: int) -> None:
        with self.lock:
            self.done = max(0, self.done - n)

    def bump_skip(self, n: int) -> None:
        """已是完整文件时也要记入进度，否则百分比永远到不了头。"""
        with self.lock:
            self.done += n
            self._skipped += n
        self._maybe_emit()

    def _maybe_emit(self) -> None:
        now = time.time()
        if now - self._last < 0.25:
            return
        self._last = now
        with self.lock:
            done = self.done
        speed = done / max(0.001, now - self.t0)
        try:
            self.cb(done, self.total, speed)
        except Exception:  # noqa: BLE001
            pass

    def flush(self) -> None:
        if not self.cb:
            return
        with self.lock:
            done = self.done
        try:
            self.cb(done, self.total, 0.0)
        except Exception:  # noqa: BLE001
            pass


def download_batch(tasks: list[dict], workers: int = 16,
                   on_progress=None, on_error=None, on_bytes=None) -> tuple[int, list[str]]:
    """tasks: [{url, path, sha1, size, alts}]。返回 (成功数, 错误列表)。

    on_progress(done_files, total_files)：按文件数
    on_bytes(done_bytes, total_bytes, speed_bps)：按字节（有 size 时才准）
    """
    total = len(tasks)
    done = 0
    errors: list[str] = []
    lock = threading.Lock()

    total_bytes = sum(int(t.get("size") or 0) for t in tasks)
    counter = ByteCounter(total_bytes, on_bytes) if on_bytes else None

    def work(t):
        got = download(t["url"], Path(t["path"]), t.get("sha1"),
                       alts=t.get("alts"), counter=counter)
        if counter and got == 0:
            counter.bump_skip(int(t.get("size") or 0))

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(work, t): t for t in tasks}
        for fut in as_completed(futs):
            err = None
            try:
                fut.result()
            except Exception as e:  # noqa: BLE001
                err = str(e)
            with lock:
                done += 1
                if err:
                    errors.append(err)
                    if on_error:
                        on_error(err)
                if on_progress:
                    on_progress(done, total)
    if counter:
        counter.flush()
    return total - len(errors), errors

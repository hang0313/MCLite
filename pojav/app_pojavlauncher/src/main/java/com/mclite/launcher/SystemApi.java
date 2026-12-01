package com.mclite.launcher;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.util.List;
import java.util.Map;

/**
 * 系统 / 设置 / 任务队列接口：/api/status、/api/config、/api/tasks*、/api/java*。
 *
 * 这些接口是前端所有页面的公共入口，字段必须和 PC 版 launcher.py 一致，
 * 否则首页统计、设置页、任务浮窗都拿不到数据。
 */
public final class SystemApi implements Api.Module {

    @Override
    public Object get(String path, Map<String, String> q) throws Exception {
        if (path.equals("/api/status")) return status();
        if (path.equals("/api/tasks")) {
            JSONObject o = ok();
            o.put("tasks", new JSONArray(Launcher.get().tasks.list()));
            return o;
        }
        if (path.equals("/api/java")) {
            JSONObject o = ok();
            o.put("java", javaArray());
            return o;
        }
        return null;
    }

    @Override
    public Object post(String path, Map<String, String> q, JSONObject body,
                       byte[] raw, Map<String, String> headers) throws Exception {
        if (body == null) body = new JSONObject();
        if (path.equals("/api/config")) return saveConfig(body);
        if (path.equals("/api/tasks/cancel")) {
            JSONObject o = ok();
            o.put("ok", Launcher.get().tasks.cancel(body.optString("id", "")));
            return o;
        }
        if (path.equals("/api/tasks/clear")) {
            JSONObject o = ok();
            o.put("removed", Launcher.get().tasks.clearFinished());
            return o;
        }
        if (path.equals("/api/java/install")) {
            final int major = body.optInt("major", 21);
            return installJavaStream(major);
        }
        if (path.equals("/api/shutdown")) {
            // 手机上不真的退出（页面由 WebView 持有），只要前端收到 ok 即可
            return ok();
        }
        return null;
    }

    // ---------------- 首页状态 ----------------

    public JSONObject status() throws Exception {
        Launcher l = Launcher.get();
        JSONObject cfg = Config.load();
        JSONArray javaArr = javaArray();
        JSONArray vers = Mojang.installedVersions();
        JSONArray accts = Auth.listAccounts();
        File gd = Config.gameDir();

        JSONObject o = ok();
        o.put("gameDir", gd.getAbsolutePath());
        o.put("systemMc", l.platform.defaultGameDir().getAbsolutePath());
        o.put("systemMcExists", l.platform.defaultGameDir().isDirectory());
        o.put("java", javaArr);
        o.put("javaOk", javaArr.length() > 0);
        o.put("versions", vers);
        o.put("accounts", accts);
        o.put("config", cfg);
        o.put("played", vers);
        return o;
    }

    private JSONArray javaArray() {
        JSONArray arr = new JSONArray();
        List<JSONObject> list = Launcher.get().platform.javaList();
        if (list != null) for (JSONObject j : list) arr.put(j);
        return arr;
    }

    // ---------------- 设置 ----------------

    private JSONObject saveConfig(JSONObject body) throws Exception {
        Launcher l = Launcher.get();
        JSONObject patch = new JSONObject();
        if (body.optBoolean("useSystem", false)) {
            patch.put("game_dir", l.platform.defaultGameDir().getAbsolutePath());
        } else if (body.has("game_dir")) {
            String p = body.optString("game_dir", "").trim();
            if (!p.isEmpty()) {
                File dir = new File(p);
                if (!dir.isDirectory() && !dir.mkdirs()) {
                    throw new Exception("无法创建游戏目录：" + p);
                }
                if (!dir.canWrite()) {
                    throw new Exception("游戏目录不可写：" + p);
                }
                p = dir.getAbsolutePath();
            }
            patch.put("game_dir", p);
            if (!p.isEmpty()) l.platform.rememberGameDir(new File(p).getAbsolutePath());
        }
        for (String k : Config.KEYS) {
            if (body.has(k)) patch.put(k, body.get(k));
        }
        JSONObject cfg = Config.save(patch);
        l.ensureDirs();

        // 镜像开关同时作用于下载引擎（Downloads 是静态状态）
        com.mclite.mobile.Downloads.setMirror(!"mojang".equals(cfg.optString("mirror", "bmclapi")));
        com.mclite.mobile.Downloads.setMirrorBase("mojang".equals(cfg.optString("mirror", "bmclapi"))
                ? "" : cfg.optString("mirror_url", ""));

        JSONObject o = ok();
        o.put("config", cfg);
        o.put("status", status());
        return o;
    }

    // ---------------- Java 安装（流式，前端用 streamPost） ----------------

    private Api.Streamer installJavaStream(final int major) throws Exception {
        final String title = "Java " + major;
        final String taskId = Launcher.get().tasks.submit("java", title, new Tasks.Fn() {
            public JSONObject run(Tasks.Emitter e) throws Exception {
                Launcher.get().platform.javaInstall(major, e);
                JSONObject r = new JSONObject();
                r.put("major", major);
                return r;
            }
        });
        final Tasks tasks = Launcher.get().tasks;
        return new Api.Streamer() {
            public void run(Api.StreamEmitter out) throws Exception {
                int logSeen = 0;
                long lastPercent = -1;
                while (true) {
                    Tasks.Task t = tasks.get(taskId);
                    if (t == null) break;
                    JSONObject snap = t.asDict();
                    JSONArray logs = snap.optJSONArray("logs");
                    if (logs != null) {
                        for (int i = logSeen; i < logs.length(); i++) {
                            out.emit(new JSONObject().put("kind", "log")
                                    .put("message", logs.optString(i)));
                        }
                        logSeen = logs.length();
                    }
                    long pct = Math.round(snap.optDouble("percent", 0));
                    if (pct != lastPercent) {
                        lastPercent = pct;
                        out.emit(new JSONObject().put("kind", "progress")
                                .put("stage", snap.optString("stage"))
                                .put("percent", pct)
                                .put("done", snap.optLong("done"))
                                .put("total", snap.optLong("total")));
                    }
                    String st = snap.optString("status");
                    if ("success".equals(st)) {
                        out.emit(new JSONObject().put("kind", "done"));
                        return;
                    }
                    if ("error".equals(st)) {
                        throw new ApiException(snap.optString("error", "安装失败"));
                    }
                    if ("canceled".equals(st)) throw new ApiException("已取消");
                    Thread.sleep(350);
                }
            }
        };
    }

    static JSONObject ok() {
        JSONObject o = new JSONObject();
        try {
            o.put("ok", true);
        } catch (Exception ignored) { }
        return o;
    }
}

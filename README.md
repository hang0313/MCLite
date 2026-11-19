# MCLite 启动器

一个开源的《我的世界》(Minecraft) PC 版第三方启动器。纯 Python、**零第三方依赖**（核心启动器仅用标准库），界面用内嵌 WebView 渲染，界面清爽，下载飞快。

> ⚠️ 本启动器与 Mojang / Microsoft 无关，下载的是官方版本文件。所有游戏操作请遵守 Mojang 服务条款与当地法律。

---

## ✨ 功能特性

- **版本管理** —— 从 Mojang 版本清单挑版本下载，实时进度，断点续传。
- **高速下载** —— 默认走 BMCLAPI 国内镜像，失败自动回退官方源；批量并发（库 24 线程 / 资源 48 线程）＋ SHA1 校验＋ `.part` 断点续传。
- **补齐启动** —— 版本装了一半不用整版重装，一键「补齐并启动」，补完自动校验再进游戏。
- **整合包** —— 从 Modrinth 搜索、一键安装，`modrinth.index.json` 按清单并发下载每个模组并 SHA1 校验，路径穿越防漏洞。
- **模组管理** —— 扫描、启用/禁用、删除本地模组；站内搜索下载（Modrinth）。
- **基岩版** —— 附加包下载/导入、基岩版游戏本体下载、Java ↔ 基岩版地图转换器。
- **跨网络联机** —— 公网 IPv6 / IPv4 地址清单、UPnP 路由器端口映射、连通性测试、局域网扫描。
- **Java / 基岩互通** —— 自动下载服务端与 Geyser 组件开互通房间。
- **账号系统** —— 微软正版登录（Device Code Flow）、离线账号、Yggdrasil 外置登录（LittleSkin 等），支持自定义皮肤。
- **主题** —— 深色 / 浅色主题，配置持久化。

## 🖥️ 界面截图

| 启动器首页 | 整合包搜索 | 已安装整合包 |
|:---:|:---:|:---:|
| ![](预览图/0-启动器首页.png) | ![](预览图/1-整合包搜索.png) | ![](预览图/2-已安装整合包.png) |

| 浅色主题 | 跨网络联机 |
|:---:|:---:|
| ![](预览图/3-浅色主题.png) | ![](预览图/4-跨网络联机.png) |

## 📁 项目结构

```
启动器/
├── launcher.py      # 主程序：HTTP 服务 + 全部 API 路由（零第三方依赖）
├── desktop.py       # 桌面入口：原生 WebView 窗口（打包成 exe 用）
├── core/            # 核心业务模块
│   ├── auth.py      #   账号系统（微软正版 / 离线 / Yggdrasil）
│   ├── mojang.py    #   版本清单、安装、启动
│   ├── java.py      #   Java 运行时探测与自动下载
│   ├── mods.py      #   模组管理（Modrinth）
│   ├── modpack.py   #   整合包安装
│   ├── bedrock*.py  #   基岩版相关
│   ├── convert.py   #   Java ↔ 基岩 转换器
│   ├── wan.py       #   跨网络联机 / UPnP
│   ├── lan.py       #   局域网扫描
│   ├── crossplay.py #   Java/基岩互通
│   ├── tasks.py     #   后台任务管理
│   ├── net.py       #   网络工具（下载/校验/并发）
│   ├── yggdrasil.py #   Yggdrasil 外置登录
│   └── config.py    #   配置与路径管理
├── web/             # 前端（原生 HTML/CSS/JS，WebView 渲染）
├── 预览图/           # 界面截图
├── MCLite.spec      # PyInstaller 打包配置
├── 使用说明.txt      # 用户使用说明
└── 启动/打包 .bat    # 一键脚本
```

## 🚀 快速开始

**要求**：Python 3.10+（核心启动器零第三方依赖，无需 `pip install`）。

### 方式一：浏览器模式（开发 / 无需打包）

```bash
python launcher.py
```

会自动打开浏览器访问 `http://127.0.0.1:8722/`。加 `--no-browser` 可只启动服务不弹浏览器。

### 方式二：桌面模式（原生窗口）

```bash
pip install pywebview
python desktop.py
```

### 打包成单文件 exe

```bash
pip install pyinstaller pywebview
打包成exe.bat        # 或手动：python -m PyInstaller --onefile --windowed --add-data "web;web" desktop.py
```

产物在 `dist\MCLite.exe`，可任意移动，数据目录跟随 exe 走。

## ⚙️ 配置说明

所有配置保存在 `data/config.json`，首次运行自动生成。关键项：

| 配置 | 说明 |
|:---|:---|
| `game_dir` | 游戏根目录（留空使用自带的 `data/game`） |
| `client_id` | 微软登录用的 Azure 应用 ID（需自行注册并申请白名单） |
| `memory` | 默认分配内存（MB） |
| `mirror` | 下载源：`bmclapi`（默认，国内镜像）/ 官方 |
| `auto_java` | 缺匹配 Java 时自动下载官方运行时 |

> **关于微软正版登录**：由于 Mojang 要求应用 ID 白名单，本项目**不内置** Client ID。如需使用微软正版登录，请在 [aka.ms/mce-reviewappid](https://aka.ms/mce-reviewappid) 提交申请，并在「设置 → 微软应用 Client ID」填入自己的应用 ID。离线账号与 Yggdrasil 外置登录开箱即用。

## 🤝 贡献

欢迎提 issue 与 Pull Request，详见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 📄 许可证

[MIT](LICENSE) © 2026 MCLite Contributors

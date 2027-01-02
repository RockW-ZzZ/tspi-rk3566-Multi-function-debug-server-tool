# 泰山派 RK3566 多功能调试工具

本项目采用泰山派 RK3566，搭配立创 3.1 英寸 MIPI 屏幕和立创 4G-HUB 扩展板，支持网络调试、USB 调试、终端调试、Docker、文件管理等功能。

Used tspi RK3566, paired with the Lc 3.1-inch MIPI screen and the Lc 4G-HUB expansion board, can handle network debugging, USB debugging, terminal debugging,docker, file management, and more.

简体中文 · [English](readme_en.md)

> [!WARNING]
> **目前所有版本均为 UI 测试版本，不具备完整功能。** 包括 R1.1、R1.2 及当前主分支。部分页面用于验证交互，部分操作仅通过模拟测试。请勿将测试版用于生产或依赖它保存唯一一份数据。

**本项目完全使用 GPT 模型维护。** 代码、测试和文档的维护流程见 [AI 维护指南](agent.md)。本项目的原创内容采用 [MITNC-1.0](#项目许可)。

触屏可完成串口调试和烧录，也可将板子用作电脑的虚拟键鼠。电脑通过 OTG 或局域网连接，可查看并操作实际屏幕，也可在浏览器中管理容器。

**当前开发基线**　R1.2 · Ubuntu Server 22.04.5 ARM64 · Linux 6.1.141 · LVGL 9.0.0

**验证硬件**　RK3566 · 2 GB 内存 · 16 GB eMMC · 256 GB exFAT TF 卡 · 480 × 800 触屏

[固件账号与密码](#固件账号与密码) · [Web 管理](#web-管理) · [系统软件组成结构](#系统软件组成结构) · [功能清单](#功能清单) · [UI 页面结构](#ui-页面结构) · [上手使用](#上手使用) · [外壳渲染图](#外壳渲染图) · [物料清单](BOM.md) · [仓库目录结构](#仓库目录结构) · [验证记录](docs/VALIDATION.md)

## 功能清单

按[触屏首页](#触屏菜单)和 [Web 管理页签](#web-管理功能)分类列出。所有版本均为 UI 测试版，具体条件见[功能说明](docs/FEATURES.md)和[验证记录](docs/VALIDATION.md)。

### 触屏菜单

| 首页菜单 | 功能与入口 | 验证范围 |
| --- | --- | --- |
| 1 · 串口助手 | 以 `usb0 CH343` 等名称选择端口，切换波特率，收发 HEX，写入 TF 日志。屏幕键盘提供 0–9、A–F、退格和清空 | 虚拟串口和键盘测试通过。多种实物转换器待测 |
| 2 · 网络 | 百兆以太网、Wi-Fi、OTG、EC20 拨号与接口流量、网络共享文件夹（Samba）、Tailscale、Ping / 延迟、公网及局域网测速 | 实测有线直连、EC20、Wi-Fi、Windows OTG 和四个公网节点。持续有线传输出现 CRC 错误，跨网通信待验证 |
| 3 · 串口烧录 | 选择 ESP32-S3、CH584M 或 CH585，读取 TF 上的镜像后确认烧录。后两者共用协议，分别选型 | 协议模拟通过，实物写入待测 |
| 4 · 终端 | 本地 Bash、USB 键盘、屏幕键盘、14 / 17 / 20 / 24 四档字号、结束会话清屏。右下角「局域网」显示 SSH 与网页地址 | 实板验证屏幕键盘、字号和清屏。USB 实物键盘待测 |
| 5 · Docker | 触屏查看容器状态、日志、启停和重启。网页管理员可直接调用本机 Docker Engine API | 实板测试容器生命周期，Edge 测试管理员接口 |
| 6 · 物联网 | [Modbus RTU](docs/USAGE.md#modbus-rtu) 主站读写、整帧解析与模拟从机。支持 03、04、06、10，七种数据类型，可选字节序 | 实板解析和虚拟串口回环通过。外接仪表与 RS-485 总线待测 |
| 7 · 文件管理 | 插入 U 盘或 USB 移动硬盘后自动尝试挂载。eMMC、TF、USB 分区和网络共享文件夹同栏，显示盘名和容量，长名称自动滚动。可打开文本、PDF、Office 正文、图片和静音视频。支持跨盘复制粘贴、删除确认、权限提醒和 USB 卸载 | FAT32 U 盘实测自动挂载、浏览和卸载。移动硬盘实物待测 |
| 8 · 浏览器 | 默认打开 [zcj.world](https://zcj.world/)，支持自定义网址、网页输入、下载和最近 100 条历史记录 | 实板验证主页、历史记录与下载。文件在 `/home/nas/Downloads/Browser` |
| 9 · 虚拟键鼠 | OTG 同时提供触控板、屏幕键盘和网卡。支持三键、滚轮、拖动、输入预览、快捷键、组合键锁定及 F1–F12 | Windows 实板识别三种设备。Ubuntu 通过隔离输入测试，实体直连待测 |
| 10 · AI | OpenCode、Codex 各看最近 30 个会话的状态及输入、输出、思考、缓存读取 Token。新建或继续对话，随时筛选、手输或切换模型。键盘、中英混说或英语录入，可查账户余额 | 有语音配置时默认云端优先，失败回退本地，可切换仅本地。已验证实板离线样音和独立计数，真实麦克风和云端计费调用待测 |
| 11 · 系统设置 | 本地时间到秒，自动与手动校时，深色、米白和粉色，四向旋转，语言切换，TF 挂载和格式化，系统日志，固件更新，手动备份和恢复 | 实测切换配色与启动恢复、校时、早期 R1.2 TF 写入及系统备份。未执行真实回退 |
| 12 · 系统资源 | CPU 与 GPU 占用率、SoC 与 GPU 实时温度（每秒刷新，显示至 0.1 ℃）、GPU 频率、内存、eMMC、TF、实时网速和开机时长。首页无操作 60 秒进入，触摸返回 | 实测闲置进入，模拟触摸返回 |

**电脑没有键鼠时**　用数据线把泰山派 OTG 口接到电脑。点首页「虚拟键鼠」，看到「已连接」即可滑动移动指针、轻触单击，或点「屏幕键盘」输入。顶部预览本机发送的字符。点加大的 BS 退格，点「清空」只清除本机预览。点「快捷键」使用常用组合，点「锁定组合」可连续复用修饰键。Web 镜像遮挡输入框，只有板上触摸能发送键鼠操作。关闭 OTG 会同时断开键鼠和网卡。向上滑动首页可找到「系统设置」。详见[虚拟键鼠](docs/USAGE.md#虚拟键鼠)。

**外接存储**　把 U 盘或移动硬盘接到 USB HOST。打开「文件管理」，竖屏左右滑动顶部按钮栏，横屏上下滑动左栏。点击盘名直接浏览，在分区根目录点「卸载」并确认。多分区盘请逐个卸载后再拔出。Windows 共享与系统更新仍使用 TF 卡。详见[文件管理](docs/USAGE.md#文件管理)。

**首页与物联网**　竖屏每行三个等大按钮，系统资源排在最后。在触屏或 Web 的「物联网」中选择串口和 Modbus RTU 工作模式。网页支持[独立操作](docs/USAGE.md#web-物联网)，无需打开屏幕镜像。寄存器地址从 0 开始，数量按 16 位寄存器计算，`long` 使用 64 位有符号整数。详见[读写示例](docs/USAGE.md#modbus-rtu)和[浏览器说明](docs/USAGE.md#浏览器)。

**有线与蜂窝网络**　板载网口开机限制为 10/100 Mbps 自动协商。网线直连时，两端可以使用链路本地地址。进入「网络 → EC20 · 4G」手动拨号，触屏和 Web 都能查看蜂窝接口的累计收发与速率。计数来自接口，重建接口或重启可能归零。详见[蜂窝网络](docs/USAGE.md#ec20-蜂窝网络)。

**网络测试方法**　「网络 → Ping / 延迟」可切换网关、谷歌、百度、阿里云和 GitHub。点「输入 IP / 域名」弹出键盘。每次发 5 包，显示最小、平均、最大延迟、波动与丢包。测试优先选用有线接口，未接网线时使用已连接的 Wi-Fi。点「网络测速 → 测速服务器」切换 Cloudflare、上海电信、昆山杜克大学、南京航空航天大学。局域网可指定同网段 iperf3 服务器。

**快捷入口**　开机 10 秒内选择中文或英文，超时默认中文。首页 OTG 地址卡片直达网卡设置，TF 卡片直达文件目录。菜单尺寸固定，超出一屏可上下滚动，长文本自动横向滚动。

### Web 管理功能

[连接与登录](#web-管理)后，顶部显示可用内存、eMMC 和 TF 卡空间，可刷新状态或打开网页终端。下表按工作台的页签顺序排列。

| Web 页签 | 可以做什么 | 权限与操作提示 |
| --- | --- | --- |
| 设备管理 | 查看主机、内核、负载、运行时间和触屏状态，手动校时、采用电脑时区，进入系统服务和日志 | 启停触屏服务、切换开机自启需要管理员权限。停用触屏后 Web 和 SSH 仍可用 |
| 网络 | 查看接口、网关和流量，测试 Ping、延迟、公网及局域网速度，设置 OTG 的 RNDIS 或 NCM 模式，管理 EC20 拨号并查看接口名、收发累计、合计及实时速率 | Wi-Fi 扫描与连接通过「同步屏幕」操作。关闭 OTG 会断开 USB 会话和虚拟键鼠 |
| Tailscale | 打开官方授权页，查看版本、虚拟 IP、设备名和在线设备数，允许或阻止入站访问，关闭服务或退出账号 | 需要管理员权限。关闭保留登录，退出账号后需要重新授权 |
| 屏幕 | 同步实板画面，点击、滚动、暂停、继续或唤醒屏保。旋转后点击位置同步调整 | 需要触屏服务运行。共享密码和授权二维码会被遮挡。点击虚拟键鼠不会向电脑发送输入 |
| 串口助手 | 按芯片名选择串口，设置波特率，打开或关闭端口，收发文本或 HEX，查看收发计数，启停 TF 记录 | 与触屏共用串口。记录需要可写的 TF 卡 |
| 物联网 | Modbus RTU 主站读写、完整 HEX 帧解析、模拟从机启停、预置及监视寄存器。支持 03、04、06、10、七种类型与可选字节序 | 登录后可用。与触屏共用串口和模拟寄存器，写入需确认。解析无需接线 |
| AI | 分开查看 OpenCode、Codex 的会话和用量。保存多组 OpenCode 接口、密钥、模型、上下文、输入输出类型与思考强度，选择当前配置，恢复官方登录。另设语音转写和余额查询，支持 APIKEY.FAN、MiMo、DeepSeek 官方与自定义 HTTPS 接口 | 用 `nas` 登录。网页任务框控制 OpenCode 只读任务，网页终端支持两种完整 TUI。模型、转写、余额的 URL 和密钥明文显示，官方访问令牌按账号点开查看 |
| 数据文件 | 查看分区、卡号、挂载状态及共享路径，一键挂载、格式化为 exFAT、预览目录和校验固件 | 格式化需输入卡号末四位，会清空分区。目录预览只读，复制和删除请到「屏幕 → 文件管理」，更新、备份和恢复请到「系统设置 → 固件更新」 |
| Docker | 管理容器、镜像、网络和卷，查看日志和详情，启停、重启或删除资源，使用模板或直接发送 Engine API 请求 | 需要管理员权限，操作可影响整台主机。详见 [Docker 管理员接口](#docker-管理员接口) |

## UI 渲染图

以下为 ARM64 触屏程序在离线环境渲染的首页菜单，按深色、米白和粉色排列。米白与粉色使用黑字。

<table>
<tr><th>竖屏 · 深色</th><th>竖屏 · 米白</th><th>竖屏 · 粉色</th></tr>
<tr><td><img src="docs/images/home.png" width="245" alt="竖屏 · 深色"></td><td><img src="docs/images/home-ivory.png" width="245" alt="竖屏 · 米白"></td><td><img src="docs/images/home-pink.png" width="245" alt="竖屏 · 粉色"></td></tr>
</table>

<table>
<tr><th>横屏 · 深色</th><th>横屏 · 米白</th><th>横屏 · 粉色</th></tr>
<tr><td><img src="docs/images/home-landscape.png" width="312" alt="横屏 · 深色"></td><td><img src="docs/images/home-landscape-ivory.png" width="312" alt="横屏 · 米白"></td><td><img src="docs/images/home-landscape-pink.png" width="312" alt="横屏 · 粉色"></td></tr>
</table>

## UI 页面结构

触屏共有 **46 个页面**，含语言选择、首页和确认页。下图按主要入口排列，括号内标出复用入口或操作。网页工作台另列。

```text
开机选择语言（10 秒后默认中文）
↓
调试工作台（首页）
├── OTG 虚拟网卡（首页地址卡片，网络页也可进入）
│   └── 关闭 OTG（确认断开）
├── 串口助手
│   ├── HEX 发送
│   └── 日志监控 → 系统日志（DEBUG 串口）
├── 网络
│   ├── 以太网、地址、测试接口和网关
│   ├── Wi-Fi 设置 → 扫描、选网、屏幕键盘输入
│   ├── Tailscale → 登录、访问控制、关闭或退出确认
│   ├── Ping / 延迟 → 切换目标或输入 IP / 域名
│   ├── 网络测速 → 公网节点或局域网服务器输入
│   ├── 网络共享文件夹 → Samba 凭据（与文件管理、TF 卡管理共用）
│   ├── EC20 蜂窝网络 → 接口流量 / 确认拨号 / 断开
│   └── OTG 网卡 → OTG 虚拟网卡
├── 串口烧录（ESP32-S3 / CH584M / CH585）→ 确认烧录
├── 终端（本地 Bash）
│   ├── USB 键盘 / 屏幕键盘 / 会话控制
│   └── 局域网（SSH 和网页终端地址）
├── Docker（容器切换、状态、日志、启动、停止、重启）
├── 物联网 → Modbus RTU
│   ├── 主站 → 参数 / 读取 / 确认写入 / 收发记录
│   ├── 解析帧 → 输入完整 HEX 帧 → CRC 校验及解码
│   └── 模拟从机 → 设置数值 / 启停 / 寄存器监视
├── 文件管理
│   ├── eMMC / TF 卡 / USB 分区 → 浏览、打开预览、复制、粘贴和确认删除
│   ├── USB 分区根目录 → 卸载 → 确认
│   └── 网络共享文件夹 → 查看凭据后返回原目录
├── 浏览器 → 网址 / 前进后退 / 主页 / 网页输入 / 下载 / 历史记录与清空确认
├── 虚拟键鼠
│   ├── 触控板 → 移动、单击、左中右键、拖动、滚动
│   └── 屏幕键盘 → 输入预览、加大 BS、清空、字符、符号、方向键、锁定组合、快捷键、Fn 功能键
├── AI
│   ├── OpenCode / Codex → 会话翻页 / 状态 / Token 用量
│   ├── 新建会话 / 当前对话 → 云端优先或仅本地 → 中英混说 / English / 键盘 → 确认发送
│   ├── 对话顶部「切换模型」→ 刷新 / 输入模型（筛选或使用）/ 恢复默认
│   ├── 余额 → APIKEY.FAN / MiMo / DeepSeek / 自定义
│   └── 终端
├── 系统设置
│   ├── 界面配色（深色 / 米白 / 粉色）
│   ├── 联网校时（点按后立即同步）
│   ├── 语言（复用开机选择页，无倒计时）
│   ├── 屏幕旋转（选择方向 → 预览 → 保留或恢复）
│   ├── 系统日志（内核消息 / DEBUG 串口）
│   ├── TF 卡管理（一键挂载、格式化、网络共享文件夹、串口助手）
│   ├── 终端 → 本地 Bash
│   └── 固件更新（向上滑动）
│       ├── 校验固件 → 确认系统更新
│       ├── 手动备份 → 仅系统 / 含用户数据
│       └── 恢复固件 → 校验备份 → 确认恢复
├── 系统资源（也可由首页闲置 60 秒进入，触摸任意位置返回）
└── 首页底栏 TF 卡片 → 文件管理的 TF 根目录
```

## 系统软件组成结构

系统运行在泰山派 RK3566 的 eMMC 上。屏幕上的本地终端通过板内伪终端连接 Bash，断网也可以使用。Web 管理通过 Cockpit 登录，和触屏操作同一块板。

```mermaid
flowchart TB
    local["3.1 英寸触屏 / USB 键盘"] --> ui["LVGL 9.0.0 · tspi-panel"]
    pc["Windows / 局域网浏览器"] -->|HTTPS 9090| web["Cockpit 工作台"]
    web -->|实时画面与输入| ui
    web --> cli["tspi-ctl"]
    ui -->|仅本机触摸| hid["USB HID 键盘与鼠标"]
    ui --> rtu["tspi-modbus · 串口主站、模拟从机和帧解析"]
    cli -->|modbus| rtu
    ui --> browser["tspi-browser · WebKitGTK + Xvfb"]
    browser --> downloads["eMMC · Downloads/Browser"]
    ui --> core["tspi-core · hub.py"]
    cli --> core
    ui --> net["tspi-network.socket"]
    web -->|管理员认证| net
    net --> wifi["NetworkManager · Wi-Fi"]
    net --> vpn["tailscaled · 内建 TUN"]
    core --> tests["netcheck.py · Ping / curl / iperf3"]
    ui --> work["tspi-work · nas 用户"]
    work --> tty["PTY / Bash / pyte"]
    work --> fs["eMMC、TF 和 USB 文件管理"]
    fs --> viewer["只读查看器 · Pillow / Poppler / FFmpeg"]
    work --> agent["tspi-agent · 会话、模型选择与配置"]
    web --> agent --> oc["OpenCode CLI / SQLite"]
    tty --> oc
    web --> shellai["Cockpit 网页终端"]
    shellai --> oc
    shellai --> codex["Codex CLI / SQLite / JSONL"]
    agent --> codex
    ui -->|仅本机触摸录音| voice["tspi-voice · ALSA / FFmpeg / SenseVoiceSmall 本地转写"]
    voice -->|云端优先| asr["tspi-asr · 可选 HTTPS 语音服务"]
    agent --> billing["独立余额查询 · 手动刷新"]
    voice -->|文字草稿| ui
    udev["USB 存储热插拔"] --> usb["tspi-usb@ · 每个分区独立挂载"]
    usb --> fs
    work -->|容器操作| ctl["tspi-control · 按需启动"]
    core --> ctl
    core --> ports["USB 串口、烧录、日志、EC20"]
    ctl --> svc["OTG、挂载、校时、备份与更新"]
    ctl --> docker["Docker Engine / containerd / runc"]
    web -->|管理员认证| api["engine.py · Docker HTTP API"]
    api -->|本地 Unix 套接字| docker
    pc -->|SMB| smb["Samba · TF 共享"]
    smb --> tf["TF 卡 /data"]
    fs --> tf
    svc -->|签名更新与恢复| recovery["recovery · boot / rootfs"]
    os["Ubuntu Server 22.04.5 ARM64 · Linux 6.1.141"] --> ui
    os --> core
    os --> docker
```

以下源码路径相对于 [firmware/tspi-terminal](firmware/tspi-terminal/)。

| 组件 | 运行位置与职责 | 主要文件 |
| --- | --- | --- |
| 触屏 | `tspi-panel` 使用 `tspi` 账号访问帧缓冲和输入设备，负责旋转、双语、屏保和网页镜像 | `src/view.c`、`work.inc`、`console.inc`、`mirror.c` |
| 调试后台 | `tspi-core` 管理串口、外接芯片烧录、设备状态和日志 | `linux/hub.py`、`isp.py`、`tspi-ctl` |
| 物联网 | `tspi-modbus.socket` 按需启动 Modbus RTU 进程，独占所选串口，主站和模拟从机互斥 | `src/modbus.inc`、`web/modbus.js`、`linux/modbus.py` |
| 浏览器 | `tspi-browser.socket` 按需启动独立 WebKitGTK 和 Xvfb 服务，使用锁定账号 `tspi-browser`，下载保存至 eMMC | `src/browser.inc`、`linux/browser.py` |
| 文件与终端 | `tspi-work.socket` 按需启动普通用户服务，用 Linux 权限控制文件读写。终端运行交互式 Bash | `linux/workbench.py`、`workfiles.py`、`usbdrive.py`、`viewer.py` |
| AI 助手 | `tspi-agent` 以 `nas` 身份分别管理 OpenCode 2.7.0 与 Codex CLI 0.180.0 的屏幕任务、模型选择和统计。`tspi-voice` 录音及本地转写，`tspi-asr` 负责可选云端请求 | `src/ai.inc`、`linux/agent.py`、`ledger.py`、`voice.py`、`speech.c`、`cloud_asr.py`、`balances.py`、`web/agent.js` |
| 系统操作 | `tspi-control.socket` 按请求启动特权服务。校验参数后处理挂载、校时、容器、固件等操作 | `linux/control.py`、`disk.py`、`backup.py`、`upgrade.py` |
| Web 工作台 | Cockpit 负责登录、管理员认证和网页终端。自定义工作台提供九个页签 | `web/index.html`、`app.js`、`network.js`、`screen.js`、`modbus.js`、`agent.js`、`engine.js` |
| 容器 | Docker Engine、containerd、runc，开机启动。触屏控制现有容器，网页提供管理员 API | `desktop-deps.sh`、`linux/engine.py` |
| 网络管理 | 本机套接字管理无线配置和 Tailscale，网络测试由后台绑定物理接口执行 | `src/net.inc`、`linux/wireless.py`、`tailnet.py`、`netcheck.py` |
| 虚拟键鼠 | Linux USB gadget 将 HID 键盘、相对鼠标和 RNDIS 或 NCM 网卡组合到同一根 OTG 数据线 | `src/hid.inc`、`linux/otg.py`、`hid-module.sh` |
| 网络与数据 | NetworkManager、systemd-networkd、ModemManager、OpenSSH、Samba 和 systemd-timesyncd | `linux/otg.py`、`tspi-cell`、`share.py`、`80-tspi-time.conf` |
| 启动与更新 | Rockchip 启动链、Linux 内核、设备树、Ubuntu 根文件系统和独立 recovery | `board.sh`、`pack.sh`、`linux/recovery-*` |

## 固件账号与密码

> 下表是本项目 R1.2 基础镜像的**出厂默认值**。用户可根据实际使用情况自行修改密码。出厂密码已公开，建议首次启动时先通过 OTG 直连改密，再接入共享网络。已修改过的设备请使用实际密码。完整重装可能恢复出厂值。

| 使用场景 | 用户名 | 出厂密码 | 登录说明 |
| --- | --- | --- | --- |
| 普通系统账号、SSH、Cockpit | `nas` | `123123` | 本地终端也以此用户运行，Cockpit 管理员认证使用此账号的系统密码 |
| 系统管理员、SSH | `root` | `123123` | 本版允许 root 通过 SSH 登录。工作台的网页登录只允许 nas |
| Windows 访问 TF 共享 | `nas` | 每台设备随机生成 8 位数字 | 在实板「文件管理 → 网络共享文件夹」查看，网页镜像会遮挡 |
| Docker 管理 | 复用 Cockpit 的 `nas` | 没有独立密码 | 在 Cockpit 顶栏切换到管理员权限后使用 |

**共享密码变更**　旧版设备首次启动新版 Samba 时会替换原共享密码，之后重启保持不变。请完整输入 8 位数字，包括开头的零。Windows 若仍使用旧密码，请先断开共享，清除该设备保存的凭据，再用新密码连接。

**修改密码**　在 Windows 通过 `ssh nas@192.168.7.2` 登录后按需执行下面的命令。修改系统密码不会同步更改 Samba 密码。

```bash
passwd                                     # 修改 nas 的系统密码
sudo passwd root                           # 修改 root 的系统密码
sudo /usr/local/libexec/tspi/share.py reset  # 重新生成 Samba 密码
```

<details>
<summary>固件中的 31 个锁定账号</summary>

以下系统和服务账号均已锁定密码登录，没有可用的初始密码。锁定并不表示空密码。无需用这些账号登录。

- 基础系统包括 `daemon`、`bin`、`sys`、`sync`、`games`、`man`、`lp`、`mail`、`news`、`uucp`、`proxy`、`www-data`、`backup`、`list`、`irc`、`gnats`、`nobody`。
- 系统服务包括 `systemd-network`、`systemd-resolve`、`messagebus`、`systemd-timesync`、`_apt`、`sshd`、`_rpc`、`uuidd`、`statd`、`avahi`。
- 工作台服务包括 `cockpit-ws`、`cockpit-wsinstance`、`tspi`、`tspi-browser`。

以上仅涵盖固件自带的 Linux 账号。后续自建用户、容器内账号及镜像仓库凭据由用户自行管理。

</details>

## Web 管理

![Web 管理首页 · 中文](docs/images/web-home-zh.png)

1. **连接设备**　Windows 通过 OTG 直连时打开 [https://192.168.7.2:9090/tspi](https://192.168.7.2:9090/tspi)。在同一局域网时，把地址换成板端的有线或 Wi-Fi 地址。在触屏「终端 → 局域网」查看 SSH 和网页地址。
2. **登录**　首次访问时核对设备与 HTTPS 证书。使用上表的 `nas` 和实际系统密码登录。若进入 Cockpit 概览，在侧栏选择「调试工作台 / Workbench」。
3. **取得管理权限**　执行 Docker 管理等操作前，点 Cockpit 顶栏的「被限制的访问」，按提示认证。看到「管理员权限」后回到「Docker」，点「连接管理接口」。完成后可在顶栏退出管理权限并注销。

**使用 AI**　用 `nas` 配置所选工具，点「AI → OpenCode 或 Codex → 新建会话」。先看「云端优先」或「仅本地」，再点「中英混说」或「English」录音。每段最长 20 秒。云端模式在停止录音后上传音频，失败时在板上重试。点「发送」才把确认过的文字交给聊天模型。固件不预置用户配置，未设置转写服务时直接使用本地模型。

**切换对话模型**　在「新建会话」或「当前对话」顶部点「切换模型」。点选列表中的模型，或点「输入模型」筛选、直接使用完整 ID。切换会保留草稿和上下文，正在生成的回答继续使用原模型，下一条消息才切换。OpenCode 和 Codex 各自独立。「恢复默认」使用当前工具的原配置。详见[屏幕操作](docs/USAGE.md#切换对话模型)。

**网页多接口与明文凭据**　用 `nas` 打开「AI → 新增接口」，填写备注、URL、Key 和模型，点「保存并启用」。最多保存 100 组，每次使用其中一组。点「设为当前」切换 OpenCode 的默认接口。Codex 继续使用自身配置。

**打开网页 AI 页会明文显示聊天、云端转写和余额查询的密钥。** 「官方登录」可按账号查看访问令牌。请先修改公开的出厂密码，限制管理页面的访问范围，避免在共享屏幕或录屏时打开此页。详见[凭据与切换说明](docs/USAGE.md#多接口与明文凭据)。

**余额**　在网页「AI → 余额查询」单独配置各账户，触屏点「AI → 余额」手动查询。通过中转站使用 DeepSeek 模型时，请选实际服务商。APIKEY.FAN 需要有余额权限的独立 Usage API Key。MiMo 可在查询设置中填入同一账户的语音 API Key。模型名不会决定账单来源。

**中文显示**　AI 对话和终端支持 UTF-8。实板已逐字验证 GB2312 全部 7,445 个字符。串口与文本预览优先按 UTF-8 解码，失败再尝试国标编码。部分复杂文字和组合表情仍可能显示不完整。

用 `nas` 登录「AI → 网页终端」，输入 `opencode` 或 `codex` 可打开完整交互界面。板载终端输入 `opencode` 默认进入文本模式，`/exit` 返回 Bash。详见[配置和使用说明](docs/USAGE.md#ai)。

各页签的操作和权限见 [Web 管理功能](#web-管理功能)。

### 异地访问

先更换出厂密码，再从「网络 → Tailscale」扫码，或在网页 Tailscale 页使用管理员权限打开官方授权链接。首次连接阻止入站，确认网络中的访问规则后按需开启。出厂不绑定账号，不发布子网或出口路由。「关闭 Tailscale」停止服务并取消自启，保留登录。内核保留 TUN 支持，关闭后不再有 `tailscale0`。操作详见[使用说明](docs/USAGE.md)。

### Docker 管理员接口

网页通过 Cockpit 管理员会话，在板端经 `/run/docker.sock` 直接调用 Docker Engine API。**能使用这个管理接口的用户可以控制整台主机。** 请限制管理网络的访问范围。固件没有把 Docker 的 TCP 管理端口开放给局域网。

在页面下方选择请求方法并填写本机 API 路径。例如选 `GET`，填 `/version`，请求内容留空，点击「执行请求」可查看版本。用 `GET` 请求 `/containers/json?all=1` 可列出全部容器。修改请求会显示确认框，确认前核对对象和内容。

接口支持普通 HTTP 请求和 JSON 请求体，单次响应上限 8 MiB。二进制上传、持续日志流和交互式 `exec` 请使用 Cockpit 网页终端中的 Docker CLI。详见 [Docker Engine API](https://docs.docker.com/reference/api/engine/) 和 [Docker 守护进程访问说明](https://docs.docker.com/engine/security/protect-access/)。

## 上手使用

1. **确认系统包。** R1.2 当前为 UI 测试版。整包与签名文件仅在本地验证，未发布 Release。请按[验证记录](docs/VALIDATION.md)核对源码提交和整包摘要。
2. **Windows 直连。** 用数据线连接 OTG 口，电脑网卡保持自动获取 IPv4。首页点 OTG，确认板端 `192.168.7.2`、电脑 `192.168.7.1`。PowerShell 执行 `ssh nas@192.168.7.2`，或打开[网页工作台](https://192.168.7.2:9090/tspi)。首次连接核对身份并修改初始口令。
3. **调整屏幕。** 在「系统设置 → 屏幕旋转」选择方向，点「保留方向」。点「系统资源」可主动查看屏保。只有首页会自动进入，轻触屏幕即可返回。
4. **访问 TF 卡。** 先在「系统设置 → TF 卡管理」挂载，再打开「文件管理 → 网络共享文件夹」。Windows 文件资源管理器输入 `\\192.168.7.2\TF`，使用 `nas` 和屏幕上的独立共享密码。
5. **升级前备份。** 首次从 R1.1 刷入整包会覆盖 eMMC。通过 TF 更新时，将同一版本的 `update.img` 和 `update.json` 放在 TF 卡根目录的 `img-update` 文件夹中。请先阅读[安装、操作和备份说明](docs/USAGE.md)。

## 外壳渲染图

**当前版 R7** 在上盖靠近天线的一侧为 3.1 英寸屏幕板的麦克风 MIC2 增加了收音孔。外侧孔径为 Ø2.20 mm，内侧渐扩至 Ø4.20 mm。深灰色 MIC 和橙色圆环直接印在上盖上。

<table>
<tr><th>R7 · 正面与进风端</th><th>R7 · 麦克风开孔和 UV 直印标识</th></tr>
<tr>
<td><img src="hardware/R7/r7-front.png" width="430" alt="R7 正面与进风端"></td>
<td><img src="hardware/R7/r7-mic.png" width="430" alt="R7 麦克风开孔和 UV 直印标识"></td>
</tr>
</table>

<details>
<summary>查看网口侧与三件式外壳分解图</summary>

<img src="hardware/R7/r7-lan.png" width="430" alt="R7 后侧天线与网口">
<img src="hardware/R7/r7-parts.png" width="430" alt="R7 上盖、中框和底座分解图">

</details>

| 用途 | 加工文件 | 选用说明 |
| --- | --- | --- |
| 首次制作 R7 | [全套打印与 UV 加工包](hardware/R7/TSPI-31-R7-Print-UV.zip) | 上盖、底座和一体中框各 1 件，配套六面 UV 图纸 |
| 已有 R6，增加收音孔 | [R7 上盖升级包](hardware/R7/TSPI-31-R7-Upgrade.zip) | 只换上盖，保留中框、底座、风扇及五金。上盖顶面和后沿均使用 R7 图纸 |
| R6 归档 | [R6 原版资料](hardware/R6/README.md) · [R6 加工包](hardware/R6/TSPI-31-R6-Print-UV.zip) | 无麦克风孔，供原版复打或比对 |

[装配手册 PDF](hardware/R7/TSPI_R7_Assembly_Manual.pdf) · [整壳 STEP](hardware/R7/TSPI_R7_Shell.step) · [分件 STEP](hardware/R7/01_STEP) · [六面 UV 图纸](hardware/R7/03_UV) · [UV 定位图](hardware/R7/R7_UV_Position.pdf) · [加工说明与校验清单](hardware/R7/README.md)

裸壳尺寸为 96 × 67 × 44.664 mm。合壳前先插入 TF 卡，检查屏窗和接口间隙。MIC2 位于屏幕板背面，排线和胶带应避开孔下方及板边的收音通路。图中屏显为示意，实际装配、拾音和风扇底噪仍需样机验证。

## 物料清单

| 主要板件 | 单台用量 | 立创商城料号 |
| --- | --- | --- |
| 泰山派 4G-USB HUB 扩展板 | 1 套 | [C22440611](https://item.szlcsc.com/24087156.html) |
| 3.1 英寸 MIPI 触摸屏扩展板 | 1 片 | [C42388916](https://item.szlcsc.com/44319751.html) |
| 泰山派 RK3566 2 GB + 16 GB | 1 套 | [C19273641](https://item.szlcsc.com/20558171.html) |

全套共 16 项。另有 EC20、TF 卡、39 Pin 同向排线、IPEX 转 SMA 线、4G 和 Wi-Fi 天线、5 V 风扇、铜柱和紧固件。风扇使用 4 颗 M3 × 15 mm 平头螺丝和 4 个 M3 六角螺母。单台数量见 [BOM.md](BOM.md)，装配顺序见 [R7 装配手册](hardware/R7/TSPI_R7_Assembly_Manual.pdf)。

## 仓库目录结构

```text
tspi-rk3566-Multi-function-debug-server-tool/
├── README.md                       项目入口、功能状态与页面导航
├── readme_en.md                    英文说明与英文 UI 渲染图
├── BOM.md                          板件、线材、紧固件、用量和料号
├── agent.md                        统一维护入口、构建与验证流程
├── LICENSE                         MITNC-1.0 项目许可
├── .gitattributes                  文本换行与二进制文件规则
├── .gitignore                      排除 SDK、固件、缓存和私有文件
├── docs/
│   ├── images/                     12 张中英文菜单图与 2 张 Web 首页图
│   ├── FEATURES.md                 功能和使用条件
│   ├── USAGE.md                    安装、直连、调试和升级
│   ├── MAINTENANCE.md              维护与故障排查
│   ├── BUILD.md                    编译、签名与本地归档
│   └── VALIDATION.md               实板和模拟验证记录
├── firmware/
│   ├── git-nas/                    复用的 Cockpit 配置
│   ├── phase2/                     打包清单与外设配置
│   ├── tspi-terminal/
│   │   ├── src/                    LVGL、语言、屏幕镜像与旋转、资源采样、图标与字库
│   │   ├── linux/                  设备后台、Modbus RTU、浏览器、AI、文件预览、容器、OTG、共享与更新
│   │   ├── units/                  systemd 服务与套接字
│   │   ├── web/                    Cockpit 工作台、Docker 管理、屏幕控制和双语词表
│   │   ├── tests/                  布局、触摸、资源、后台和模拟测试
│   │   ├── tools/                  字形和图标生成、浏览器依赖校验
│   │   ├── licenses/               第三方许可
│   │   ├── CMakeLists.txt          触屏与测试构建入口
│   │   ├── hid-module.sh           用配套内核构建 USB HID 功能模块
│   │   ├── tailscale-deps.sh       ARM64 组网组件与出厂服务状态
│   │   ├── desktop-deps.sh         Docker 与终端依赖安装
│   │   ├── agent-deps.sh           安装并校验 OpenCode V2 与 Codex ARM64
│   │   ├── voice-deps.sh           安装混合语音模型、运行库与 Unicode 字库
│   │   └── *.sh、terminal.config   板级配置、编译、安装和打包
│   └── *.sh、nas.config            基础工作区、安装与恢复配置
├── hardware/
│   ├── R7/                         当前版，新增屏幕板麦克风收音孔
│   │   ├── 01_STEP/                上盖、底座、中框
│   │   ├── 03_UV/                  六个表面的直印 DXF
│   │   └── 整壳 STEP、装配手册、定位图、全套包、上盖升级包与校验清单
│   └── R6/                         无麦克风孔的原版外壳归档
└── tools/                          固件分卷还原、双语渲染图导出、文档检查
```

[编译说明](docs/BUILD.md) · [维护与恢复](docs/MAINTENANCE.md) · [第三方许可](firmware/tspi-terminal/licenses) · [项目许可](LICENSE)

SDK、官方资料、签名私钥及现场配置均不入库。`output/`、`release/` 和 `temp/` 仅用于本地构建与验证。

## 项目许可

本项目有权授权的原创代码、文档和外壳设计采用 [MIT + NO CLAUDE License（MITNC-1.0）](LICENSE)，标识为 `LicenseRef-MITNC-1.0`。这是一份源码可用许可，未获 OSI 开源认证。

- 符合许可条件的使用者可以使用、修改、分发和销售。许可第 2 条明确排除 Anthropic, PBC 及条款定义的相关方。
- 复制或分发全部或实质部分时，请保留版权声明、许可声明和第 2 条。再分发、再许可及衍生作品须继续遵守该条款。详细条件以仓库中的 [LICENSE](LICENSE) 为准。
- 既有版本请查阅对应提交的许可文件。第三方组件继续适用各自条款，包括 [LVGL](firmware/tspi-terminal/licenses/LVGL.txt)、[Noto Sans SC](firmware/tspi-terminal/licenses/NotoSansSC-OFL.txt) 和 [DejaVu Sans Mono](firmware/tspi-terminal/licenses/DejaVu.txt)。

[MITNC-1.0 上游原文](https://github.com/the-shop/mitnc/blob/ae1b101db4b537710ae8634c95a265a903932d22/versions/MITNC-1.0/LICENSE)

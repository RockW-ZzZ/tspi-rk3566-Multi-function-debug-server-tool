# 泰山派 RK3566 多功能调试工具

> [!WARNING]
> **目前所有版本均为 UI 测试版本，不具备完整功能。** 包括 R1.1、R1.2 及当前主分支。部分页面用于验证交互，部分操作仅通过模拟测试。请勿将测试版用于生产或依赖它保存唯一一份数据。

**本项目完全使用 GPT 模型维护。** 代码、测试和文档的维护流程见 [AI 维护指南](agent.md)。本项目的原创内容采用 [MITNC-1.0](#项目许可)。

用立创泰山派 1M、3.1 英寸 MIPI 触屏和 4G-USB HUB 扩展板搭建便携调试终端。可以在板上查看串口和系统日志，用一根 Type-C 数据线连接 Windows，也可以从电脑管理 TF 卡中的调试文件。

**当前开发基线**　R1.2 · Ubuntu Server 22.04.5 ARM64 · Linux 6.1.141 · LVGL 9.0.0

**验证硬件**　RK3566 · 2 GB 内存 · 16 GB eMMC · 256 GB exFAT TF 卡 · 480 × 800 触屏

[功能清单](#功能清单) · [UI 页面结构](#ui-页面结构) · [上手使用](#上手使用) · [外壳渲染图](#外壳渲染图) · [物料清单](BOM.md) · [仓库目录结构](#仓库目录结构) · [验证记录](docs/VALIDATION.md)

## UI 渲染图

<table>
<tr><th>首页</th><th>系统资源屏保</th><th>系统设置</th><th>屏幕旋转</th></tr>
<tr>
<td><img src="docs/images/home.png" width="210" alt="竖屏首页，系统资源位于系统设置左侧"></td>
<td><img src="docs/images/resources.png" width="210" alt="CPU、GPU、内存、系统盘、TF 卡、实时网速和开机时长"></td>
<td><img src="docs/images/time.png" width="210" alt="系统设置中的校时、磁盘和屏幕旋转"></td>
<td><img src="docs/images/rotation.png" width="210" alt="四种屏幕方向"></td>
</tr>
</table>

<table>
<tr><th>横屏首页</th><th>横屏资源监控</th></tr>
<tr>
<td><img src="docs/images/home-landscape.png" width="430" alt="800 × 480 横屏九宫格首页"></td>
<td><img src="docs/images/resources-landscape.png" width="430" alt="横屏双栏资源页"></td>
</tr>
</table>

<table>
<tr><th>OTG 直连</th><th>HEX 发送</th><th>系统日志</th><th>TF 数据盘</th></tr>
<tr>
<td><img src="docs/images/otg.png" width="210" alt="OTG 网卡与 SSH 地址"></td>
<td><img src="docs/images/hex.png" width="210" alt="十六进制触屏键盘"></td>
<td><img src="docs/images/logs.png" width="210" alt="内核日志和 DEBUG 串口切换"></td>
<td><img src="docs/images/storage.png" width="210" alt="TF 卡挂载与共享入口"></td>
</tr>
</table>

横屏首页和资源页取自实板，横屏图已转正。其他页面由同一套 LVGL 界面渲染，日志使用模拟环境数据。网络地址、资源占用和可用操作随设备状态变化。

<table>
<tr><th>串口烧录</th><th>固件更新</th><th>手动备份</th><th>恢复固件</th></tr>
<tr>
<td><img src="docs/images/isp.png" width="210" alt="选择 ESP32-S3、CH584M 或 CH585 和串口"></td>
<td><img src="docs/images/update.png" width="210" alt="从 img-update 目录校验整包"></td>
<td><img src="docs/images/manual-backup.png" width="210" alt="仅系统和含用户数据两种手动备份"></td>
<td><img src="docs/images/restore.png" width="210" alt="从本机 TF 备份恢复"></td>
</tr>
</table>

首页的「串口烧录」用于外接芯片。升级泰山派请打开「系统设置」，向上滑到「固件更新」。卡片保持现有尺寸，超出一屏的菜单可上下滑动，网页镜像可用滚轮。

### 开机语言与网页操作

<table>
<tr><th>实板语言选择</th><th>Windows Edge 中的实时屏幕</th></tr>
<tr>
<td><img src="docs/images/language.png" width="430" alt="开机时显示简体中文和 English 两个选项，倒计时 10 秒"></td>
<td><a href="docs/images/screen-en.png"><img src="docs/images/screen-en.png" width="430" alt="英文网页工作台通过 Cockpit 查看和点击泰山派实板画面"></a></td>
</tr>
</table>

每次开机可选「简体中文」或「English」，**10 秒未选自动进入中文**。也可在「系统设置 → 语言」随时切换。超出可用宽度的文字会在原位置往返滚动。

登录网页工作台，打开「屏幕 / Screen」即可查看并点击实板画面。画面会随设备旋转，点击会操作真实设备。Samba 密码只在本机显示。[操作说明](docs/USAGE.md) · [中文网页实测图](docs/images/screen-zh.png)

## 功能清单

下表列出当前代码提供的操作及验证范围。**已实测**仅表示对应操作在列出的硬件上通过，不代表整项功能已经验收。详见[功能说明](docs/FEATURES.md)和[实板记录](docs/VALIDATION.md)。

| 功能 | 当前可以做什么 | 验证范围及限制 |
| --- | --- | --- |
| 中英文界面 | 开机选择语言，设置中随时切换。触屏与工作台共用词条，长文本按像素宽度滚动 | 两种语言各测 26 页 × 4 个方向，倒计时和滚动通过自动化测试 |
| 网页屏幕 | 通过 Cockpit 查看、点击、暂停和恢复实板画面，按缩放比例映射坐标 | Windows Edge 经 OTG 实测，屏幕页需触屏服务运行。停止预览不影响设备 |
| 屏幕旋转 | 选择 0°、90°、180°、270°，切换布局和触摸坐标。预览 15 秒，确认后记住方向 | 实板显示与模拟触摸已测，四向手指操作待复核 |
| 系统资源屏保 | CPU 和 GPU 使用率、芯片温度、GPU 频率、内存、系统盘、TF 卡、上下行网速和开机时长 | 实板已测首页闲置 60 秒进入。触摸返回通过模拟输入测试 |
| 串口助手 | 识别端口及芯片，选择波特率，按 8N1 收发，显示 RX/TX 计数，记录到 TF 卡 | 伪终端已测，CH343、FT232 等实物识别及收发待测 |
| HEX 键盘 | 触屏输入 0–9、A–F，支持清空、退格，单次发送 1–16 字节。网页可切换文本和 HEX | 键盘与端口绑定已测，奇数位不能发送 |
| 系统日志 | 查看内核消息或已打开串口的数据，暂停、翻页、继续 | 内核日志已实测。原始 DEBUG 输出需要外接 USB-UART，不能追溯接入前的字节 |
| OTG 虚拟网卡 | RNDIS / NCM、DHCP、板端和电脑地址、手动关闭、开机恢复 | Windows 两种模式及 SSH 已实测，关闭会断开本链路 |
| 网络测试与校时 | 查看有线地址、速率和网关，测有线网关延迟。用命令行配置 Wi-Fi，联网自动校时，也可在系统设置或网页手动校时。当地时间显示到秒，OTG 登录时同步电脑时区 | 实测 Wi-Fi 重连、自动校时及触屏和网页手动校时。有线网口出现初始化超时，待排查 |
| EC20 蜂窝网络 | 模块和信号检测、确认拨号、断开、网页流量计数 | 默认不拨号。需模块、SIM 和 APN，实物待测 |
| TF 数据盘 | 单卷 exFAT、FAT 或 ext4 一键挂载，绑定后开机挂载，可确认格式化为 exFAT | 实卡挂载及重启已测。格式化只在模拟卡测试，会清空目标卷 |
| 网络共享 | 在屏幕查看独立 Samba 密码和访问路径，Windows 读写已挂载的 TF 卡 | 实板 SMB 读写已测。密码页 45 秒后自动离开 |
| 串口烧录 | ESP32-S3、CH584M、CH585 单独选型，经 USB 串口检查目标并写入、校验 | 已通过模拟测试，三种目标板均待实刷 |
| 固件更新 | 从 TF 卡根目录 `img-update` 校验签名整包，进入 recovery 更新泰山派 | 已实测写入和读回，会覆盖系统盘。具体版本见[验证记录](docs/VALIDATION.md) |
| 手动备份与恢复 | 可选「仅系统」或「含用户数据」，空间不足时弹窗终止。本机校验后可恢复 | **无自动备份，文件不加密**。仅系统备份与校验已实测，回退写入仅模拟验证 |
| 远程终端与服务器 | SSH、Cockpit 网页终端、服务和日志入口，查看运行时间与磁盘，启停触屏服务和切换自启 | SSH 与 Cockpit 连通性已测，完整网页登录及管理流程待测 |
| 文件管理 | 触屏管理 TF 数据盘，网页只读预览指定目录，文件传输走 SMB | 网页每个目录最多列出 50 个常规文件 |
| 工业协议 | 提供 Modbus RTU 操作提示，可用网页串口发送手工构造的完整帧 | 尚无自动组帧、CRC 计算和协议解析 |

## UI 页面结构

触屏共有 **26 个页面**，含语言选择、首页和确认页。下图按主要入口排列，括号内标出复用入口或操作。网页工作台另列。

```text
开机选择语言（10 秒后默认中文）
↓
调试工作台（首页）
├── OTG 虚拟网卡（首页地址卡片，网络测试也可进入）
│   └── 关闭 OTG（确认断开）
├── 串口助手
│   ├── HEX 发送
│   └── 日志监控 → 系统日志（DEBUG 串口）
├── 网络测试
│   ├── EC20 蜂窝网络 → 确认拨号
│   └── OTG 网卡 → OTG 虚拟网卡
├── 串口烧录（ESP32-S3 / CH584M / CH585）→ 确认烧录
├── 远程终端（访问地址、SSH 端口、查看网络）
├── 服务器（运行时间、可用内存、系统盘、数据盘、网页终端、系统日志）
├── 工业协议（Modbus RTU 手工发帧提示）
├── 文件管理（复用 TF 数据盘操作）
├── 系统资源（也可由首页闲置 60 秒进入，触摸任意位置返回）
├── 系统设置
│   ├── 联网校时（点按后立即同步）
│   ├── 语言（复用开机选择页，无倒计时）
│   ├── 屏幕旋转（选择方向 → 预览 → 保留或恢复）
│   ├── 系统日志（内核消息 / DEBUG 串口）
│   ├── 数据盘 → TF 数据盘
│   ├── 网页终端 → 远程终端
│   └── 固件更新（向上滑动）
│       ├── 校验固件 → 确认系统更新
│       ├── 手动备份 → 仅系统 / 含用户数据
│       └── 恢复固件 → 校验备份 → 确认恢复
└── TF 数据盘（首页底栏，固件更新也可进入）
    ├── 格式化 TF 卡（确认清除）
    ├── 网络共享（查看路径和独立密码）
    └── 串口助手
```

网页工作台的四个页签分别是「设备管理」「屏幕」「串口助手」「数据文件」。触屏和网页共用设备后台，停止触屏服务后仍可通过 SSH 管理。

## 上手使用

1. **先看系统版本。** 本仓库提供源码、文档和外壳加工资料。固件、签名清单和分卷仅本地归档，未发布 GitHub Release。最新本地整包为 `49f1666`，包含手动校时、串口烧录、手动备份与恢复和滚动菜单。早期整包的版本号也为 R1.2，须按[验证记录](docs/VALIDATION.md)区分，勿混用签名清单。
2. **Windows 直连。** 用数据线连接 OTG 口，电脑网卡保持自动获取 IPv4。首页点 OTG，确认板端 `192.168.7.2`、电脑 `192.168.7.1`。PowerShell 执行 `ssh nas@192.168.7.2`，或打开[网页工作台](https://192.168.7.2:9090/tspi)。首次连接核对身份并修改初始口令。
3. **调整屏幕。** 在「系统设置 → 屏幕旋转」选择方向，点「保留方向」。点「系统资源」可主动查看屏保。只有首页会自动进入，轻触屏幕即可返回。
4. **访问 TF 卡。** 先挂载，再打开「TF 数据盘 → 网络共享」。Windows 文件资源管理器输入 `\\192.168.7.2\TF`，使用 `nas` 和屏幕上的独立共享密码。
5. **升级前备份。** 首次从 R1.1 刷入整包会覆盖 eMMC。通过 TF 更新时，将同一版本的 `update.img` 和 `update.json` 放在 TF 卡根目录的 `img-update` 文件夹中。请先阅读[安装、操作和备份说明](docs/USAGE.md)。

## 外壳渲染图

<table>
<tr><th>R6 正面与进风端</th><th>R6 后侧与网口端</th></tr>
<tr>
<td><img src="docs/images/r6-front.png" width="430" alt="R6 外壳屏窗、前 USB 槽和进风格栅"></td>
<td><img src="docs/images/r6-lan.png" width="430" alt="R6 后侧天线、OTG、USB 和网口位置"></td>
</tr>
</table>

<details>
<summary>查看上盖、中框和底座的分件渲染图</summary>

<img src="docs/images/r6-parts.png" width="550" alt="R6 三件式外壳分解图">

</details>

外壳单独编号为 **R6**，裸壳尺寸约 96 × 67 × 44.664 mm。图中屏幕内容用于外观示意，实际界面见上方 UI 渲染图。装壳前先插 TF 卡。请在加工前核对屏窗、接口和装配间隙，实物装配尚未完成验证。

[装配手册 PDF](hardware/R6/TSPI_R6_Assembly_Manual.pdf) · [整壳 STEP](hardware/R6/TSPI_R6_Shell.step) · [分件 STEP](hardware/R6/01_STEP) · [六面 UV 文件](hardware/R6/03_UV) · [打印与 UV 加工包](hardware/R6/TSPI-31-R6-Print-UV.zip) · [加工说明](hardware/R6/README.md)

## 物料清单

| 主要板件 | 单台用量 | 立创商城料号 |
| --- | --- | --- |
| 泰山派 4G-USB HUB 扩展板 | 1 套 | [C22440611](https://item.szlcsc.com/24087156.html) |
| 3.1 英寸 MIPI 触摸屏扩展板 | 1 片 | [C42388916](https://item.szlcsc.com/44319751.html) |
| 泰山派 RK3566 2 GB + 16 GB | 1 套 | [C19273641](https://item.szlcsc.com/20558171.html) |

全套共 16 项。另有 EC20、TF 卡、39 Pin 同向排线、IPEX 转 SMA 线、4G 和 Wi-Fi 天线、5 V 风扇、铜柱和紧固件。单台数量见 [BOM.md](BOM.md)，装配顺序见 [R6 装配手册](hardware/R6/TSPI_R6_Assembly_Manual.pdf)。

## 仓库目录结构

```text
tspi-rk3566-Multi-function-debug-server-tool/
├── README.md                       项目入口、功能状态与页面导航
├── BOM.md                          板件、线材、紧固件、用量和料号
├── agent.md                        GPT 维护指南与验证流程
├── AGENTS.md                       Codex 自动读取的维护入口
├── LICENSE                         MITNC-1.0 项目许可
├── .gitattributes                  文本换行与二进制文件规则
├── .gitignore                      排除 SDK、固件、缓存和私有文件
├── docs/
│   ├── images/                     UI 截图与 R6 外壳渲染图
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
│   │   ├── linux/                  设备后台、OTG、TF、共享与更新
│   │   ├── units/                  systemd 服务与套接字
│   │   ├── web/                    Cockpit 工作台、屏幕控制和双语词表
│   │   ├── tests/                  布局、触摸、资源、后台和模拟测试
│   │   ├── tools/                  字形、图标生成工具
│   │   ├── licenses/               第三方许可
│   │   ├── CMakeLists.txt          触屏与测试构建入口
│   │   └── *.sh、terminal.config   板级配置、编译、安装和打包
│   └── *.sh、nas.config            基础工作区、安装与恢复配置
├── hardware/R6/
│   ├── 01_STEP/                    上盖、底座、中框
│   ├── 03_UV/                      六个表面的直印 DXF
│   └── 整壳 STEP、装配手册、定位 PDF、加工包与校验清单
└── tools/recover.py                校验并还原本地固件分卷
```

[编译说明](docs/BUILD.md) · [维护与恢复](docs/MAINTENANCE.md) · [第三方许可](firmware/tspi-terminal/licenses) · [项目许可](LICENSE)

SDK、官方资料、签名私钥及现场配置均不入库。`output/`、`release/` 和 `temp/` 仅用于本地构建与验证。

## 项目许可

本项目有权授权的原创代码、文档和外壳设计采用 [MIT + NO CLAUDE License（MITNC-1.0）](LICENSE)，标识为 `LicenseRef-MITNC-1.0`。这是一份源码可用许可，未获 OSI 开源认证。

- 符合许可条件的使用者可以使用、修改、分发和销售。许可第 2 条明确排除 Anthropic, PBC 及条款定义的相关方。
- 复制或分发全部或实质部分时，请保留版权声明、许可声明和第 2 条。再分发、再许可及衍生作品须继续遵守该条款。详细条件以仓库中的 [LICENSE](LICENSE) 为准。
- 既有版本请查阅对应提交的许可文件。第三方组件继续适用各自条款，包括 [LVGL](firmware/tspi-terminal/licenses/LVGL.txt) 和 [Noto Sans SC](firmware/tspi-terminal/licenses/NotoSansSC-OFL.txt)。

[MITNC-1.0 上游原文](https://github.com/the-shop/mitnc/blob/ae1b101db4b537710ae8634c95a265a903932d22/versions/MITNC-1.0/LICENSE)

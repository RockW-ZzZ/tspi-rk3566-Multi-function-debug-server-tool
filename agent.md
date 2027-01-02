# GPT 维护指南

开始工作前先阅读根目录的 `agent.md`。这里是项目统一的维护入口，代码位置、构建与测试方法、设备操作边界及交付流程均在此维护。

本项目完全使用 GPT 模型维护。这里记录在泰山派 RK3566 调试工具仓库里改代码、验证和交付的方法。向用户汇报时使用中文，区分已经实现、模拟通过、实板通过和尚未验证的部分。

## 开始一次维护

1. 在仓库根目录运行下面的只读检查。以 Git 顶层目录和远端为准，工作目录名称可能沿用更名前的旧名称。保留用户已有的修改，尤其是硬件文件和未提交的调试代码。

   ```bash
   git rev-parse --show-toplevel
   git remote get-url origin
   git status --short --branch
   git log -1 --oneline
   ```

2. 核对维护对象为 [RockW-ZzZ/tspi-rk3566-Multi-function-debug-server-tool](https://github.com/RockW-ZzZ/tspi-rk3566-Multi-function-debug-server-tool)。主分支为 `main`。以此仓库为源码基准，编译机的临时副本用于构建。不要改到旧 NAS 工程、共享 SDK 或其他板型。
3. 先读 [README](README.md) 的功能表和页面树，再查 [验证记录](docs/VALIDATION.md)。按任务选择[使用说明](docs/USAGE.md)、[维护说明](docs/MAINTENANCE.md)、[构建说明](docs/BUILD.md)或 [R7 加工说明](hardware/R7/README.md)。记录准备测试的提交和设备版本。

**当前状态**　R1.2，所有版本均为 UI 测试版本，不具备完整功能。目标为泰山派 1M RK3566、3.1 英寸 DSI 触屏、Ubuntu 22.04.5 ARM64、Linux 6.1.141、LVGL 9.0.0。实测配置为 2 GB 内存和 16 GB eMMC。硬件外壳当前版为 R7，R6 在原目录归档。

## 文档管理

本文件统一管理仓库中的全部文档。以实际代码、构建清单和验证记录为准。修改功能时按下表更新关联文档和图片，清理已经失效的说明及无人引用的旧截图。保留仍适用的兼容条件、恢复方法和验证边界。工作区里的固件与用户备份单独保管。

| 维护对象 | 内容与同步触发条件 |
| --- | --- |
| [README.md](README.md) 与 [readme_en.md](readme_en.md) | 中英文功能清单分为触屏十二个菜单和 Web 九个页签，按实际显示顺序列出。Web 页签名取自 `web/index.html` 和 `web/en.json`，标明管理员权限和需要转到屏幕操作的功能。两种语言的入口、操作、状态、账号、Web 页签、系统软件、目录树和许可证一致。UI 图片各用对应语言，外壳共用同一套图。两份说明互链。 |
| [功能说明](docs/FEATURES.md) 与 [使用说明](docs/USAGE.md) | 路径、按钮、默认行为、输入格式、失败提示、前提和数据风险。按屏幕和 Web 实际操作复核。 |
| [构建](docs/BUILD.md) 与 [维护](docs/MAINTENANCE.md) | 依赖、脚本、内核选项、服务、权限、刷写、故障定位和恢复流程。修改部署方式或服务接口时同步。 |
| [验证记录](docs/VALIDATION.md) | 记录当前源码提交、固件摘要、是否刷入、模拟与实板范围和未覆盖项。替换过期结论，保留影响当前升级的事实。 |
| [物料清单](BOM.md)、[R7 说明](hardware/R7/README.md) 与 [装配手册](hardware/R7/TSPI_R7_Assembly_Manual.pdf) | 料号、数量、尺寸和接线随硬件同步。打印说明、定位 PDF、STEP、DXF、加工包及摘要按同一外壳版次维护，不按库存改选型。 |
| [R6 外壳归档](hardware/R6/README.md) | 保留 R6 的原路径、模型、加工包和校验清单，供无麦克风孔的旧版复打。新订单和上盖升级使用 R7。 |
| [渲染图](docs/images) | 只提交 14 张 UI 图。首页菜单按两种语言 × 三种配色 × 横竖两个方向导出 12 张，另取中英文 Web 设备管理首页各一张。每份 README 仅引用本语言 7 张。当前外壳渲染图保存在 `hardware/R7/`，其余界面截图只留本地。使用同一构建的原始帧，导出命令见 `docs/BUILD.md`。Web 图只取工作台首页内容，保留真实布局，核对浏览器语言、设备标识和授权状态。现场截图避免设备标识、凭据、授权二维码和串口数据。 |
| [项目许可](LICENSE) 和 [第三方许可](firmware/tspi-terminal/licenses) | 变更授权或引入组件时核对来源和适用条款，保留原许可文本。 |
| 本文件及新增文档 | 流程、覆盖范围变化或新增文档时先更新本表。避免建立第二份维护入口。 |

文档检查在仓库根目录执行 `python3 tools/check_docs.py` 和 `git diff --check`，再查看两份 README 的表格、页面树、双语配图和相对链接。脚本不代替人工核对设备行为。

本地整包按 `output/R1.2-UI-<源码提交>/` 区分。新克隆不含固件。检查实际板卡时核对运行内核、文件摘要和日志，不能仅凭 R1.2 名称判断功能。

## 从需求定位代码

下表的相对路径以 [firmware/tspi-terminal/](firmware/tspi-terminal/) 为起点。

| 修改内容 | 主要入口 | 需要一起检查 |
| --- | --- | --- |
| 新增触屏页面 | `src/view.h` 的页面枚举、`src/view.c` 的标题、布局、事件和返回路径 | `src/main.c` 遍历到 `COUNT`，检查标题和图标索引、触摸区域、横竖屏、页面树和截图 |
| 屏幕和触控 | `linux/tspi-panel` 寻找帧缓冲和输入设备，`src/main.c` 驱动刷新，`src/rotation.c` 旋转像素与坐标 | `units/tspi-panel.service`、`tests/rotation.c`，同时验证 16 位和 32 位帧缓冲、行跨度、局部刷新 |
| 资源屏保 | `src/resources.c` 采样，`src/view.c` 负责空闲计时、显示和唤醒 | `tests/resources.c` 和 `tests/rotation.c`，检查 GPU 节点缺失、网卡热插拔、计数器重置、TF 缺卡 |
| 串口、HEX 和日志 | `linux/hub.py` 管理端口、芯片名、收发与日志，`src/view.c` 处理键盘 | `web/app.js`、`tests/keypad.c`、`tests/test.py`，保持设备路径和显示名称分离，避免占用蜂窝模块串口 |
| 物联网 | `src/modbus.inc`、`web/modbus.js`、`tspi-ctl modbus`、`linux/modbus.py`、`tspi-modbus.socket` | 触屏与 Web 共用服务，主从串口互斥。核对普通账号的套接字权限、确认写入、跨端监视、64 位精度，检查 CRC、异常帧、广播无响应、四种功能码、字节序、地址边界和伪终端回环。外接设备写入应单独确认 |
| 浏览器 | `src/browser.inc`、`linux/browser.py`、`tools/browser_debs.py`、`tspi-browser.socket` | 用独立服务账户运行 WebKitGTK。核对主页、网址输入、历史去重与 100 条上限、下载权限和重名保护。禁止提交访问记录及下载文件 |
| 双语与滚动 | `web/en.json`、`tools/compile_language.py`、`src/language.c`、`src/view.c` 的 `span()` | `tests/language.py` 校验中英文覆盖，`tests/display.c` 检查倒计时、滚动及输入 |
| 终端与文件 | `src/console.inc`、`src/work.inc`、`linux/workbench.py`、`linux/workfiles.py` | 修改后检查 USB 键位、四档字号与 PTY 行列、退出清屏、旧文件标识、跨盘复制和权限弹窗 |
| Docker | `desktop-deps.sh`、`linux/engine.py`、`web/engine.js` | 网页管理员直接使用本机 API，触屏仅使用固定操作。保持认证检查，使用专用测试容器，完成后清理 |
| 网页屏幕 | `src/mirror.c`、`linux/tspi-ctl screen`、`web/screen.js` | 验证缩放、旋转、过期点击、暂停、断连、屏保唤醒和密码遮挡。仅经 Cockpit 登录会话和本地套接字访问 |
| 网页与后台 | `web/`、`linux/tspi-ctl`、`linux/hub.py`、`units/tspi-core.service` | 网页通过 Cockpit 已认证会话调用 CLI。面板退出后后台仍须可用 |
| 文件预览 | `src/viewer.inc`、`src/work.inc`、`linux/viewer.py`、`workbench.py`、`tools/browser_debs.py` | 打开时重验文件身份和权限。测试文本、Office、图片、多页 PDF、视频暂停与跳转、非法链接、超限和退出释放 |
| AI、转写和余额 | `agent-deps.sh`、`voice-deps.sh`、`linux/{agent,ledger,voice,cloud_asr,balances}.py`、`linux/speech.c`、`web/agent.js`、`src/ai.inc`、`units/tspi-{agent,voice,asr}.*` | 固定模型、程序和字体版本及校验值。独立维护登录、模型、转写和查询密钥，禁止凭模型名推断服务商 |
| OTG、联网和校时 | `linux/otg.py`、`usbnet.py`、`05-tspi-otg.*`、`tspi-cell`、`80-tspi-time.conf` | RNDIS/NCM、DHCP、SSH、联网时间同步及断网恢复。EC20 默认不拨号。维护 APN 数据库和接口统计。`linux/tspi-ethernet` 只调整板载百兆口的协商范围 |
| 虚拟键鼠 | `src/hid.inc`、`hid-module.sh`、`linux/otg.py`、`units/tspi-panel.service` | 保留网卡接口顺序，键鼠只接收本机触屏输入。测试四向手势、修饰键、退出释放、镜像隔离和网卡回退 |
| USB 存储 | `linux/90-tspi-usb.rules`、`units/tspi-usb@.service`、`linux/usbdrive.py`、`linux/workfiles.py`、`src/work.inc` | 仅匹配 USB 块设备。保留挂载身份复核、旧句柄失效、只读提示和卸载确认。USB 分区与 eMMC、TF 卡和网络共享文件夹同栏，按卷标、设备型号、分区名依次取名，容量独立一行。检查长卷标滚动、竖屏横滑、横屏竖滑及 Web 滚轮。同步 `install.sh`、`pack.sh` 和测试 |
| TF 卡、共享与更新 | `linux/disk.py`、`share.py`、`control.py`、`backup.py`、`upgrade.py`、`recovery-*` | `units/`、`install.sh`、`recovery-overlay.sh`、`pack.sh`。后端、菜单、签名校验及 recovery 读取位置应一致 |

## 修改时保留的行为

- **配色**　`src/theme.inc` 负责深色、米白和粉色。两种浅色所有文字使用纯黑色，状态可通过底色、图标和文字区分。保持主题持久化和二维码白色留边。

- **AI**　在隔离 HOME 和本地模拟接口测试。确认屏幕终端输入 `opencode` 立即显示 `You>`，支持翻页、取消、新会话和返回 Bash。网页终端与 SSH 保留原生界面。核对 `opencode` 和 `codex` 的启动、键盘、窗口调整及退出。V2 迁移需比对两代会话与用量，保留旧记录并去重。Codex 独立授权。核对两种工具的状态和用量在屏幕和网页上各自一致。模拟新建、续聊和停止，核对 Codex 累计快照去重、未完成日志和临时会话。核对模型列表、手工配置、切换与删除、任务状态和输入输出 Token。避免将服务地址、密钥、认证文件、会话、含凭据的截图或测试日志复制进源码、文档、固件及提交历史。真实模型调用需用户授权。
- **屏幕切换模型**　对 OpenCode 与 Codex 分别检查新建、续聊、异步列表、筛选、手输 ID、保留草稿、生成中切换和恢复默认。用本地模拟服务检查同一会话三轮请求的模型 ID 及 Token 累计，确认原生 CLI 和网页默认配置未变。不同上游不得共用凭据。重启恢复仅写入会话引用、模式、模型和状态。同步更新 `src/ai.inc`、`linux/agent.py`、词表和使用说明。
- **网页多接口与凭据**　保留单配置兼容和 Codex 正在引用的密钥，覆盖多组同址、切换、编辑、删除和空白新增。明文仅在登录用户的网页 AI 视图按需显示，余额专用密钥单列，官方访问令牌逐个点开。检查隐藏页清除、常规状态无密钥、刷新令牌不回传。用虚构数据测试，实板只核对匹配结果，禁止输出或提交含凭据的截图、日志和配置。
- **语音和余额**　未配置时仅本地。配置后验证云端优先、失败时复用同一段录音、仅本地零上传、录音来源标记及转写草稿。仅实体触屏可开始录音。分别记录断网样音、麦克风实录和云端测试范围。检查三种预设及自定义查询、鉴权失败、禁止跨地址复用密钥。不要用聊天密钥查询中转站账单，实际上传样音需用户授权。
- **字库**　保留菜单子集。维护 `src/font_unicode.c` 和 `voice-deps.sh` 中的回退字体及许可。按构建说明在 CMake 配置前设置 `TSPI_FONT_DIR`。使用 `tests/characters.py` 核对 7,445 个 GB2312 字符和补充样本，包括“于”“几”、繁体和四字节字符。串口与日志不能按字节截断 UTF-8。
- **网络**　新增网络相关功能统一放在「网络」内，保留首页 OTG 与终端局域网快捷入口。设置页继续管理 TF 和校时。触屏入口见 `src/net.inc`，Web 见 `web/network.js`。保持固定尺寸和滚动，核对横竖屏返回路径。
- **接口选择**　`linux/netcheck.py` 只选有线或已联网的 Wi-Fi。不要把 OTG、蜂窝、容器或 Tailscale 虚拟网卡当成测速出口。保留实测目标、接口绑定与测试期间的链路检查。除 Cloudflare 外仅收录中国大陆公网节点，新增前在实板验证双向传输。
- **异地访问**　`tspi-network.socket` 提供本机 Wi-Fi 和 Tailscale 操作。无线密码只经本地套接字与 NetworkManager D-Bus 传递，二维码须在镜像中遮挡。禁止把授权链接、密钥和节点状态目录写入日志、镜像模板或仓库。Web 管理操作需 Cockpit 管理员通道。验证开关前后检查 OTG、SSH、路由、`tailscale0` 和 `tailscaled`。内核保留 `CONFIG_TUN=y`，出厂关闭服务。

- **界面**　物理屏幕为 480 × 800。0° 和 180° 用竖屏，90° 和 270° 用 800 × 480 横屏。触摸目标至少 72 × 72 像素，不能重叠或越界。切换后预览 15 秒，确认才写入 `/var/lib/tspi-panel/rotation`。取消、超时或写入失败应恢复原方向。
- **语言**　开机 10 秒未选进入中文，设置页手动切换不超时。语言写入 `/run/tspi-panel/language`，确认的方向单独保存在持久目录。新增文案同步英文词表和字库，数字、原始数据与命令保留原文。为相邻控件分配明确的文字宽度，长文本滚动不应被周期刷新反复重置。
- **屏保**　首页最后五项依次为浏览器、虚拟键鼠、AI、系统设置和系统资源。仅首页无操作 60 秒自动进入，资源页约每秒更新一次。首次触摸任意位置只返回上一页，吞掉本次按压直到松手。CPU 和网速基于相邻采样差值。SoC 与 GPU 温度按 thermal zone 类型识别，以摄氏度显示一位小数，检查编号变化、读取失败和无效值。GPU 读数缺失时显示 `--`，真实的 0% 仍要显示。
- **时间**　触屏与网页均使用板端时间并显示到秒。保留自动 NTP、手动 `timesync` 以及独立的 `timezone`。校时成功必须有新同步记录，测试无网络、重复点击和时区切换。不要让客户端直接写系统时钟。
- **通信**　面板和 CLI 连接 `/run/tspi/core.sock`。普通请求用单行 JSON 数组，`panel` 响应按行定位，当前为 76 个字段。修改字段时同步更新 `linux/hub.py` 的 `panel()`、`src/view.c` 的索引与 `FIELDS`、`tests/test.py` 的 `test_panel`。涉及公共状态时核对网页。特权操作走 `control.py` 的固定指令，保持参数校验。
- **串口**　屏幕默认 HEX，接受 0–9 和 A–F，每次 1–16 字节。空输入、奇数位、关闭或更换端口后禁止错误发送。内核消息和外接 USB-UART 采集的 DEBUG 输出要明确区分。
- **存储**　TF 挂载点为 `/data`。保留设备类型、卡身份、绑定、令牌和确认检查。Samba 首次生成 8 位随机数字口令，旧设备迁移一次，重启保持不变。验证新旧口令、前导零和失败重试。网络、文件管理和系统设置下的 TF 卡管理统一使用「网络共享文件夹」。密码页 45 秒后返回原入口，文件管理保留目录和页码。不要把口令传给网页、普通状态接口、日志或截图。更新文件为同一轮构建的 `/data/img-update/update.img` 与 `update.json`。备份仅手动执行，包含用户数据必须明确选择。备份无加密，禁止把它们或板内校验记录提交到 Git。

- **虚拟键鼠**　触控板和屏幕键盘在「系统设置」前，共用 OTG 的 UDC，网卡优先。匹配内核构建 `usb_f_hid.ko`，禁止写死 hidg 序号。实机验证避免在用户桌面自动输入，用隔离环境验证非空报告。核对本机输入预览、各层顶部加大 BS 和清空、组合键锁定，以及镜像遮挡。记录 Windows 枚举、Ubuntu 软件测试和物理直连各自的范围。
- **菜单**　竖屏每行三列，首页所有卡片和「系统设置」一致（144 × 135），横屏保持 252 × 90。新增项超出高度后放入可纵向滚动的菜单，固定页头和底栏。同步测试手指滚动、网页滚轮、过期画面拒绝、刷新后保持位置及横竖屏。
- **外接烧录**　入口在首页第三格。检查 `linux/isp.py`、`isp-deps.sh`、面板与后台。CH584M 和 CH585 分开选择、分开核对芯片 ID。设备型号和待写文件须与实际目标一致。泰山派自身的固件更新在「系统设置」下方。
- **外壳**　[装配手册](hardware/R7/TSPI_R7_Assembly_Manual.pdf)采用当前清单。风扇规格 30 × 30 × 7 mm，排针 5V 和 GND，M3 × 15 mm 平头螺丝固定。不要沿用旧图册的风扇螺丝长度。

## 按改动验证

### 源码和应用

在 Linux 仓库根目录执行。先按[构建说明](docs/BUILD.md)准备依赖，使用独立的主机构建目录。不要将 ARM64 的 CMake 缓存用于主机测试。若编译机缺 Node.js，可在同一提交的 Windows 仓库根目录单独执行 `node --check firmware/tspi-terminal/web/app.js`，其余步骤仍在 Linux 运行。

```bash
set -euo pipefail
export P="$PWD" X="$PWD/firmware/tspi-terminal"
python3 -B "$X/tests/test.py" -v
node --check "$X/web/app.js"
node --check "$X/web/screen.js"
node --check "$X/web/engine.js"
node --check "$X/web/network.js"
node --check "$X/web/modbus.js"
node --check "$X/web/agent.js"
cmake -S "$X" -B "$X/build/host" -DCMAKE_BUILD_TYPE=Release
cmake --build "$X/build/host" -j4
ctest --test-dir "$X/build/host" --output-on-failure
```

- 当前基线为 72 个 Python 测试和 7 个 CTest 用例（含字形测试）。新增功能同时增加正常、异常和返回路径的测试。依赖缺失或跳过的测试要单列。
- 改动文字时检查 `tools/fonts.py` 的字符收集范围。使用 Noto Sans SC 可变字体、fontTools 和 lv_font_conv 重新生成 `src/font_*.c`。图标由 `tools/icons.cjs` 生成，在 `firmware/tspi-terminal` 运行。不要直接手改生成的字模或像素数组。
- 改 UI 后在空临时目录渲染。当前 46 页 × 4 方向 × 2 种语言 × 3 种配色共 1104 个 RGB888 文件，约 1213 MiB，英文文件名追加 `-en`，米白和粉色再追加 `-ivory` 或 `-pink`。无角度后缀为 0°，另外三个方向有角度后缀。至少查看受影响页面的横竖屏、长文本、断网、无卡及禁用状态。触摸区域测试不能发现所有文字截断。

```bash
mkdir -p "$P/temp"
frames=$(mktemp -d "$P/temp/ui-frames-XXXXXX")
(cd "$frames" && "$X/build/host/tspi_ui" --render)
find "$frames" -maxdepth 1 -name 'screen-*.rgb' | wc -l
```

### 实板和整包

1. 设备操作以用户授权的目标和范围为准。只改文档无需接板。只打包时不要刷机、重启实板或写 TF 卡。涉及格式化、写入 eMMC、断开唯一管理链路等操作时，先核实目标介质、授权和恢复方式。
2. 实板检查可从 `cat /etc/tspi-release`、`systemctl is-active tspi-core tspi-panel` 和 `findmnt /data` 开始。默认 OTG 板端为 `192.168.7.2`，电脑端为 `192.168.7.1`。现场地址以实际租约为准。旧版网页屏幕增量清单仅用于历史版本。跨版本请核对后台、特权服务、依赖、面板与网页是否匹配。单独更新面板时按[维护说明](docs/MAINTENANCE.md)备份并成对更新 `tspi-ui` 和 `tspi-panel.service`，保留回退路径。
3. 完整构建按[构建说明](docs/BUILD.md)设置 `TSPI_RESOURCES`、`W`、`SDK` 和 `TSPI_SIGNING_KEY`。在独立工作区按顺序运行 `board.sh`、`prepare.sh`、`compile.sh`、`install.sh`、隔离的 `tests/check.sh` 和 `pack.sh`。首次执行 `board.sh` 会清理内核和 U-Boot，务必使用 SDK 副本。禁止把现场设备的根文件系统作为发布模板。
4. 核对打包清单和 `transfer.sha256`，运行 `python3 -B "$X/linux/upgrade.py" verify "$W/dist-r1.2"`。解包比对镜像内的程序、服务及分区，检查触屏服务自启。模拟 recovery 用普通临时文件做写入目标。传回本地后再次校验整包及签名清单。
5. 新候选包按版本和提交分目录存入被忽略的 `output/`。不要覆盖原归档。`tools/recover.py` 对应原 R1.2 的 11 个分卷。更新归档时同步维护还原参数和说明，并在空目录做还原比对。实板及 Windows OTG 直连验证后，按用户指示处理归档和发布。

## 尚待实板复核

当前优先核对整包冷启动、四向手指触控、三类外接芯片实刷和备份回退。复核百兆持续传输时 RX CRC 增量、真实 USB 串口与 RS-485 仪表收发，以及 EC20 流量计数。实测蜂窝数据须遵守用户给定的流量预算，结束后核对接口增量及断开状态。对 TF 格式化和 recovery 写入，模拟结果与真实介质验证分开记录。详见[验证记录](docs/VALIDATION.md)。

## 提交前核对

- **文档**　依照文档管理表，功能变化同步 [README](README.md)、[English](readme_en.md)、[功能表](docs/FEATURES.md)、[使用说明](docs/USAGE.md)和[验证记录](docs/VALIDATION.md)。页面或目录变化同步结构树。用实际渲染图更新 `docs/images/` 并标清模拟数据。物料以根目录 [BOM.md](BOM.md) 为准。新增或更换板件时核对厂商型号、立创商城料号、商品链接和单台用量，同步 README 摘要。按指定料号维护，不因库存变化更换物料。套件随附配件避免重复计数。
- **硬件**　核对 R7 整壳与分件 STEP、六面 UV、定位图、全套包和上盖升级包。确认顶面 MIC 印环与收音孔同心，孔内留空。修改后更新 `hardware/R7/SHA256SUMS`，在 Linux 运行 `(cd hardware/R7 && sha256sum -c SHA256SUMS)`。不要因软件版本改变而重命名外壳。
- **许可**　项目原创内容使用 [MITNC-1.0](LICENSE)。保留版权和排除条款，第三方许可在 [licenses](firmware/tspi-terminal/licenses/)。不要用上游主分支的新版本覆盖已选版本。
- **账号**　用户明确要求在公开 README 说明固件出厂账号与默认系统密码。该授权仅限出厂值。禁止提交用户修改后的密码、独立 Samba 口令、Wi-Fi 凭据和私钥。修改账号策略时更新 README，并检查 Web 管理说明及软件组成图。
- **范围**　Git 只提交项目源码、测试、许可、文档、配图和外壳资料。SDK、固件、分卷、签名清单、私钥、现场凭据和原始日志留在本地。只暂存本次任务的文件，避免强制添加忽略项。

```bash
git diff --check
git diff --cached --check
git diff --cached --name-status
git check-ignore output/R1.2/update.img release/R1.2/update.json temp/test.log
git status --short --branch
```

按用户指定的范围提交和推送。推送后比对本地提交与远端分支。发布 Release、创建标签、分发固件和刷板各自独立。交付时列出改动、测试结果、未验证项和产物位置。修改维护流程时同步本文件。

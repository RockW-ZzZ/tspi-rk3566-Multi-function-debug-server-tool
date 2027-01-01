# GPT 维护指南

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
3. 先读 [README](README.md) 的功能表和页面树，再查 [验证记录](docs/VALIDATION.md)。按任务选择[使用说明](docs/USAGE.md)、[维护说明](docs/MAINTENANCE.md)、[构建说明](docs/BUILD.md)或 [R6 加工说明](hardware/R6/README.md)。记录准备测试的提交和设备版本。

**当前状态**　R1.2，所有版本均为 UI 测试版本，不具备完整功能。目标为泰山派 1M RK3566、3.1 英寸 DSI 触屏、Ubuntu 22.04.5 ARM64、Linux 6.1.141、LVGL 9.0.0。实测配置为 2 GB 内存和 16 GB eMMC。硬件外壳单独编号为 R6。

| 本地对象 | 用途 |
| --- | --- |
| `release/R1.2/` 和 `output/R1.2/` | 原 R1.2 归档和还原目录，整包摘要以 `e308473d` 开头，未含旋转和屏保 |
| `output/R1.2-UI-8bd0f10/` | 旋转与屏保候选整包，摘要以 `e8f213ac` 开头。已模拟验证，尚未整机刷入 |
| `output/R1.2-UI-e96c93f/` | 双语、资源屏保、旋转和网页屏幕候选整包，摘要以 `4ccbbf0d` 开头。尚未整机刷入 |
| `output/R1.2-UI-50042be/` | 摘要以 `4d79049f` 开头。实板通过 TF 更新 boot 和 rootfs 并读回，匹配的 recovery 在此前单独部署 |
| `output/R1.2-UI-49f1666/` | 当前整包，摘要以 `9672539c` 开头，增加手动联网校时 |
| 测试板 | TF 写入 `50042be` 后，单独安装 `49f1666` 的 6 个应用文件。检查设备时以实际摘要和日志为准 |

上述目录被 Git 忽略，新克隆没有固件。摘要前缀仅帮助识别，正式校验使用完整 SHA-256 和配套的签名清单。

## 从需求定位代码

下表的相对路径以 [firmware/tspi-terminal/](firmware/tspi-terminal/) 为起点。

| 修改内容 | 主要入口 | 需要一起检查 |
| --- | --- | --- |
| 新增触屏页面 | `src/view.h` 的页面枚举、`src/view.c` 的标题、布局、事件和返回路径 | `src/main.c` 遍历到 `COUNT`，检查标题和图标索引、触摸区域、横竖屏、页面树和截图 |
| 屏幕和触控 | `linux/tspi-panel` 寻找帧缓冲和输入设备，`src/main.c` 驱动刷新，`src/rotation.c` 旋转像素与坐标 | `units/tspi-panel.service`、`tests/rotation.c`，同时验证 16 位和 32 位帧缓冲、行跨度、局部刷新 |
| 资源屏保 | `src/resources.c` 采样，`src/view.c` 负责空闲计时、显示和唤醒 | `tests/resources.c` 和 `tests/rotation.c`，检查 GPU 节点缺失、网卡热插拔、计数器重置、TF 缺卡 |
| 串口、HEX 和日志 | `linux/hub.py` 管理端口、芯片名、收发与日志，`src/view.c` 处理键盘 | `web/app.js`、`tests/keypad.c`、`tests/test.py`，保持设备路径和显示名称分离，避免占用蜂窝模块串口 |
| 双语与滚动 | `web/en.json`、`tools/compile_language.py`、`src/language.c`、`src/view.c` 的 `span()` | `tests/language.py` 校验中英文覆盖，`tests/display.c` 检查倒计时、滚动及输入 |
| 网页屏幕 | `src/mirror.c`、`linux/tspi-ctl screen`、`web/screen.js` | 验证缩放、旋转、过期点击、暂停、断连、屏保唤醒和密码遮挡。仅经 Cockpit 登录会话和本地套接字访问 |
| 网页与后台 | `web/`、`linux/tspi-ctl`、`linux/hub.py`、`units/tspi-core.service` | 网页通过 Cockpit 已认证会话调用 CLI。面板退出后后台仍须可用 |
| OTG、联网和校时 | `linux/otg.py`、`usbnet.py`、`05-tspi-otg.*`、`tspi-cell`、`80-tspi-time.conf` | RNDIS/NCM、DHCP、SSH、联网时间同步及断网恢复。EC20 默认不拨号 |
| TF 卡、共享与更新 | `linux/disk.py`、`share.py`、`control.py`、`backup.py`、`upgrade.py`、`recovery-*` | `units/`、`install.sh`、`recovery-overlay.sh`、`pack.sh`。后端、菜单、签名校验及 recovery 读取位置应一致 |

## 修改时保留的行为

- **界面**　物理屏幕为 480 × 800。0° 和 180° 用竖屏，90° 和 270° 用 800 × 480 横屏。触摸目标至少 72 × 72 像素，不能重叠或越界。切换后预览 15 秒，确认才写入 `/var/lib/tspi-panel/rotation`。取消、超时或写入失败应恢复原方向。
- **语言**　开机 10 秒未选进入中文，设置页手动切换不超时。语言写入 `/run/tspi-panel/language`，确认的方向单独保存在持久目录。新增文案同步英文词表和字库，数字、原始数据与命令保留原文。为相邻控件分配明确的文字宽度，长文本滚动不应被周期刷新反复重置。
- **屏保**　首页的系统资源位于系统设置左侧。仅首页无操作 60 秒自动进入，资源页约每秒更新一次。首次触摸任意位置只返回上一页，吞掉本次按压直到松手。CPU 和网速基于相邻采样差值。GPU 读数缺失时显示 `--`，真实的 0% 仍要显示。
- **时间**　触屏与网页均使用板端时间并显示到秒。保留自动 NTP、手动 `timesync` 以及独立的 `timezone`。校时成功必须有新同步记录，测试无网络、重复点击和时区切换。不要让客户端直接写系统时钟。
- **通信**　面板和 CLI 连接 `/run/tspi/core.sock`。普通请求用单行 JSON 数组，`panel` 响应按行定位，当前为 58 个字段。修改字段时同步更新 `linux/hub.py` 的 `panel()`、`src/view.c` 的索引与 `FIELDS`、`tests/test.py` 的 `test_panel`。涉及公共状态时核对网页。特权操作走 `control.py` 的固定指令，保持参数校验。
- **串口**　屏幕默认 HEX，接受 0–9 和 A–F，每次 1–16 字节。空输入、奇数位、关闭或更换端口后禁止错误发送。内核消息和外接 USB-UART 采集的 DEBUG 输出要明确区分。
- **存储**　TF 挂载点为 `/data`。保留设备类型、卡身份、绑定、令牌和确认检查。Samba 使用独立口令，密码页 45 秒后离开。不要把口令传给网页、普通状态接口、日志或截图。更新文件为同一轮构建的 `/data/img-update/update.img` 与 `update.json`。备份仅手动执行，包含用户数据必须明确选择。备份无加密，禁止把它们或板内校验记录提交到 Git。

- **菜单**　保留首页卡片和设置行尺寸。新增项超出高度后放入可纵向滚动的菜单，固定页头和底栏。同步测试手指滚动、网页滚轮、过期画面拒绝、刷新后保持位置及横竖屏。
- **外接烧录**　入口在首页第三格。检查 `linux/isp.py`、`isp-deps.sh`、面板与后台。CH584M 和 CH585 分开选择、分开核对芯片 ID。设备型号和待写文件须与实际目标一致。泰山派自身的固件更新在「系统设置」下方。
- **外壳**　[装配手册](hardware/R6/TSPI_R6_Assembly_Manual.pdf)采用当前清单。风扇规格 30 × 30 × 7 mm，排针 5V 和 GND，M3 × 20 mm 平头螺丝固定。不要沿用旧图册的风扇螺丝长度。

## 按改动验证

### 源码和应用

在 Linux 仓库根目录执行。先按[构建说明](docs/BUILD.md)准备依赖，使用独立的主机构建目录。不要将 ARM64 的 CMake 缓存用于主机测试。若编译机缺 Node.js，可在同一提交的 Windows 仓库根目录单独执行 `node --check firmware/tspi-terminal/web/app.js`，其余步骤仍在 Linux 运行。

```bash
set -euo pipefail
export P="$PWD" X="$PWD/firmware/tspi-terminal"
python3 -B "$X/tests/test.py" -v
node --check "$X/web/app.js"
node --check "$X/web/screen.js"
cmake -S "$X" -B "$X/build/host" -DCMAKE_BUILD_TYPE=Release
cmake --build "$X/build/host" -j4
ctest --test-dir "$X/build/host" --output-on-failure
```

- 当前基线为 13 个 Python 测试和 6 个 CTest 用例。新增功能同时增加正常、异常和返回路径的测试。依赖缺失或跳过的测试要单列。
- 改动文字时检查 `tools/fonts.py` 的字符收集范围。使用 Noto Sans SC 可变字体、fontTools 和 lv_font_conv 重新生成 `src/font_*.c`。图标由 `tools/icons.cjs` 生成，在 `firmware/tspi-terminal` 运行。不要直接手改生成的字模或像素数组。
- 改 UI 后在空临时目录渲染。当前 26 页 × 4 方向 × 2 种语言共 208 个 RGB888 文件，约 229 MiB，英文文件名追加 `-en`。无角度后缀为 0°，另外三个方向有角度后缀。至少查看受影响页面的横竖屏、长文本、断网、无卡及禁用状态。触摸区域测试不能发现所有文字截断。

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

当前优先核对整包冷启动、四向手指触控、三类外接芯片实刷和备份回退。按任务需要复核有线网口初始化超时、真实 USB 串口芯片识别及收发、EC20 拨号和网页管理。对 TF 格式化和 recovery 写入，模拟结果与真实介质验证分开记录。详见[验证记录](docs/VALIDATION.md)。

## 提交前核对

- **文档**　功能变化同步 [README](README.md)、[功能表](docs/FEATURES.md)、[使用说明](docs/USAGE.md)和[验证记录](docs/VALIDATION.md)。页面或目录变化同步结构树。用实际渲染图更新 `docs/images/` 并标清模拟数据。物料以根目录 [BOM.md](BOM.md) 为准。新增或更换板件时核对厂商型号、立创商城料号、商品链接和单台用量，同步 README 摘要。按指定料号维护，不因库存变化更换物料。套件随附配件避免重复计数。
- **硬件**　修改 R6 时核对整壳与分件 STEP、六面 UV、定位图和加工包是否来自同一版。可在 Linux 运行 `(cd hardware/R6 && sha256sum -c SHA256SUMS)`。不要因软件版本改变而重命名外壳。
- **许可**　项目原创内容使用 [MITNC-1.0](LICENSE)。保留版权和排除条款，第三方许可在 [licenses](firmware/tspi-terminal/licenses/)。不要用上游主分支的新版本覆盖已选版本。
- **范围**　Git 只提交项目源码、测试、许可、文档、配图和外壳资料。SDK、固件、分卷、签名清单、私钥、现场凭据和原始日志留在本地。只暂存本次任务的文件，避免强制添加忽略项。

```bash
git diff --check
git diff --cached --check
git diff --cached --name-status
git check-ignore output/R1.2/update.img release/R1.2/update.json temp/test.log
git status --short --branch
```

按用户指定的范围提交和推送。推送后比对本地提交与远端分支。发布 Release、创建标签、分发固件和刷板各自独立。交付时列出改动、测试结果、未验证项和产物位置。修改维护流程时同步本文件，[AGENTS.md](AGENTS.md) 仅保留入口。

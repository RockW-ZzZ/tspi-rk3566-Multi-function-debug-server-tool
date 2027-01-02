# 从源码构建 R1.2

完整构建使用 Linux x86-64、受控的 sudo 权限及单独的 SDK 副本。所有命令从独立仓库根目录开始，目录名可自定。固件及分卷保存在维护者本地，克隆仓库后可直接进行应用开发。

## 应用与服务

准备 CMake、C 编译器、FreeType 开发头文件（Ubuntu 的 `libfreetype6-dev`）、Python 3、pyserial、OpenSSL 3 和 Node.js。CMake 优先找 `firmware/tspi-terminal/build/lvgl-9.0.0`，找不到时下载固定版本并校验 SHA-256。字形与图标已生成到 `src`。

```bash
set -euo pipefail
export P=$PWD X=$PWD/firmware/tspi-terminal
python3 -B "$X/tests/test.py" -v
node --check "$X/web/app.js"
node --check "$X/web/screen.js"
node --check "$X/web/engine.js"
node --check "$X/web/network.js"
node --check "$X/web/modbus.js"
node --check "$X/web/agent.js"
python3 tools/check_docs.py
cmake -S "$X" -B "$X/build/host" -DCMAKE_BUILD_TYPE=Release
cmake --build "$X/build/host" -j4
ctest --test-dir "$X/build/host" --output-on-failure
```

构建时通过 `tools/compile_language.py` 把 `web/en.json` 编译为 `english.inc`，网页读取同一份词表。主机上的六个基础 CTest 用例覆盖页面布局、双语文案、HEX 键盘、旋转与屏保、语言选择与屏幕镜像、资源采样。旋转测试还检查 AI 选项卡、模型筛选和手输、生成中切换、恢复默认、对话输入、转写草稿与非本机录音拦截。测试通过本地事件文件模拟触摸，捕获虚拟键鼠报告核对位移、滚轮、拖动、组合键及按键释放。屏幕镜像测试要求远程点击不生成输入。测试无需连接真实电脑。用 `tspi_ui --render` 在当前目录输出两种语言、三种配色、四个方向的 46 页 RGB888 帧，共 1104 张，建议先切换到空临时目录，预留至少 1.2 GiB。英文文件带 `-en`，米白与粉色分别追加 `-ivory`、`-pink`，例如 `screen-00-90-en-pink.rgb`。在有 Pillow 的 Python 3.9 及以上环境运行 `python3 tools/export_panels.py /path/to/frames`，同时更新 12 张首页菜单 PNG。另在实板切换中文和英文后，分别截取 Cockpit 工作台的「设备管理」主内容，存为 `docs/images/web-home-zh.png` 和 `docs/images/web-home-en.png`。预览目录只保留这 14 张图。文件名无角度后缀时为 0°，90° 和 270° 按 800 × 480 读取，其余按 480 × 800 读取。截图为转正后的逻辑画面，实际帧缓冲始终为 480 × 800。不要提交包含现场凭据、网络标识和日志的截图。

只更新已安装 R1.2 的触屏程序时，可参考[面板维护](MAINTENANCE.md)，无需重装系统。原归档镜像及其签名清单保持不变。

## 外部依赖

请将 `TSPI_RESOURCES` 指向外部资源根目录。下列资料单独保管，按表中的相对目录存放。

| 相对目录 | 需要的内容 |
| --- | --- |
| `temp/sdk` | 已初始化的立创泰山派 Linux SDK，含 6.1 内核、交叉工具、U-Boot、Rockchip 打包工具及 `.repo` 清单 |
| `firmware/phase2/output/rootfs.img` | 已验证的 Ubuntu 22.04.5 ARM64 基础系统，SHA-256 为 `7624d4bc2a1092fc29c22a8a4fc57a4233334f3077e36ff01386e3a8b320a20b` |
| `temp/gitnas-20261231-r1/apt` | 与基础系统对应的离线软件包、源配置与索引 |
| `ref/系统镜像/kernel6.1/【镜像】Ubuntu22` | `tspi-1m-kernel6.1-ubuntu22-hdmi-20261203.img`，仅用于提取并核验 recovery ramdisk |

另需 ARM64 交叉工具链、qemu-aarch64-static、已配置的 binfmt、rsync、cpio、设备树工具、u-boot-tools、文件系统工具、SDK 构建依赖及足够的磁盘空间。脚本使用隔离挂载和 chroot。请确认 `sudo -n` 在编译机上可用。

## OpenCode、Codex、语音、字库与文件查看器

- `install.sh` 调用 `agent-deps.sh` 从 npm 获取 `@opencode/cli-linux-arm64@2.7.0` 和 `@openai/codex@0.180.0-linux-arm64`。下载缓存在 `$W/agent-debs`。核对归档及原生程序的 SHA-256。保留 Codex 的完整目录布局、辅助程序、资源及许可，检查 `/usr/local/bin/codex` 的相对链接。升级时同步校验值、安装路径、许可、CLI 参数和数据库兼容测试。板上无需 Node.js。
- 模型选择复用 `tspi-work` 和 `tspi-agent`，没有新增依赖。需一起安装 `tspi-ui`、`linux/agent.py` 和 `web/en.json`。升级 CLI 时用隔离 HOME 和本地模拟接口核对两种工具新建、续聊、换模型和恢复默认时实际请求的模型 ID。构建根目录不要复制设备的 `panel-*.json` 或模型缓存。
- 网页多接口需要同步安装 `web/{index.html,agent.js,style.css,en.json}` 和 `linux/agent.py`。用虚构数据验证旧记录兼容、密钥共享时删除、独立编辑、登录令牌按需显示及切页清除。检查 `status`、`panel` 和出厂镜像均不含明文凭据。
- `voice-deps.sh` 固定并校验 [SenseVoiceSmall](https://huggingface.co/FunAudioLLM/SenseVoiceSmall) 的 [sherpa-onnx 2024-07-17 INT8 转换版](https://k2-fsa.github.io/sherpa/onnx/sense-voice/pretrained.html) 和 ARM64 sherpa-onnx-core 2.0.4，交叉编译 `linux/speech.c`。模型、词表、推理进程和 ONNX Runtime 等合计约 269 MiB，位于 `/usr/local/share/tspi/speech`。构建缓存目录为 `$W/mixed-cache`。固件中保留模型名称和第三方许可，原始权重及下载归档不提交到 Git。
- 该脚本还校验 [遍黑体](https://github.com/Fitzgerald-Porthmouth-Koenigsegg/Plangothic_Project/releases/tag/V2.9.5795) P1、P2 和 [GNU Unifont](https://unifoundry.com/unifont/index.html) 基本及增补字体。安装目录为 `/usr/local/share/fonts/tspi`。主机构建时在配置 CMake 前执行 `export TSPI_FONT_DIR="$W/unicode-cache"` 可启用第七项 CTest。ARM64 另执行 `python3 "$X/tests/characters.py" qemu-aarch64-static -L "$W/root" "$W/arm/tspi_glyph_test"`，要求两种字号的 GB2312 和补充字形均无缺失。
- 保留 FFmpeg 的 ALSA 输入、`libasound.so.2` 和 USB 音频驱动。启用 `tspi-voice.socket` 与 `tspi-asr.socket`。本地识别服务禁用网络，云端代理没有麦克风权限。`tests/check.sh` 检查运行库、模型、服务和空白用户目录。
- 根文件系统和测试虚拟机的 ext4 镜像改为 2816 MiB，eMMC 的 12 GiB 根分区起始位置和容量保持不变。打包前检查 `root/home/nas` 没有 OpenCode 配置、第三方密钥、Codex 用户目录和会话。
- 确认 `/usr/local/bin/opencode` 指向 `../libexec/tspi/agent.py`，真实二进制位于同目录的 `opencode-bin`。启用 `tspi-agent.socket` 并检查 `nas` 可调用。构建不导入任何用户的配置、历史或授权文件。
- 通过 `tools/browser_debs.py` 把 `python3-pil`、`python3-defusedxml`、`poppler-utils`、`catdoc` 和 `ffmpeg` 的 ARM64 依赖加入根文件系统。检查文泉驿字体、`pdfinfo`、`pdftoppm`、`ffprobe` 及 `ffmpeg`。打包前核对根分区容量、软件包清单、签名和隔离运行结果。

## 网络和内核依赖

- `install.sh` 调用 `hid-module.sh`，从 `$W/sdk/kernel` 取同一构建的 `drivers/usb/gadget/function/f_hid.c`，在 `$W/hid-module` 用 `aarch64-linux-gnu-` 编译。需要 6.1.141 的 `.config`、`Module.symvers`、生成头文件以及 `CONFIG_USB_CONFIGFS=y` 和 `CONFIG_MODULES=y`。当前内核没有预编译的 `CONFIG_USB_F_HID`，如切换到自带 HID 的 SDK，先调整安装脚本和打包检查，避免重复注册。禁止将 SDK 源文件或模块二进制提交到 Git。
- 模块安装到根文件系统的 `/usr/lib/modules/6.1.141/extra/usb_f_hid.ko` 并运行 `depmod`。`tests/check.sh` 检查模块和 OTG 脚本，`pack.sh` 回读模块比对。只替换 LVGL 程序不会给旧系统增加 HID。
- `terminal.config` 内建 `CONFIG_TUN=y`。重建 boot 后核对 FIT 的设备树、资源和内核，`pack.sh` 检查 TUN、RNDIS 和 NCM。单独安装用户态程序无法给旧内核增加 TUN。
- `tailscale-deps.sh` 从[官方 Jammy 仓库](https://pkgs.tailscale.com/stable/#ubuntu-jammy)安装 ARM64 1.106.6，校验固定 SHA-256。更新依赖时先用官方签名密钥验证 InRelease 和 Packages 索引，再核对包摘要。模板禁止携带 `tailscaled.state`，服务默认禁用。
- USB 存储依赖 `CONFIG_USB_STORAGE`、`CONFIG_USB_UAS`、`CONFIG_BLK_DEV_SD`、对应文件系统驱动和系统自带的 udev、blkid、mount。`install.sh` 安装 `linux/90-tspi-usb.rules`、`units/tspi-usb@.service` 和 `linux/usbdrive.py`，热插拔按分区启动实例。`pack.sh` 从 rootfs 回读核对上述文件。
- `install.sh` 安装网络本地套接字和管理程序。`tests/check.sh` 检查 python3-dbus、curl、ping、resolvectl、iperf3、Tailscale 及 systemd 单元。无线依赖 NetworkManager。测速域名固定在 `linux/netcheck.py`，需与两端菜单及测试同步。

## 完整镜像

安装阶段运行 `desktop-deps.sh`，使用根文件系统的 Ubuntu ARM64 软件包索引下载 Docker、python3-pyte、ethtool 和 mobile-broadband-provider-info，按 SHA-256 检查后在隔离环境中安装。编译主机需包含 curl、可用的 ARM64 chroot 和 sudo。当前内核未开启 NF_TABLES，镜像使用 iptables-legacy 和 ip6tables-legacy。不要向工作区复制实机 Docker 数据或用户凭据。

同一脚本调用 `tools/browser_debs.py` 解析 WebKitGTK 4.0、GTK 3、Xvfb、Xauth、python3-gi-cairo、libXtst 与中文字体依赖。下载缓存留在编译工作区 `browser-debs/`，根据目标 APT 索引的大小和 SHA-256 校验，再用 `--no-download` 安装。确认 `/home/nas/Downloads/Browser`、`tspi-browser.socket`、`tspi-modbus.socket` 和 `tspi-ethernet.service` 已就绪，Modbus RTU 沿用 python3-serial。固件内须有运营商数据库 `/usr/share/mobile-broadband-provider-info/serviceproviders.xml`。

终端字形已包含在源码中。重新生成时在 `$X` 执行 `python3 tools/terminal_fonts.py /usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf /path/to/lv_font_conv.js`。DejaVu Sans Mono 使用 Debian 2.37 版，工具核对字体摘要。新增字库后重新运行 CMake 配置。UI 中文字形另由 `tools/fonts.py` 管理。

串口烧录依赖由 `isp-deps.sh` 在安装阶段准备。安装 curl，或在 `TSPI_ISP_CACHE` 放入 esptool 4.8.1 和 IntelHex 2.3.0 的 PyPI 源码包，分别命名为 `esp.tar.gz`、`intel.tar.gz`。脚本校验固定的 SHA-256，复制所用模块与上游许可证，并在目标系统中检查导入。发行固件前应按各组件许可证准备相应源码及说明。仓库协议仅用于本项目自有代码。

签名私钥在编译机用户目录下，须与仓库内公钥匹配。先验证公钥，失败时不要继续打包。不要向固件模板写入现场设备的网络、账号或共享凭据。

```bash
set -euo pipefail
export TSPI_RESOURCES="$HOME/RK3566-P"
export P=$PWD X=$PWD/firmware/tspi-terminal
export TSPI_SIGNING_KEY="$HOME/.config/tspi-rk3566/firmware-signing.pem"
openssl pkey -in "$TSPI_SIGNING_KEY" -pubout | cmp - "$X/linux/update-public.key.txt"
mkdir -p "$P/temp"
export W=$(mktemp -d "$P/temp/tspi-terminal-build-XXXXXX")
export SDK=$W/sdk TMPDIR=$W/tmp
mkdir -p "$SDK/.repo" "$W/tmp" "$W/logs"
rsync -a --exclude=/output/ --exclude=/ubuntu/ --exclude=/buildroot/ \
  --exclude=/yocto/ --exclude=/debian/ --exclude=/rtos/ --exclude=/.repo/ \
  --exclude=/.git/ --exclude='*.o' --exclude='*.o.cmd' --exclude='*.ko' \
  --exclude='*.ko.cmd' --exclude='/kernel-6.1/.config*' --exclude='/u-boot/.config*' \
  "$TSPI_RESOURCES/temp/sdk/" "$SDK/"
cp -a "$TSPI_RESOURCES/temp/sdk/.repo/"{manifest.xml,manifests} "$SDK/.repo/"
for step in board prepare compile install; do
    bash "$X/$step.sh" 2>&1 | tee "$W/logs/$step.log"
done
PYTHONPATH="$W/root/usr/lib/python3/dist-packages" python3 -B "$X/tests/test.py" -v
cd "$W"
sudo -n unshare -m -n --propagation private bash "$X/tests/check.sh"
bash "$X/pack.sh" 2>&1 | tee "$W/logs/pack.log"
cd "$W/dist-r1.2"
sha256sum -c SHA256SUMS
sha256sum -c transfer.sha256
python3 -B "$X/linux/upgrade.py" verify .
```

`board.sh` 首次执行会清理临时副本中的内核和 U-Boot，禁止将 `W` 指向原厂 SDK。`prepare.sh` 与 `pack.sh` 要求未使用的目标目录。完整镜像会因构建时间和文件系统 UUID 变化产生新的摘要，必须重新签名。

## 模拟环境

`tests/vm.sh` 使用单独的可丢弃 guest 镜像。依赖资源根目录下的 `temp/gitnas-20261231-r1/vm`。可选的 `$W/virt-kernel/arch/arm64/boot/Image` 需要内建 virtio、PL011、dummy_hcd、SDHCI PCI 和通用 PCI 主桥。启用后附带 1 GiB 模拟 SD，管理端口仅绑定编译机回环地址。生产内核禁用 dummy_hcd。

## 本地归档

实板与 Windows 通过验证前，输出留在 `output/<版本>`。保留构建清单、包列表、设备树、分区参数、内核配置及签名文件。对整包执行 `xz -T6 -4 -c update.img | split -d -a3 -b16M - update.img.xz.part.`，生成分卷校验清单，更新还原工具中的版本、大小、分卷数量与两个摘要。从空目录独立还原并比对后归档到本地 `release/<版本>`。两个目录均由 Git 忽略。

如需读取旧的本地分卷，使用配套校验清单和 `tools/recover.py`。当前构建保存原始整包和匹配的签名清单，不能混用不同构建的文件。

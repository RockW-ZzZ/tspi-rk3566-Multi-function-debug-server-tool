# 从源码构建 R1.2

完整构建使用 Linux x86-64、受控的 sudo 权限及单独的 SDK 副本。所有命令从独立仓库根目录开始，目录名可自定。固件及分卷保存在维护者本地，克隆仓库后可直接进行应用开发。

## 应用与服务

准备 CMake、C 编译器、Python 3、pyserial、OpenSSL 3 和 Node.js。CMake 优先找 `firmware/tspi-terminal/build/lvgl-9.0.0`，找不到时下载固定版本并校验 SHA-256。字形与图标已生成到 `src`。

```bash
set -euo pipefail
export P=$PWD X=$PWD/firmware/tspi-terminal
python3 -B "$X/tests/test.py" -v
node --check "$X/web/app.js"
node --check "$X/web/screen.js"
cmake -S "$X" -B "$X/build/host" -DCMAKE_BUILD_TYPE=Release
cmake --build "$X/build/host" -j4
ctest --test-dir "$X/build/host" --output-on-failure
```

构建时通过 `tools/compile_language.py` 把 `web/en.json` 编译为 `english.inc`，网页读取同一份词表。主机上的六个 CTest 用例覆盖页面布局、双语文案、HEX 键盘、旋转与屏保、语言选择与屏幕镜像、资源采样。旋转测试通过本地事件文件模拟触摸，无需访问实际设备。用 `tspi_ui --render` 在当前目录输出两种语言、四个方向的 26 页 RGB888 帧，共 208 张，建议先切换到空临时目录，预留至少 250 MiB。英文版文件名以 `-en.rgb` 结尾。文件名无角度后缀时为 0°，90° 和 270° 按 800 × 480 读取，其余按 480 × 800 读取。截图为转正后的逻辑画面，实际帧缓冲始终为 480 × 800。不要提交包含现场凭据、网络标识和日志的截图。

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

## 完整镜像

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

已有 R1.2 的 11 个分卷、`SHA256SUMS` 和清单内的全部配套文件时，将它们放在 `release/R1.2`。在仓库根目录运行 `py -3 tools/recover.py --verify` 校验，再执行 `py -3 tools/recover.py` 还原至 `output/R1.2`。Linux 可用 `python3` 替换 `py -3`。需要 Python 3.9+ 和约 3 GB 空间。工具仅处理本地文件。参见[维护说明](MAINTENANCE.md)。

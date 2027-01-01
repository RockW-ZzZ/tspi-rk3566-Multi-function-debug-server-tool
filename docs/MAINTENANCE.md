# 维护说明

本项目统一在 [RockW-ZzZ/tspi-rk3566-Multi-function-debug-server-tool](https://github.com/RockW-ZzZ/tspi-rk3566-Multi-function-debug-server-tool) 维护。后续开发、验证记录和版本文件放在此仓库。父级资源目录仅提供外部依赖。

## 代码与服务

以下路径相对 `firmware/tspi-terminal`。

| 文件或目录 | 职责 |
| --- | --- |
| `src/main.c`、`src/view.c` | 帧缓冲、触摸、页面、发送键盘及本地显示 |
| `src/rotation.c` | 帧缓冲局部旋转、evdev 坐标和已确认的方向 |
| `src/resources.c` | 资源采样、CPU 时间差及分接口流量差值 |
| `web/` | Cockpit 前端，通过已认证会话调用 `tspi-ctl` |
| `linux/hub.py` | 共享状态、串口独占、日志、操作队列与面板字段 |
| `linux/otg.py`、`usbnet.py`、`05-tspi-otg.*` | configfs、RNDIS/NCM、networkd 地址与租约 |
| `linux/disk.py`、`share.py` | TF 身份绑定、挂载、格式化和共享凭据 |
| `linux/control.py`、`upgrade.py` | 限定的本机特权操作，校验、签名和更新请求 |
| `linux/recovery-*`、`recovery-overlay.sh` | 一次性消费更新请求，检查分区、写入并读回 |
| `units/`、`install.sh` | 开机服务、权限和系统配置 |
| `tests/` | Python、键盘、隔离 chroot 与 QEMU 测试 |

修改界面字段时同步维护 `hub.panel`、`view.c` 和 `tests/test.py` 的字段数量与顺序。新增汉字后用 `tools/fonts.py`、Noto Sans SC 可变字体、fontTools 和 lv_font_conv 重新生成字形，再执行[构建与测试](BUILD.md)。修改芯片识别时核对真实 VID/PID、产品名及驱动，保留原设备路径和蜂窝串口排除规则。

## 中英文及网页屏幕

面板和网页共用 `web/en.json`。新增文字同步维护中文原文、英文译文和字库，修改词表后重新编译触屏。普通文字走 `text()`，同一行有多个元素时用 `span()` 指定左右边界。滚动按像素宽度决定，首尾各停留约 0.9 秒。切换语言时无需重启服务。

`tspi-panel.service` 在 `/run/tspi-panel` 创建权限为 0750 的运行目录。语言文件仅在本次开机有效，服务重启时保留。屏幕画面在物理旋转前从 LVGL 逻辑画面获取，遮挡共享密码区域后，经本地 `screen.sock` 交给 `tspi-ctl screen`。浏览器用已登录的 Cockpit 会话按需取帧，点击事件携带画面对应的布局编号。页面、触摸目标或角度发生变化时拒绝旧点击。没有增加网络监听端口。

以下为 `e96c93f` 版双语及网页屏幕功能的 10 个文件。仅适用于核对该次增量。当前版本还涉及 `control.py`、`disk.py`、`upgrade.py`、`backup.py`、`isp.py`、串口烧录依赖及 recovery，请按[完整构建说明](BUILD.md)部署。更新文件前先备份，保持已有的系统所有者和权限。触屏、后台及 CLI 为可执行文件。先停串口记录并确认没有进行中的设备任务，安装后执行 `sudo systemctl daemon-reload` 和 `sudo systemctl restart tspi-core tspi-panel`。重新登录 Cockpit，核对网页四个页签与语言。需要回退时恢复该组文件并移除仅本次新增的文件。

| 源码或产物 | 实板位置 |
| --- | --- |
| ARM64 `tspi_ui`、`linux/tspi-ctl` | `/usr/local/bin/tspi-ui`、`/usr/local/bin/tspi-ctl` |
| `linux/hub.py` | `/usr/local/libexec/tspi/hub.py` |
| `units/tspi-panel.service` | `/etc/systemd/system/tspi-panel.service` |
| `web/` 的 `app.js`、`index.html`、`style.css`、`screen.js`、`en.json`、`manifest.json` | `/usr/share/cockpit/tspi/` |

遇到无法连接时检查面板是否运行、当前登录账号是否属于 `tspi` 组，以及 `/run/tspi-panel/screen.sock` 的属主和权限。不要给网页进程直接访问帧缓冲、输入设备或共享密码文件的权限。

## 触屏单独更新与恢复

已有 R1.2 的板子可以只更新面板。将 ARM64 构建得到的 `tspi_ui` 和同一版本的 `units/tspi-panel.service` 放到板端同一临时目录。先核对目标机、程序架构和摘要，在该目录执行以下命令。更新只短暂重启触屏，保留原有 SSH 和设备后台。

```bash
set -eu
grep -q 'TSPI Debug R1.2' /etc/tspi-release
./tspi_ui --test
backup=$(sudo mktemp -d /var/backups/tspi-panel-XXXXXX)
echo "$backup"
sudo cp -p /usr/local/bin/tspi-ui /etc/systemd/system/tspi-panel.service "$backup/"
sudo install -m755 tspi_ui /usr/local/bin/tspi-ui.next
sudo install -m644 tspi-panel.service /etc/systemd/system/tspi-panel.service.next
sudo mv /usr/local/bin/tspi-ui.next /usr/local/bin/tspi-ui
sudo mv /etc/systemd/system/tspi-panel.service.next /etc/systemd/system/tspi-panel.service
sudo systemctl daemon-reload
sudo systemctl restart tspi-panel
systemctl is-active tspi-panel
```

如果需要回退，在同一会话中从 `$backup` 恢复 `tspi-ui` 和 `tspi-panel.service` 到上面对应位置，再执行 `daemon-reload` 和 `restart`。保留备份目录名，重连 SSH 后需重新设置变量。

方向存放于 `/var/lib/tspi-panel/rotation`。服务通过 systemd 的 `StateDirectory` 获得写权限，保持 `ProtectSystem=strict`。仅确认后才原子替换配置。文件缺失或内容异常时采用 0°。如无法触控，可以经 SSH 执行 `echo 0 | sudo tee /var/lib/tspi-panel/rotation`，然后执行 `sudo systemctl restart tspi-panel`。

资源页使用 `/proc/stat`、`/proc/meminfo`、`/proc/net/dev`、根文件系统统计和后台的 TF 挂载信息。GPU 优先读取 `/sys/class/devfreq/fde60000.gpu/load`，失败后读设备的 `utilisation`。更换内核或板型后要核对这些路径和接口名。新出现的网卡和计数回绕期间跳过该接口的一次差值。

## 实板检查

```bash
cat /etc/tspi-release
systemctl --failed
systemctl status tspi-core tspi-panel tspi-otg tspi-disk smbd ssh cockpit.socket
tspi-ctl status
tspi-ctl logs kernel
ip -br address
networkctl status otg0
nmcli device status
timedatectl timesync-status
findmnt /data
journalctl -b -u tspi-core -u tspi-panel -u tspi-otg -u tspi-disk --no-pager
```

- 仅本次停用触屏可执行 `sudo systemctl stop tspi-panel`，取消开机自启用 `sudo systemctl disable --now tspi-panel`，恢复用 `sudo systemctl enable --now tspi-panel`。停止进程可能保留最后一帧，操作前先退出密码页。
- OTG 不通时检查 `/sys/class/udc`、`/sys/class/net/otg0` 及 `journalctl -b -u tspi-otg`。只操作本项目的 gadget，避免抢占其他 USB 功能。切换模式时先保留可用的 Wi-Fi 或现场触屏。
- 校时异常时检查 `ip route`、`resolvectl status` 和 `journalctl -b -u systemd-timesyncd`。保留有线网口及 OTG 的 `RequiredForOnline=no`，以便 Wi-Fi 单独联网时可正常同步。时间服务器在 `linux/80-tspi-time.conf`。
- 网口初始化超时时查看 `journalctl -b -k | grep -Ei 'stmmac|gmac|eth0'`，检查实板供电、PHY 和网线。要分别记录初始化、链路协商和 DHCP。不要仅凭服务显示 active 判断链路可用。
- 换卡使用「一键挂载」建立新绑定。记录存放在 `/var/lib/tspi-disk/card.json`。格式化失败先停日志、关共享文件、查 `lsblk -f` 和 `findmnt`。不要用固定盘符强制清除。
- 需更换 Samba 密码时用 `sudo /usr/local/libexec/tspi/share.py reset`，重新打开触屏共享页并更新 Windows 凭据。密码文件由 root 和面板服务的专用组读取，禁止将其放进状态接口、截图、构建模板或仓库。

## 串口烧录与时间

- `linux/isp.py` 在非特权后台执行。先检查串口占用和文件，确认时重新读取并绑定设备、型号和文件。写入期间禁止串口助手抢占。ESP32-S3 调用 [esptool 的 ROM 接口](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/advanced-topics/serial-protocol.html)。CH58x 沿用 CircuitBench 的 ISP 命令流程，核对 [WCH 串口帧](https://github.com/ch32-rs/wchisp/blob/f51b1ce729d1b3e85e3756ce41c1fb29f1a39dd8/src/transport/serial.rs)和[设备表](https://github.com/ch32-rs/wchisp/blob/f51b1ce729d1b3e85e3756ce41c1fb29f1a39dd8/devices/0x16-CH58x.yaml)。CH584M 和 CH585 分别核对 ID 0x84 和 0x85，不能跳过型号校验。
- `timedatectl status` 可检查时区、NTP 和同步状态。直连地址的 Cockpit 页面在登录后采用浏览器 IANA 时区，其他地址可点按钮同步。板端验证时区名，再调用 `timedatectl set-timezone`。客户端不提供系统时钟值。
- 用户点「联网校时」或「立即校时」时，后台执行 `tspi-ctl timesync` 对应的固定操作。`control.py` 重启 `systemd-timesyncd`，最多等 25 秒，检查 `/run/systemd/timesync/synchronized` 的时间戳是否更新。`tspi-ctl status` 的 `busy`、`notice` 分别反映进度和结果。可用 `timedatectl timesync-status` 确认响应。旧同步标记或服务启动成功均不足以判定本次成功。

## 更新与恢复

1. 编译机使用 `$HOME/.config/tspi-rk3566/firmware-signing.pem` 中的 Ed25519 私钥。文件权限为 0600，请单独保管离线备份。仓库只保存 `linux/update-public.key.txt`。丢失私钥后，现有设备无法验证新私钥签发的包，须通过可信整包重新部署信任公钥。
2. `python3 -B linux/upgrade.py verify <目录>` 用于构建机校验。板上执行 `tspi-ctl verify` 后轮询 `tspi-ctl status` 的 `busy` 与 `update` 字段。检查签名、板型、长度、整包和分区摘要。成功校验本身不会安排重启。
3. 经确认后，更新服务在 eMMC 的 `/userdata/.tspi-update` 写入一次性记录，recovery 核对介质、分区位置和长度，重新校验 TF 文件，再依次写入 rootfs、boot 并读回。不能通过把脚本或标记文件放在 TF 上启动更新。
4. 若校验阶段停止，查看 `/userdata/.tspi-update/result.log` 和 `journalctl -b -u 'tspi-control@*'`。若已开始写入后中断或无法启动，请在能稳定供电的条件下使用已验证的 PC 整包恢复。PC 重刷覆盖 eMMC，先收集可恢复的日志和数据。
5. `/data/img-update` 是唯一的固件目录。内核启动期间厂商脚本可能把同一张卡多次挂到 `/mnt/sdcard`。先核对所有挂载层的设备号、文件系统和根目录，只解除重复层，再只读重挂并核实挂载选项。其他设备、不同路径或子目录挂载均拒绝。成功日志末行为 `TSPI_UPDATE_VERIFIED`，写入前失败时原系统仍可启动。
6. 手动备份通过 `backup.py` 在私有挂载命名空间组合系统文件，使用板内临时目录构建 ext4 并检查，拼接 64 MiB boot 和根镜像后写到卡上。校验通过才出现正式文件。原机 `/userdata/.tspi-update` 的备份记录绑定板卡和内容摘要。不要接受 TF 卡提供的校验记录。备份和配置含隐私，勿上传。
7. 系统升级只更新 boot 和 rootfs。早期 recovery 不支持本版目录和恢复记录格式，初次部署应使用匹配的可信整包。维护前确认机器和分区布局、备份、供电、恢复路径。未核对写入日志及根分区身份前，不能凭 R1.2 字样或重连判定成功。

## 版本交付

同步修改版本标识、打包目录、更新清单、界面和文档。运行单元测试、模拟测试、拆包校验、实板启动和 Windows 直连测试。验证记录明确区分模拟测试、实板测试和未测项。

Git 仅提交源码、文档与外壳加工文件。镜像、分卷、签名清单和构建产物只在本地归档。提交前用 `git diff --cached --name-only` 检查文件列表，用 `git check-ignore` 确认 `release/` 和 `output/` 已排除。现场 Wi-Fi、账号、真实设备备份、SDK、第三方原厂资料和私钥均不得入库。

[返回首页](../README.md)

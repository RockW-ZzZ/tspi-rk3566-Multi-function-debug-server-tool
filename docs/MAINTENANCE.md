# 维护说明

本项目统一在 [RockW-ZzZ/tspi-rk3566-Multi-function-debug-server-tool](https://github.com/RockW-ZzZ/tspi-rk3566-Multi-function-debug-server-tool) 维护。后续开发、验证记录和版本文件放在此仓库。父级资源目录仅提供外部依赖。

## 代码与服务

以下路径相对 `firmware/tspi-terminal`。

| 文件或目录 | 职责 |
| --- | --- |
| `src/main.c`、`src/view.c` | 帧缓冲、触摸、页面、发送键盘及本地显示 |
| `web/` | Cockpit 前端，通过已认证会话调用 `tspi-ctl` |
| `linux/hub.py` | 共享状态、串口独占、日志、操作队列与面板字段 |
| `linux/otg.py`、`usbnet.py`、`05-tspi-otg.*` | configfs、RNDIS/NCM、networkd 地址与租约 |
| `linux/disk.py`、`share.py` | TF 身份绑定、挂载、格式化和共享凭据 |
| `linux/control.py`、`upgrade.py` | 限定的本机特权操作，校验、签名和更新请求 |
| `linux/recovery-*`、`recovery-overlay.sh` | 一次性消费更新请求，检查分区、写入并读回 |
| `units/`、`install.sh` | 开机服务、权限和系统配置 |
| `tests/` | Python、键盘、隔离 chroot 与 QEMU 测试 |

修改界面字段时同步维护 `hub.panel`、`view.c` 和 `tests/test.py` 的字段数量与顺序。新增汉字后用 `tools/fonts.py`、Noto Sans SC 可变字体、fontTools 和 lv_font_conv 重新生成字形，再执行[构建与测试](BUILD.md)。修改芯片识别时核对真实 VID/PID、产品名及驱动，保留原设备路径和蜂窝串口排除规则。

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

## 更新与恢复

1. 编译机使用 `$HOME/.config/tspi-rk3566/firmware-signing.pem` 中的 Ed25519 私钥。文件权限为 0600，请单独保管离线备份。仓库只保存 `linux/update-public.key.txt`。丢失私钥后，现有设备无法验证新私钥签发的包，须通过可信整包重新部署信任公钥。
2. `python3 -B linux/upgrade.py verify <目录>` 用于构建机校验。板上执行 `tspi-ctl verify` 后轮询 `tspi-ctl status` 的 `busy` 与 `update` 字段。检查签名、板型、长度、整包和分区摘要。成功校验本身不会安排重启。
3. 经确认后，更新服务在 eMMC 的 `/userdata/.tspi-update` 写入一次性记录，recovery 核对介质、分区位置和长度，重新校验 TF 文件，再依次写入 rootfs、boot 并读回。不能通过把脚本或标记文件放在 TF 上启动更新。
4. 若校验阶段停止，查看 `/userdata/.tspi-update/result.log` 和 `journalctl -b -u 'tspi-control@*'`。若已开始写入后中断或无法启动，请在能稳定供电的条件下使用已验证的 PC 整包恢复。PC 重刷覆盖 eMMC，先收集可恢复的日志和数据。

## 版本交付

同步修改版本标识、打包目录、更新清单、界面和文档。运行单元测试、模拟测试、拆包校验、实板启动和 Windows 直连测试。验证记录明确区分模拟测试、实板测试和未测项。

Git 仅提交源码、文档与外壳加工文件。镜像、分卷、签名清单和构建产物只在本地归档。提交前用 `git diff --cached --name-only` 检查文件列表，用 `git check-ignore` 确认 `release/` 和 `output/` 已排除。现场 Wi-Fi、账号、真实设备备份、SDK、第三方原厂资料和私钥均不得入库。

[返回首页](../README.md)

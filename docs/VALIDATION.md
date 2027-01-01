# R1.2 验证记录

验证日期为 2027-01-01，使用泰山派 RK3566 2 GB + 16 GB、3.1 英寸 DSI 屏、256 GB exFAT TF 卡和 Windows 笔记本。测试期间未连接网线。固件已归档到本地 `release/R1.2`，不随源码分发。

## 实板和 Windows

| 项目 | 结果 |
| --- | --- |
| eMMC 安装 | RKDevTool v2.92 检出一台 Loader，三星存储 14930 MB，整包下载成功。板上回读 U-Boot、boot、recovery 的有效长度，摘要均与构建清单相同 |
| 系统和触摸 | Ubuntu 22.04.5 LTS、Linux 6.1.141、DSI 480 × 800。识别触摸输入，面板服务正常，板端 19 个页面布局测试通过。未逐个手测所有按钮 |
| OTG 直连 | Windows 自动加载 Remote NDIS Compatible Device。关闭后板端网卡和 Windows 地址消失。切到 NCM 后自动加载 UsbNcm Host Device。两种模式均用 DHCP 获得 `192.168.7.1/30` 并 SSH 登录板端 `192.168.7.2` |
| 开机恢复 | 切回 RNDIS 再关闭，普通重启后恢复 RNDIS、DHCP 和 SSH。重启后无失败的 systemd 单元 |
| Wi-Fi 与校时 | 实板连接 WPA2 热点，重启后自动重连。同一局域网通过 Wi-Fi 登录并匹配 OTG 的 SSH 主机密钥。初版在有线离线时无法校时，修复后自动同步到 ntp1.aliyun.com，状态与界面字段一致 |
| TF 卡 | 单卷 exFAT，在初版上用一键挂载绑定并重启复测。修正版将首次识别放宽到任意容量的单个可挂载 SD 卷，保留换卡身份检查。旧绑定重启复用通过。实卡未执行格式化 |
| Samba | 独立密码通过身份验证，签名 SMB 写入、读回和删除临时文件均成功。Windows 原生 SMB 将两个更新文件传入 `TF\firmware`，协商 AES-128-CMAC。重启后文件保留 |
| 更新校验 | 实板使用 `tspi-ctl verify` 通过签名、整包和分区检查，返回 R1.2 及最终摘要。TF 和 eMMC 类型、分区起点与长度符合预期。无待执行重装请求 |
| 日志和网页 | 读取本次启动的 180 条内核日志，Cockpit HTTPS `/ping` 从 Windows 经 OTG 返回成功。未测试完整网页登录流程 |

## 镜像对应关系

先用 PC 刷入 R1.2 首个实测包，SHA-256 为 `15f13e6b445caa06e2f8b443c8ea2ea17a97d4d4b547b8b01306ed1ee4a8c29f`。实测后调整了 `20-gmac.network`、`30-wired.network` 和 `disk.py`，同步部署到实板并重启，重新打包签名。比对了实板与最终系统模板的 33 个应用、服务和配置文件，结果一致。U-Boot、boot、recovery 未变。

最终 `update.img` 长 2,304,631,370 字节，SHA-256 为 `e308473d12734c371e8bf2beda4381d7656fc90bbce44aa9cb9cb690072eb484`。板端已校验该包，未再用最终包整盘重刷。本地分卷已在 Windows 空目录还原，整包与签名清单摘要与原件一致。

## 构建和隔离测试

- 13 个 Python 单元测试、2 个 CTest 用例及网页脚本语法检查通过。伪终端测试包含 HEX 字节，键盘测试覆盖输入、清空、退格和发送。LVGL 主机与 ARM64 环境均通过 19 个页面布局检查。
- 将 RKFW 解包后比对九项构建输入，核对 boot、recovery 的设备树及 recovery ramdisk，验证签名和 SHA-256。使用 recovery 用户空间把最终包中的 rootfs 和 boot 写入临时普通文件，读回比对通过。
- 使用独立的 ARM64 QEMU 测试内核、模拟 USB 控制器和模拟 SD 卡。验证 RNDIS、NCM、SSH、校时、空卡及重复格式化、挂载、重启保留数据、共享认证与文件读写。生产内核未启用 dummy_hcd。

## 未通过或未覆盖

- **有线网口初始化超时。** 本次实板未插网线，`eth0` 多次报告 `Failed to reset the dma`，重载驱动后仍出现。实测 PHY ID 为 `0x0000ffff`，根因未确定。R1.1 和 R1.2 的设备树逐字节一致，内核配置差异仅涉及 USB 网络功能。待现场检查供电、PHY、网线、链路协商与 DHCP。
- 本次未枚举到 EC20 或外接 USB-UART。模块拨号、实物串口型号、物理收发和 DEBUG 接线需补测。完整触摸交互、共享密码肉眼核对及外壳加工装配也未验证。
- 实板 TF 更新验证止于校验，未在该设备执行 recovery 写回、断电恢复或 TF 格式化。后续请用已备份的测试设备和空卡做破坏性验证。

[返回首页](../README.md)

# 泰山派 RK3566 多功能调试工具

用立创泰山派、3.1 英寸 MIPI 触屏和 4G-HUB 扩展板组成便携调试终端。可在屏幕上收发串口数据、查看内核消息、管理 TF 卡，也可从 Windows 经 Type-C 数据线登录 SSH、访问网页和共享文件夹。

**R1.2**　Ubuntu Server 22.04.5 LTS ARM64 · Linux 6.1.141 · LVGL 9.0.0 · 480 × 800

[tspi-rk3566-Multi-function-debug-server-tool](https://github.com/RockW-ZzZ/tspi-rk3566-Multi-function-debug-server-tool) 是本项目的独立维护仓库。当前适配泰山派 RK3566 2 GB + 16 GB eMMC，不适用于其他 RK3566 NAS 或 RK3506 板。

[功能说明](docs/FEATURES.md) · [使用与升级](docs/USAGE.md) · [维护说明](docs/MAINTENANCE.md) · [源码构建](docs/BUILD.md) · [验证记录](docs/VALIDATION.md) · [物料清单](docs/BOM.md)

## 从 Windows 直连

1. 在已安装 R1.2 的板上，通过 OTG 数据口连接电脑。首页显示板端地址，点进 OTG 查看电脑取得的 DHCP 地址。
2. 在 PowerShell 运行 `ssh nas@192.168.7.2`。网页工作台位于 [https://192.168.7.2:9090/tspi](https://192.168.7.2:9090/tspi)。首次连接先核对设备身份并修改系统密码。
3. 打开触屏「TF 数据盘 → 网络共享」，在 Windows 文件资源管理器输入 `\\192.168.7.2\TF`。用户名为 `nas`，共享密码以该页显示为准。

<table><tr><th>首页</th><th>OTG 地址</th><th>HEX 键盘</th></tr><tr><td><img src="docs/images/home.png" width="245" alt="首页及 OTG 入口"></td><td><img src="docs/images/otg.png" width="245" alt="虚拟网卡和电脑 IP"></td><td><img src="docs/images/hex.png" width="245" alt="十六进制发送键盘"></td></tr></table>

以上为 ARM64 模拟环境运行固件界面的画面。网络、卡容量及时间以实际设备为准。

## R1.2 固件与安装

本仓库提供源码、文档和外壳加工文件。固件整包、分卷及签名清单仅在本地归档，R1.2 尚未公开发布。自行构建请先查看[构建依赖和签名要求](docs/BUILD.md)。

**首次从 R1.1 升级须用 RKDevTool 刷入完整镜像，会覆盖 eMMC。** 已安装 R1.2 后，可将配套的 `update.img` 和 `update.json` 放入 TF 卡进行签名更新。操作前请阅读[安装与备份说明](docs/USAGE.md)。

已实测 Windows RNDIS、NCM、SSH、Wi-Fi、校时、TF 自动挂载和 SMB 文件传输。本次实板有线网口出现初始化超时，TF 重装只完成实板校验与模拟写入。详见[验证记录](docs/VALIDATION.md)。

## 外壳和代码

- [外壳 R6](hardware/R6/README.md) 包含整壳 STEP、三个分件 STEP、六面 UV 直印 DXF、定位图及[加工压缩包](hardware/R6/TSPI-31-R6-Print-UV.zip)。外壳与固件分别编号。
- [固件源码](firmware/tspi-terminal) 包含触屏、Cockpit 网页、设备服务、系统更新程序、安装和测试脚本。[构建辅助文件](firmware) 保留基础内核配置与分区清单。
- SDK、官方资料、构建缓存、签名私钥、设备备份均在仓库之外。项目许可见 [LICENSE](LICENSE)，第三方组件见[许可文本](firmware/tspi-terminal/licenses)。系统及第三方软件沿用各自许可。

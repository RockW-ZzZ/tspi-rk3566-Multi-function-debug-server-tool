# 泰山派 RK3566 调试工具物料清单

[R7 外壳装配](hardware/R7/README.md) · [装配手册](hardware/R7/TSPI_R7_Assembly_Manual.pdf) · [文档维护](agent.md)

按组装一台调试工具列出 16 项物料。前三项可点击立创商城料号查看商品和随附配件。其余项目按规格选购，未指定料号。

| 序号 | 物料 | 厂商型号或规格 | 立创商城料号 | 单台用量 |
| --- | --- | --- | --- | --- |
| 1 | 泰山派 4G-USB HUB 扩展板 | `LCKFB-TSPI-EXP4GHUB2ETH100HS` | [C22440611](https://item.szlcsc.com/24087156.html) | 1 套 |
| 2 | 3.1 英寸 MIPI 触摸屏扩展板 | `LCKFB-mipi-3.1inch-screen` | [C42388916](https://item.szlcsc.com/44319751.html) | 1 片 |
| 3 | 泰山派 RK3566 2 GB + 16 GB | `LCKFB-TSPI-RK3566-2G-16G` | [C19273641](https://item.szlcsc.com/20558171.html) | 1 套 |
| 4 | 铜柱 | M2.5 × 20 mm | — | 4 个 |
| 5 | 螺母 | M2.5 | — | 1 个 |
| 6 | 杯头内六角螺丝 | M5 × 40 mm | — | 4 个 |
| 7 | 六角螺母 | M5 | — | 4 个 |
| 8 | 风扇平头螺丝 | M3 × 15 mm | — | 4 个 |
| 9 | 六角螺母 | M3 | — | 4 个 |
| 10 | 同向 FPC 排线 | 间距 0.3 mm，39 Pin，长 80 mm | — | 1 条 |
| 11 | TF 内存卡 | microSD，容量自选 | — | 1 张 |
| 12 | 4G 蜂窝模块 | EC20 | — | 1 个 |
| 13 | IPEX 转 SMA 转接线 | 长 50 mm | — | 2 个 |
| 14 | 4G 天线 | SMA 接口 | — | 1 个 |
| 15 | Wi-Fi 天线 | SMA 接口 | — | 1 个 |
| 16 | 直流风扇 | 30 × 30 × 7 mm，5 V | — | 1 个 |

## 选型与装配

- [R7 外壳装配手册（PDF）](hardware/R7/TSPI_R7_Assembly_Manual.pdf)按现用 M3 × 15 mm 平头螺丝和 M3 螺母固定风扇。试装检查螺尾和板组间隙。风扇正极接排针 5V，负极接 GND。
- 主板套件含 1 片泰山派 RK3566 开发板，配置为 2 GB 内存和 16 GB eMMC。
- 屏幕使用 480 × 800 的 3.1 英寸 MIPI 触摸屏。装配前核对屏幕、触摸和扩展板的排线及方向。
- 核对套件内附排线和紧固件，按单台用量补齐。两条 IPEX 转 SMA 转接线分别用于 4G 和 Wi-Fi 天线。使用 EC20 拨号还需准备适用的 SIM 卡。
- R7 上盖为屏幕板自带的 MIC2 开孔，无需另购麦克风。已有 [R6 外壳](hardware/R6/README.md)时只需更换[上盖](hardware/R7/TSPI-31-R7-Upgrade.zip)。
- R7 外壳未留独立 TF 卡孔，需使用 TF 卡时请在合壳前插入。外壳打印件、供电、线材和其他附件的采购信息待补充。

[项目首页](README.md) · [R7 外壳与加工资料](hardware/R7/README.md) · [使用说明](docs/USAGE.md)

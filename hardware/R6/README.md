# TSPI-31 外壳 R6

**[外壳装配手册（PDF，6 页）](TSPI_R6_Assembly_Manual.pdf)**　包含备料、装配顺序、排线与天线走线、上电检查和拆机取卡。风扇按 30 × 30 × 7 mm、5 V 选用。用 4 颗 M3 × 20 mm 平头螺丝和 4 个 M3 六角螺母固定，试装确认螺尾间隙。正极接排针 5V，负极接 GND。

![上盖、底座和一体中框](r6-parts.png)

[正面渲染](r6-front.png) · [网口侧渲染](r6-lan.png) · [单台物料](../../BOM.md) · [文档维护](../../agent.md)

裸壳外形为 96 × 67 × 44.664 mm。用[整壳 STEP](TSPI_R6_Shell.step)查看装配关系。委托加工时使用[打印和 UV 文件包](TSPI-31-R6-Print-UV.zip)，每个分件各一件。

| 分件 | 材料颜色建议 | 直印面 |
| --- | --- | --- |
| [上盖](01_STEP/R6_01_Cap.step) | 浅色 | [顶面](03_UV/R6_01A_TOP.dxf)、[后沿](03_UV/R6_01B_REAR.dxf) |
| [底座](01_STEP/R6_02_Base.step) | 深石墨色 | 无 |
| [一体中框](01_STEP/R6_03_Frame.step) | 浅色 | [前面](03_UV/R6_03A_FRONT.dxf)、[后面](03_UV/R6_03B_REAR.dxf)、[进风端](03_UV/R6_03C_INLET.dxf)、[网口端](03_UV/R6_03D_LAN.dxf) |

按[加工说明](Print_Notes.txt)输出 DXF 模型空间的实色填充，单位 mm，比例 1∶1，保持原方向和原点。定位图和尺寸线不参与喷印。路径层与填色层只选一组，检查字孔和边距。外壳未留独立 TF 卡孔，装壳前先装卡。

[六面定位图](R6_UV_Position.pdf) · [上盖定位图](R6_UV_Cap.pdf) · [坐标表](UV_faces_mm.csv) · [文件校验清单](SHA256SUMS)

修改结构或丝印后应同时更新分面文件、定位图、加工包和校验清单，并保留原版本的配套关系。

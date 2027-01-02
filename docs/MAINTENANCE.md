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
| `src/hid.inc`、`hid-module.sh`、`tspi-panel.service` | 本机触摸转 HID 键鼠报告、配套模块编译和面板停止时释放按键 |
| `linux/otg.py`、`usbnet.py`、`05-tspi-otg.*` | configfs、RNDIS/NCM、networkd 地址与租约 |
| `linux/disk.py`、`share.py` | TF 身份绑定、挂载、格式化和共享凭据 |
| `linux/control.py`、`upgrade.py` | 限定的本机特权操作，校验、签名和更新请求 |
| `linux/recovery-*`、`recovery-overlay.sh` | 一次性消费更新请求，检查分区、写入并读回 |
| `units/`、`install.sh` | 开机服务、权限和系统配置 |
| `tests/` | Python、键盘、隔离 chroot 与 QEMU 测试 |

修改界面字段时同步维护 `hub.panel`、`view.c` 和 `tests/test.py` 的字段数量与顺序。新增汉字后用 `tools/fonts.py`、Noto Sans SC 可变字体、fontTools 和 lv_font_conv 重新生成字形，再执行[构建与测试](BUILD.md)。修改芯片识别时核对真实 VID/PID、产品名及驱动，保留原设备路径和蜂窝串口排除规则。

## 物联网与浏览器

- **Modbus RTU**　`src/modbus.inc` 通过 `/run/tspi-modbus.sock` 调用 `linux/modbus.py`。服务以 `tspi` 和附加组 `dialout` 运行，仅允许串口列表中的设备。EC20 的 AT 端口会被过滤。无可用串口时仍能解析帧、预置和监视模拟寄存器。模拟从机在切换页面后继续工作，先在页面停止，再用串口助手或烧录程序。
- **Web 物联网**　`web/modbus.js` 通过已有 Cockpit 会话调用 `tspi-ctl modbus`，从标准输入传入 JSON。服务通过本地套接字复用触屏的串口和模拟寄存器。仅授予 `tspi` 组读写权限，出厂 `nas` 已加入该组，无需新增网络端口或管理员权限。报文解析与寄存器监视为只读操作，长整型数值用字符串传输。
- **版本匹配**　网页、`tspi-ctl`、`modbus.py` 和 `tspi-modbus.socket` 要一起更新。若页面报状态读取失败，检查 `id nas` 和 `stat /run/tspi-modbus.sock`，应为 `tspi:tspi`、0660。确认串口空闲且没有需要保留的模拟值，再重载 systemd 并重启相关套接字和服务。用 `printf '%s\n' '{"op":"status"}' | tspi-ctl modbus` 在普通会话检查状态。
- **定位串口问题**　检查 `journalctl -b -u tspi-modbus.service`、端口占用、站号、波特率、校验位及停止位。超时先核对收发接线、RS-485 转换器方向和终端匹配。CRC 错误检查帧边界和串口配置，写单个或多个寄存器的回显必须匹配。返回 `exception 01/02/03` 分别检查功能码、地址和数量或数值。用例覆盖虚拟串口、超时和错误响应。现场先读已知寄存器，再经授权写入专用测试地址。
- **字节序**　每个数值先以大端编码，按配置交换字内字节、逆序排列 16 位寄存器或同时执行两者，解析时做逆变换。模拟的保持寄存器和输入寄存器区各 65,536 个 16 位字。进程退出后清空。
- **浏览器**　`src/browser.inc` 通过本地套接字向独立账户 `tspi-browser` 下的 WebKitGTK 请求画面。排查 `systemctl status tspi-browser.socket` 和 `journalctl -b -u tspi-browser.service`，确认 Xvfb、GTK、中文字体、系统时间及域名解析。无下载时退出页面或连续 120 秒未收到请求，进程会退出，按需再次启动。
- **下载与隐私**　服务将 `/home/nas/Downloads/Browser` 绑定到专用工作目录的 `Downloads`，目录归 `tspi-browser:nas`，权限 2770。检查空间、权限和是否有 3 个在途下载。最终文件由 nas 组读取，不能覆盖同名文件。历史保存在 `/var/lib/tspi-browser/history.json`，通过界面清空。避免把历史和下载文件写入公共构建或测试日志。

### 浏览器响应缓慢

实板一次 Xvfb 窗口采集处理 1,224,960 字节。连续 25 次测得中位耗时约 26 ms，P95 约 32 ms。当前 WebKit 关闭硬件加速，LVGL 浏览页的更新间隔为 220 ms，即使页面已加载，每秒也只能更新约 4.5 次。按住触屏时还会跳过重绘，拖动比点击更明显。排查时用本地静态页区分网络等待与绘制延迟，分别记录屏幕抓帧和 UI 刷新间隔。此次测量未调节刷新策略。

## OpenCode、Codex、语音和余额

**终端工具**　板载 [OpenCode 2.7.0](https://github.com/anomalyco/opencode/releases/tag/v2.7.0) 和 [Codex CLI](https://developers.openai.com/codex/cli/) 0.180.0。用 Cockpit「终端」的 PTY 打开完整 TUI。屏幕「AI」可为两种工具分别新建对话，屏幕和网页各自按工具显示统计。网页配置和任务表单用于 OpenCode。两种工具分别管理授权和会话。

- **入口**　`/usr/local/bin/opencode` 指向 `linux/agent.py`。无参数且连接本地 `tspi-work.service` 的 PTY 时进入文本模式。SSH 与网页终端使用原生 TUI。用 `--chat`、`--tui` 和 `--version` 分别检查模式和版本。V2 默认复用后台服务，启动器用 `--standalone` 隔离当前配置，避免不同服务和权限互相影响。已有交互会话时在独立 PTY 复现。
- **网页**　Cockpit 以登录用户调用 `opencode --tspi-api`，请求从标准输入送入。检查 `systemctl status tspi-agent.socket`、`journalctl -b -u tspi-agent.service` 和 `/run/tspi-agent.sock` 的所有者及权限。仅允许 `nas` 访问，不开放额外 TCP 监听。网页与小屏文本模式各自启动只读任务。需要命令或编辑时用原生终端逐次授权。
- **凭据**　`~/.local/state/tspi-agent` 目录权限 0700。第三方配置位于 `profiles.json`，密钥另存 0600 明文文件。自定义模式隔离 XDG 目录。官方授权检查旧版 `auth.json` 和 `~/.local/share/opencode/opencode.db` 中的 `credential`，常规状态只返回登录类型。按[官方迁移说明](https://opencode.ai/docs/migrate-v1/)检查配置和权限，授权命令用 `opencode auth login openai` 等位置参数。切换配置不删除历史会话。
- **多接口**　沿用 `profiles.custom` 存放当前第三方配置，其他配置按稳定 ID 保存。旧单条配置可直接读取。切换、删除及编辑后检查当前项、其他配置、原生登录和已关联的 Codex 密钥文件。切换 OpenCode 账户后重置当前对话入口，防止跨账户续聊。更换配置时先等待任务结束。
- **明文查看**　Cockpit 以登录用户身份调用 `opencode --tspi-api`。仅进入或刷新 AI 配置时及保存后读取 `inventory`，点选官方账号时单独调用 `login_detail`。不执行 Codex 外部认证命令。常规状态、触屏、日志和浏览器持久化存储不得包含密钥。检查切换标签后已清空页面和令牌。泄露后请在服务商处撤销或轮换。
- **OpenCode 统计**　显示最近 30 个顶层会话。V2 的 `session_v2` 与 `session_message` 可能和 V1 的 `session`、`message` 同时存在。优先显示 V2，用会话 ID 排除已迁移条目，保留尚未迁移的 V1 记录。当前网页任务由进程追踪，其他会话结合空闲结果和消息时间判定。长期无更新可能显示空闲。缺失的 Token 数按零显示。
- **升级与回退**　暂停新任务，确认没有执行中的请求或 CLI，再备份两个用户数据目录中的数据库、WAL、授权文件和旧程序，备份仅留在本机且限管理员访问。替换程序后核对旧会话数及输入、输出、思考、缓存读取字段。回退前另外导出升级后的会话，配对还原 V1 程序和 V1 数据库，避免 V1 写入已升级的数据库。
- **Codex**　`/usr/local/bin/codex` 指向原生 ARM64 软件包。保持程序、命令辅助进程、沙箱及资源目录的相对路径。运行 `codex --version` 后在 Cockpit 检查启动页、键盘输入、调整终端大小和退出。自定义模型需要兼容 Responses API。可依照[配置参考](https://developers.openai.com/codex/config-reference/)用 `auth.command` 读取用户私有密钥文件。不要将凭据或包含地址的设备配置复制到开发机、仓库、镜像模板或截图。
- **屏幕任务**　`tspi-work` 以 `nas` 访问 `tspi-agent`，两种工具各有一个当前屏幕任务，与网页表单独立。OpenCode 使用只读工具，Codex 使用 [Codex exec](https://developers.openai.com/codex/noninteractive/) 的 JSON 事件、只读沙箱与 `resume`。提示词由标准输入传递。每次升级 CLI 都要复核新建、续聊、停止、错误及统计。增量更新前检查网页任务、两种屏幕任务及终端均空闲。重启代理会中断正在执行的任务。
- **模型选择**　`src/ai.inc` 通过 `tspi-work` 转发 `meta`、`list`、`refresh`，在下一次 `send` 附带模型 ID。`linux/agent.py` 按工具缓存列表 5 分钟，异步获取最多 1500 条上游记录，筛掉明确不支持文本输入或输出的模型。自定义接口读取 `/models`，仅在 Codex 的地址和已保存的第三方地址一致时共用列表凭据。官方 OpenCode 读取 CLI 列表，官方 Codex 读取本地 `models_cache.json`。若无列表，检查当前提供商、地址、权限和缓存，或手输完整 ID。列表可见不保证模型支持聊天或 Responses API。
- **续聊与恢复**　`~/.local/state/tspi-agent/panel-{opencode,codex}.json` 仅原子写入最近屏幕任务的 ID、模式、模型覆盖值和状态。重启后按最近会话及模式校验引用。该文件不保存问题、回复或密钥，原生 CLI 仍按各自规则保留历史。更新面板、代理和词表后重启面板、工作台与代理服务，复查两个工具的入口和默认配置。
- **Codex 统计**　`linux/ledger.py` 只读 `~/.codex/state_*.sqlite` 最高版本中的 `threads`，取最近 30 个未归档会话，在 `~/.codex/sessions` 下按会话 ID 核对 JSONL 文件，从尾部读取任务事件与最新 `token_count.info.total_token_usage`。累计数据取最后一条有效记录，不能把每条快照相加。用量缺失、文件迁移或超过尾部 8 MiB 的扫描范围可能显示横线。没有结束事件且超过 5 分钟未更新时按空闲显示。统计列表不含提示词或回复正文。

### 语音输入与查询服务

- **路径**　只有实体屏幕可从 AI 对话页启动识别。面板通过 `/run/tspi-voice.sock` 请求中英混说或英语。`tspi-voice.service` 以 `tspi` 用户和 `audio` 附加组运行，限制为 Unix 套接字，使用独立网络命名空间，内存上限 650 MiB。空闲约 45 秒退出。检查 `systemctl status tspi-voice.socket`，空闲时服务未运行属正常现象。
- **设备**　查看 `cat /proc/asound/cards` 和 `ls /dev/snd/pcm*C*c`，先找 USB 录音设备，再尝试板载声卡。实板有 RK809 捕获节点。若 `Capture MIC Path` 为 `MIC OFF`，录音期间临时改为 `Main Mic`，结束后恢复。已有输入选择会保留。若服务被强行终止，应检查混音器状态。捕获节点存在不代表麦克风已经接好。
- **转写**　FFmpeg 通过 ALSA 读取 16 kHz 单声道 16 位 PCM，每次最长 20 秒。面板失联超过 5 秒时丢弃正在录制的音频。进入对话页时预加载 SenseVoiceSmall，首次冷加载约十几秒，后续可复用。查看 `journalctl -b -u tspi-voice.service` 和模型目录。日志中不要记录音频或文本。
- **云端优先**　`tspi-asr.socket` 仅供 `tspi` 访问，`tspi-asr.service` 以 `nas` 运行。只用配置的 HTTPS 地址，不跟随重定向。在录音开始前固定配置版本，若配置改变、接口超时或未返回有效文字，同一段音频回退到本地。云端模式会在录音结束后上传，当次失败不代表上游没有计费。仅本地模式不上传音频。关闭网络后可用合成样音验证回退。
- **余额**　`linux/balances.py` 使用登录用户的独立配置，按请求查询，屏幕和网页共用最近值。对照[三种服务的字段与权限](USAGE.md#ai)，同时维护自定义 JSON 路径和数字校验。请求明确声明 `Accept: application/json` 和应用的 `User-Agent`。排查 403 时同时核对服务商要求的密钥类型、权限和客户端请求头。服务重启清空查询缓存。模型名不决定服务商。不要自动将模型密钥转交给账单接口。
- **凭据和备份**　语音、余额配置分别在 `~/.local/state/tspi-agent/asr.json`、`balances.json`，权限 0600，包含明文密钥。常规轮询只返回地址、选项和密钥保存状态。新建固件前检查整个目录为空或不存在。备份含用户数据时单独保护备份。
- **字符显示**　LVGL 内置菜单字形优先，动态文本按需从遍黑体、文泉驿和 GNU Unifont 补字，终端保留等宽单元格。检查 `libfreetype.so.6`、`/usr/local/share/fonts/tspi` 和文件读取权限。串口按行拼接分片，优先解码 UTF-8，再试 GB2312 和 GB18030。字节序列同时合法时可能无法判断真实编码。TF 日志保留原始字节。
- **复测**　离线测试中英混说、英语、录音取消和用户确认，另行验证实际麦克风和云端返回。检查云端可用、断网和仅本地三条路径，以及同步屏幕不能开启录音。向实际服务上传录音或发起付费测试需用户授权。

## 终端、文件和容器服务

- 板端 `tspi-work.socket` 通过 `/run/tspi-work.sock` 按需启动 `tspi-work.service`。服务以 `nas` 运行，核对对端身份，只接收本地面板用户 `tspi` 的请求。排查时看 `systemctl status tspi-work.socket`、`journalctl -b -u tspi-work`。重启此服务会中断终端和复制任务。
- `src/console.inc` 仅在终端前台读 USB 键盘，退出时释放设备。字号存在 `/var/lib/tspi-panel/terminal-size`。修改字体或窗口后检查 PTY 的 `stty size`、软键盘避让、Ctrl+C、会话结束和重建。清屏不清理 Bash 的历史文件。
- USB 存储由 `90-tspi-usb.rules` 触发 `tspi-usb@.service`，绑定对应的 systemd 设备单元。`linux/usbdrive.py` 核对 USB 总线、设备号和内核磁盘序列号，跳过已有挂载和堆叠设备。挂载点为 `/run/tspi-usb/<设备名>-<DISKSEQ>`。卷标只用于显示。浏览时核对挂载 ID，重新插入后旧句柄自动失效。
- 排查时先执行 `lsblk -o NAME,TRAN,SIZE,FSTYPE,MOUNTPOINTS`，再按实际分区查看 `journalctl -b -u tspi-usb@sda1.service`。更新规则和单元后执行 `sudo systemctl daemon-reload` 与 `sudo udevadm control --reload-rules`。新规则在下次插入时生效。手动卸载使用正常 `umount`，设备忙时不强制卸载。
- `linux/workfiles.py` 按目录句柄浏览，复制和删除依赖已列出的条目标识。拒绝符号链接跳转、同名覆盖与跨挂载点递归。目录确认时计算内容元数据摘要，执行前再核对。大目录删除并非原子操作，先备份重要文件，勿在共享端同时改写。
- `src/viewer.inc` 经 `workbench.py` 请求 `linux/viewer.py`。后端按文件标识复核，使用 `O_NOFOLLOW` 打开普通文件，将只读描述符传给受限解码子进程。文本和 Office 检查尺寸，压缩文档限制解压总量，视频禁用网络协议。排查时先用已知正常的小文件，再核对 Pillow、Poppler、catdoc、FFmpeg、中文字体和读取权限。退出查看器后检查子进程释放，再卸载移动存储。
- `linux/engine.py` 有两个调用入口。触屏由 `control.py` 校验容器 ID 和操作名。网页由 `web/engine.js` 通过 Cockpit 管理员会话直接向本机 Docker Engine API 发起请求。不可把套接字权限授给匿名用户。可用 `sudo docker info`、`systemctl status docker containerd` 排查。浏览器提示 Not permitted 时检查 Cockpit 是否已切到管理员权限。
- 系统包含 Ubuntu 的 docker.io、containerd、runc、python3-pyte。当前内核未启用 NF_TABLES，构建和这次实板部署均使用 legacy 版 iptables 及 ip6tables。升级内核后应重新核验容器网络、转发和服务绑定。
- 固件默认系统账号信息按项目要求集中在 [README](../README.md#固件账号与密码)。用户按实际情况改密。不要把设备改密后的值、网络口令或独立共享口令复制到维护记录。

## 中英文及网页屏幕

面板和网页共用 `web/en.json`。新增文字同步维护中文原文、英文译文和字库，修改词表后重新编译触屏。普通文字走 `text()`，同一行有多个元素时用 `span()` 指定左右边界。滚动按像素宽度决定，首尾各停留约 0.9 秒。切换语言时无需重启服务。

`tspi-panel.service` 在 `/run/tspi-panel` 创建权限为 0750 的运行目录。语言文件仅在本次开机有效，服务重启时保留。屏幕画面在物理旋转前从 LVGL 逻辑画面获取，遮挡共享密码区域后，经本地 `screen.sock` 交给 `tspi-ctl screen`。浏览器用已登录的 Cockpit 会话按需取帧，点击事件携带画面对应的布局编号。页面、触摸目标或角度发生变化时拒绝旧点击。没有增加网络监听端口。

### 当前网络与显示组件

| 组件 | 核对位置 |
| --- | --- |
| UI 主程序与 CLI | `/usr/local/bin/tspi-ui` 和 `/usr/local/bin/tspi-ctl`。面板读取 76 个字段，新增字段需与 `linux/hub.py` 同步。 |
| 网络后台 | `/usr/local/libexec/tspi/` 下的 `wireless.py`、`tailnet.py` 和 `netcheck.py`。面板通过 `/run/tspi-network.sock` 操作。仅设备面板及受限的管理员指令能调用。 |
| 服务 | `tspi-network.socket` 按需拉起服务，NetworkManager 管理无线。热点密码只走本机套接字和 D-Bus。连接成功后由 NetworkManager 保存配置。 |
| Web | `/usr/share/cockpit/tspi/`，更新脚本、页面、样式、词表及 manifest。检查普通用户和管理员权限差异。 |
| 配色 | `/var/lib/tspi-panel/theme` 原子写入 `dark`、`ivory` 或 `pink`。缺失或内容无效回到深色。米白和粉色所有文字用黑色。 |

**Tailscale 关闭检查**　在 OTG 或本地终端执行以下命令。关闭应看到服务 inactive、开机 disabled、`tailscale0` 消失，`/dev/net/tun` 仍存在。单独执行 `tailscale down` 可以保留接口和策略规则。界面会进一步停止服务并取消自启。不要手动删除登录文件。

```bash
zgrep '^CONFIG_TUN=' /proc/config.gz
test -c /dev/net/tun && echo TUN
systemctl is-active tailscaled
systemctl is-enabled tailscaled
ip -brief link
ip -4 rule
ip -4 route show table 52
```

OTG 的 `otg0` 和 Tailscale 的 `tailscale0` 独立。排查断连先检查目标网络是否与 OTG 点对点网段重叠、默认路由是否变化，再查 Docker 转发规则和入站策略。当前版本没有为笔记本打开 NAT 共享。请勿公开节点状态文件、授权链接或 Wi-Fi 凭据。

遇到无法连接时检查面板是否运行、当前登录账号是否属于 `tspi` 组，以及 `/run/tspi-panel/screen.sock` 的属主和权限。不要给网页进程直接访问帧缓冲、输入设备或共享密码文件的权限。

## 板载网口与 EC20

- 查看 `systemctl status tspi-ethernet.service` 和 `ethtool eth0`。脚本按设备路径匹配板载接口，使用 `autoneg on advertise 0x200f` 限制到 10/100 Mbps，保留双方协商。不要把该限制应用到 OTG、蜂窝或 USB 网卡。网线直连后分别确认载波、地址、双向 Ping，再运行上行和下行 iperf3。
- 负载前后比较 `ip -s link show eth0`、`ethtool -S eth0` 和 `/sys/class/net/eth0/statistics/rx_crc_errors`。如果接收 CRC 增长，先换已知正常的网线和对端，复测供电、PHY 和时序。保留原厂延时，未定位前不要写入永久校准值。
- EC20 先查 `mmcli -L`、模块注册、SIM 和 QMI 接口。若自动 APN 选择失败，核实 `mobile-broadband-provider-info` 已安装且 `serviceproviders.xml` 可读。核对 `ip route`，将探测绑定到实际蜂窝接口，限定传输大小、超时和总流量。结束后断开拨号，检查是否自动重连。
- `linux/hub.py` 从接口统计读取 RX/TX 字节，相邻采样计算速率。比较触屏与 Web「网络」数值时以相同接口和采样时刻为准。接口重建或计数回退时重新取基线。

## 上网共享与异地访问的边界

- 直连笔记本需要板端提供局域网网关。建议将「上网共享」作为网络页独立选项，默认关闭。开启时把已确认的有线接口切为私有地址和 DHCP 服务端，下发网关与 DNS。上行默认选 Wi-Fi，EC20 需用户明确选择。只转发选定的上下行接口并做 IPv4 源地址转换。关闭时恢复有线 DHCP 客户端配置和原路由。不要修改 OTG 的 DHCP、SSH 或默认网关行为。
- 实板启用 Docker 后 IPv4 转发已打开，但 FORWARD 默认策略为 DROP。若以后实现共享，应在 [Docker 转发规则](https://docs.docker.com/engine/network/firewall-iptables/) 中为受控接口单独配置转发及回包规则，避免清空现有链。先解决板载以太网初始化超时，再验证上下行、断线与重启恢复。
- 当前 Tailscale 只管理本机加入与退出。`CONFIG_TUN=y` 满足 [Linux 安装条件](https://tailscale.com/docs/install/linux)。未来如需从异地访问板后设备可单独评估[子网路由](https://tailscale.com/docs/features/subnet-routers)，全流量经远端设备出网另见[出口节点](https://tailscale.com/docs/features/exit-nodes)。这些功能当前均未自动启用。

## 虚拟键鼠

`tspi-otg` 先配置 RNDIS 或 NCM，再加入键盘和相对鼠标。用 `modprobe usb_f_hid` 加载配套模块。只管理名为 `tspi` 的 gadget。HID 初始化失败会重试仅网卡配置，网卡可用时仍应单独检查键鼠。

```bash
uname -r
modinfo -F vermagic usb_f_hid
systemctl is-active tspi-otg tspi-panel
journalctl -b -u tspi-otg --no-pager
sudo ls -l /run/tspi-hid
sudo cat /run/tspi-hid/state
```

- 数据线连到已开机电脑后应看到 `configured`。脚本核对各 HID 功能的主次设备号后，建立 `keyboard`、`mouse` 和 `state` 链接。设备节点仅允许 root 和 `tspi-display` 组写入。不能按固定编号推断键盘与鼠标。
- Windows 设备管理器应同时出现 HID 键盘、鼠标和 USB 网卡。Ubuntu 用 `lsusb -t` 查看接口绑定。在专用测试窗口手动验证撤销拖动、组合键松开和滚轮，确认网页点击不产生输入。面板退出时 `ExecStopPost` 发送全释放报告。
- 排查兼容性时，先改用本机终端或 Wi-Fi 管理，重启 OTG 会中断 USB 上的 SSH、文件传输和键鼠。执行 `sudo touch /var/lib/tspi-otg/network-only` 后执行 `sudo systemctl restart tspi-otg`，即可只保留网卡。恢复时执行 `sudo rm -f /var/lib/tspi-otg/network-only`，再重启该服务。
- 从旧系统增量部署时，先核对运行内核和模块版本，备份面板、OTG 脚本、服务文件与 Web 资源。同步安装模块并运行 `sudo depmod -a`，更新匹配的 `otg.py`、面板和词表，重新加载 systemd 单元。重启 OTG 前保留独立恢复通道。

本机键盘预览只回显成功发送的字符，保留最近 128 个字符。验证各键盘层顶部的 BS（竖屏 96 × 66，横屏 144 × 44）、清空、切页和 60 秒超时，确认网页镜像不泄漏预览。测试锁定组合键时检查后续每次按键都有释放报告。

## 触屏单独更新与恢复

仅当已部署的后台、网络单元、内核和面板协议匹配时，才可单独更新面板。将 ARM64 构建得到的 `tspi_ui` 和同一版本的 `units/tspi-panel.service` 放到板端同一临时目录。先核对目标机、程序架构和摘要，在该目录执行以下命令。更新只短暂重启触屏，保留原有 SSH 和设备后台。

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

资源页使用 `/proc/stat`、`/proc/meminfo`、`/proc/net/dev`、根文件系统统计和后台的 TF 挂载信息。GPU 优先读取 `/sys/class/devfreq/fde60000.gpu/load`，失败后读设备的 `utilisation`。温度在 `/sys/class/thermal/thermal_zone*/type` 中识别 `soc-thermal`、`gpu-thermal`，从各自的 `temp` 读取毫摄氏度并显示一位小数。按传感器名称核对，不依赖编号。更换内核或板型后要核对这些路径和接口名。新出现的网卡和计数回绕期间跳过该接口的一次差值。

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
- Samba 启动前通过 `share.py init` 生成 8 位随机数字密码。旧设备缺少 `/var/lib/tspi-smb/pin8-v1` 时会覆盖旧共享密码一次，成功后才写标记。重启后密码保持不变，Linux 账号密码独立。首次部署前结束共享传输，更新代码后运行 `sudo systemctl restart smbd`，在「文件管理 → 网络共享文件夹」查看新密码。不要把标记和口令打入出厂镜像。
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

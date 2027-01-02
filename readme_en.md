# TaiShan Pi RK3566 multifunction debug tool

Used tspi RK3566, paired with the Lc 3.1-inch MIPI screen and the Lc 4G-HUB expansion board, can handle network debugging, USB debugging, terminal debugging,docker, file management, and more.

[简体中文](README.md) · English

> [!WARNING]
> **All versions are UI test builds with incomplete functionality.** This includes R1.1, R1.2 and the main branch. Keep independent backups. Some workflows have only been exercised in simulation.

GPT models handle all project maintenance. [agent.md](agent.md) is the single maintenance guide for the code, documentation and verification workflow. The original project material uses [MITNC-1.0](LICENSE).

The touchscreen supports serial debugging and flashing. It can also serve as a USB keyboard and mouse for a PC. Use USB OTG or a LAN connection to operate the same display from a browser.

**R1.2 test platform** · RK3566 · 2 GB RAM · 16 GB eMMC · 256 GB exFAT TF card · 480 × 800 LCD · Ubuntu Server 22.04.5 ARM64 · Linux 6.1.141 · LVGL 9.0.0

## Features

Browse by [touchscreen menu](#touchscreen-menu) or [Web tab](#web-features).

### Touchscreen menu

| Menu | Controls and behavior | Verification |
| --- | --- | --- |
| 1 · Serial | Select a port by USB index and chip, such as `usb0 CH343`. Choose baud rate, receive data, save logs to TF and send hexadecimal bytes with 0–9 and A–F. | Virtual serial and keypad tests passed. Physical adapters still need testing. |
| 2 · Networks | 10/100 Ethernet, Wi-Fi, OTG, EC20 dialing and traffic counters, Shared folder (Samba), Tailscale, ping, latency and speed tests. | Wired, EC20, Wi-Fi, Windows OTG and all four public speed targets tested. Sustained wired transfers showed CRC errors. Remote access still needs verification. |
| 3 · UART flash | Read an image from TF, confirm the chip and port, then flash an ESP32-S3, CH584M or CH585. The two WCH devices share a protocol and have separate selections. | Protocol simulation only. |
| 4 · Terminal | Local Bash with USB and on-screen keyboards. Choose 14, 17, 20 or 24 px. Ending a session clears its output. The LAN button shows SSH and browser access details. | Soft keyboard, resizing and exit tested. A physical keyboard is pending. |
| 5 · Docker | Inspect containers, read logs, start, stop or restart them. The Web console gives administrators access to the local Engine API. | Verified on the board and in Edge. |
| 6 · IoT | Modbus RTU master, frame decoder and simulated slave. Functions 03, 04, 06 and 10 with seven data types and selectable byte order. | Frame decoding on the board and virtual serial loopback passed. A physical meter and RS-485 bus are pending. |
| 7 · Files | USB flash drives and external disks mount automatically when supported. Select eMMC, TF, a USB partition or Shared folder in the same strip. Each USB button shows a scrolling name and fixed capacity. Preview text, PDFs, Office text, images and silent video. Copy, paste, confirm deletion and eject partitions. | FAT32 flash drive tested on hardware. External hard disk testing is pending. |
| 8 · Browser | Open [zcj.world](https://zcj.world/) by default, enter a URL, fill in a field, download files and revisit up to 100 recent sites. | Home page, history and downloads tested on hardware. Files go to `/home/nas/Downloads/Browser`. |
| 9 · USB input | Touchpad with three buttons, drag and scroll. On-screen keyboard with local preview, shortcuts, modifier lock and F1–F12. USB networking remains available. | Windows recognized all three interfaces on hardware. Isolated Ubuntu input tests passed. A physical Ubuntu connection is pending. |
| 10 · AI | View 30 recent sessions per tool with status and input, output, reasoning and cached tokens. Start or resume a chat, switch models, type, dictate mixed Mandarin and English or English alone, and check balances. | With a configured service, speech defaults to cloud processing with local fallback. Local-only mode is available. Tested on the board with offline recordings. Live microphone and paid cloud requests remain unverified. |
| 11 · Settings | Local time with seconds, automatic and manual time sync, three themes, four orientations, language, TF mounting and formatting, system logs, firmware updates, manual backups and restore. | Theme persistence, sync, an earlier R1.2 TF installation and a system backup were tested. A full restore is pending. |
| 12 · Resources | CPU and GPU utilization, SoC and GPU temperatures refreshed every second to one decimal place, GPU frequency, memory, eMMC, TF, live network rates and uptime. Opens after 60 idle seconds on Home. Touch anywhere to return. | Idle entry tested on hardware. Return gesture tested in simulation. |

Choose English within ten seconds at boot or use Settings → Language. The default is Chinese. Long labels scroll automatically. Portrait mode uses three equal cards per row. Menu cards keep their size and scroll vertically when needed. The Home OTG and TF cards open adapter details and the card directory.

**Using the board as a keyboard and mouse.** Connect the OTG port to a Windows or Ubuntu PC with a data cable. Open USB input on Home. Once connected, slide to move the pointer, tap to click and use the right strip to scroll. Tap Drag to hold the left button, then Release or tap the pad. After 15 seconds without movement the board releases the button. Tap Keyboard for US key positions. Select Ctl, Alt, Shift or Win before the next key. Tap Win twice to send it alone. Fn and #+ switch layers. The host layout and input method determine the resulting text. The preview shows the last 128 characters sent on the current line. The larger BS key sits beside the preview in every layer. It sends Backspace to the host. Clear only erases the local preview. Enter, leaving the keyboard or 60 seconds of inactivity clear the line. The Web mirror hides this field. Shortcuts sends common combinations. Lock mods reuses selected modifiers for subsequent keys. Reset cancels the selection. Only local touches send input. Disabling OTG disconnects both input and networking. Swipe up on Home for Settings.

**Modbus RTU.** Open IoT on the display or in the Web dashboard. Select a serial port, baud rate, framing, unit ID, function, zero-based start address and register count. Count 16-bit registers. Use one register for `int16` or `uint16`, two for `int32`, `uint32` or `float`, and four for signed `long` or `double`. Set the byte order for each value. Confirm writes after reviewing the destination. The slave keeps separate volatile holding and input registers. Stop it before using the port elsewhere.

**Browser.** Tap the address bar to enter a website. Use Download for a direct HTTP or HTTPS file URL. Open Files → eMMC → Downloads → Browser to find the file. History stores the latest 100 distinct URLs on the board. Clear it before sharing the device.

**Ethernet and LTE.** The onboard port advertises 10/100 Mbps at startup. A direct Ethernet cable can use link-local addresses. Open Networks → EC20 to connect manually. The panel and Web console read the modem interface counters. Rebooting or recreating the interface can reset them. Check the carrier bill for chargeable usage.

**USB storage.** Plug the drive into a USB host port. In Files, swipe the top strip horizontally in portrait or the left column vertically in landscape. Tap a volume to browse it. At its root, tap Eject and confirm. Unmount each partition before unplugging the drive. FAT, exFAT and ext4 use available write permissions. NTFS is read-only. The Windows share and system updates still use the TF card.

### Web features

After [signing in](#web-management-and-first-use), check available memory, eMMC space and TF storage at the top of the dashboard. You can refresh the status or open the Web shell from any tab.

| Web tab | Features | Access and limits |
| --- | --- | --- |
| Devices | Check host, kernel, load, uptime and display status. Sync the clock, adopt the browser time zone or open services and logs. | Starting or stopping the display and changing autostart require administrative access. Web and SSH remain available when the display stops. |
| Networks | Inspect interfaces, gateway and traffic. Run ping, latency, public and LAN speed tests. Manage OTG modes and EC20 dialing. View the cellular interface, received and sent data, total usage and live rates. | Open the screen mirror to scan and join Wi-Fi. Turning OTG off disconnects USB input and networking. |
| Tailscale | Authorize via the official sign-in page. Check version, virtual IP, device name and online peer count. Control inbound access, stop the service or sign out. | Requires administrative access. Stopping preserves the login. Signing out requires new authorization. |
| Screen | Mirror the device, click, scroll, pause, resume and wake the screensaver. Clicks follow display rotation. | Requires the display service. Actions affect the board. The Samba password and login QR code are masked. Mirrored taps cannot send USB keystrokes or mouse input. |
| Serial | Choose a USB port by chip and baud rate, open or close it, send text or HEX, monitor incoming data and byte counts, and toggle logging. | The display and browser share a port. Logging requires a writable TF card. |
| IoT | Run a Modbus RTU master, decode a HEX frame or simulate a slave. Read and write using 03, 04, 06 or 10. Set and monitor registers, select a type and change byte order. | Uses the same device and register banks as the panel. Confirm writes. Frame parsing works offline. |
| AI | Separate OpenCode and Codex status and usage. Save multiple OpenCode profiles with endpoints, keys, model limits, modalities and reasoning effort. Select a profile or restore an official login. Configure speech recognition and check APIKEY.FAN, MiMo, official DeepSeek or custom balances. | Sign in as `nas`. The task form runs read-only OpenCode jobs. Both TUIs work in Web shell. Model, speech and balance keys appear in plain text. Select an official account to see its access token. |
| Data files | Inspect TF partitions, card identity, mount status and share paths. Mount, format as exFAT, preview folders and verify firmware. | Formatting requires the final four card ID digits and erases the partition. The preview is read-only. Use Screen → Files to copy or delete, and Settings → Firmware for installation, backup or restore. |
| Docker | Inspect containers, images, networks, volumes and logs. Start, stop, restart and delete resources. Use templates or send requests to the Engine API. | Requires administrative access and gives control of the host. See [Web management](#web-management-and-first-use). |

## English UI renders

These Home screens were rendered by the ARM64 LVGL application with no peripherals connected. Ivory and pink both use black text.

<table>
<tr><th>Portrait · Dark</th><th>Portrait · Ivory</th><th>Portrait · Pink</th></tr>
<tr><td><img src="docs/images/home-en.png" width="245" alt="Portrait · Dark"></td><td><img src="docs/images/home-ivory-en.png" width="245" alt="Portrait · Ivory"></td><td><img src="docs/images/home-pink-en.png" width="245" alt="Portrait · Pink"></td></tr>
</table>

<table>
<tr><th>Landscape · Dark</th><th>Landscape · Ivory</th><th>Landscape · Pink</th></tr>
<tr><td><img src="docs/images/home-landscape-en.png" width="312" alt="Landscape · Dark"></td><td><img src="docs/images/home-landscape-ivory-en.png" width="312" alt="Landscape · Ivory"></td><td><img src="docs/images/home-landscape-pink-en.png" width="312" alt="Landscape · Pink"></td></tr>
</table>

## UI navigation

The panel has 46 pages including dialogs and editors. The tree groups shared pages by entry point.

```text
Boot language selection → Workbench
├── Serial → HEX keypad / live logs
├── Networks
│   ├── Ethernet / selected interface / gateway
│   ├── Wi-Fi settings → scan → select → password keypad
│   ├── Tailscale → sign in / remote access / off / sign out
│   ├── Ping / latency → preset or custom IP / hostname
│   ├── Speed test → public node or local iperf3 host
│   ├── Shared folder → local Samba credentials
│   ├── EC20 → usage / confirm connection / disconnect
│   └── OTG → RNDIS / NCM / off confirmation
├── UART flash → chip / port / firmware → confirm
├── Terminal → keyboard / font / LAN / end session
├── Docker → containers / logs / actions
├── IoT → Modbus RTU
│   ├── Master → configure / read / confirm write / TX and RX
│   ├── Parse frame → HEX with CRC / decoded values
│   └── Slave → seed / start / stop / monitor registers
├── Files
│   ├── eMMC / TF card / USB volume → browse / open / copy / paste / delete
│   ├── USB volume root → Eject → confirm
│   └── Shared folder → view credentials and return to the same directory
├── Browser → address / navigation / input / downloads / history / clear
├── USB input
│   ├── Touchpad → pointer / left, middle and right buttons / drag / scroll
│   └── Keyboard → preview / large BS / Clear / characters / symbols / arrows / modifier lock / shortcuts / function keys
├── AI
│   ├── OpenCode / Codex → recent sessions / status / token usage
│   ├── New session / Resume chat → Cloud first or Local only → Mandarin + EN / English / keyboard → review and send
│   ├── Switch model → Refresh / Enter ID (Filter or Use) / Reset
│   ├── Funds → APIKEY.FAN / MiMo / DeepSeek / Custom
│   └── Terminal
├── Settings
│   ├── Time sync / theme / rotation / language
│   ├── TF card → mount / format / Shared folder
│   ├── System logs → kernel or DEBUG serial
│   └── Firmware → verify / apply / manual backup / restore
└── Resources → tap to return
```

## System software

```mermaid
flowchart TB
    panel["3.1-inch display and USB keyboard"] --> ui["LVGL · tspi-panel"]
    pc["Windows / LAN"] -->|HTTPS 9090| web["Cockpit"]
    web -->|screen and input| ui
    web --> cli["tspi-ctl"]
    cli --> hub["tspi-core · hub.py"]
    ui -->|local touch only| hid["USB HID keyboard and relative mouse"]
    ui --> rtu["tspi-modbus · serial master, slave and decoder"]
    cli -->|modbus| rtu
    ui --> browser["tspi-browser · WebKitGTK + Xvfb"]
    browser --> downloads["eMMC · Downloads/Browser"]
    ui --> hub
    hub --> ports["Serial / ISP / logs / EC20 / networking tests"]
    ui --> work["tspi-work · nas"]
    work --> console["Bash / PTY / pyte"]
    work --> files["eMMC, TF and USB storage"]
    files --> viewer["Read-only viewer · Pillow / Poppler / FFmpeg"]
    work --> agent["tspi-agent · sessions, model selection and settings"]
    web --> agent --> oc["OpenCode CLI / SQLite"]
    console --> oc
    web --> shellai["Cockpit Web shell"]
    shellai --> oc
    shellai --> codex["Codex CLI / SQLite / JSONL"]
    agent --> codex
    ui -->|Physical touch only| voice["tspi-voice · ALSA / FFmpeg / local SenseVoiceSmall"]
    voice -->|Cloud first| asr["tspi-asr · optional HTTPS speech service"]
    agent --> billing["Balance checks on request"]
    voice -->|Draft transcript| ui
    udev["USB hotplug"] --> usb["tspi-usb@ per volume"]
    usb --> files
    ui --> network["tspi-network.socket"]
    web -->|administrator| network
    network --> wifi["NetworkManager"]
    network --> mesh["tailscaled / built-in TUN"]
    hub --> control["tspi-control"]
    work --> control
    control --> docker["Docker Engine / containerd / runc"]
    web -->|administrator| api["engine.py"] --> docker
    control --> service["OTG / TF / time / backup / updates"]
    service --> recovery["Recovery writes boot and rootfs"]
    browser -->|SMB| samba["Samba /data"]
```

`linux/otg.py` combines RNDIS or NCM networking with two USB HID interfaces. `hid-module.sh` builds the USB function from the matching kernel. `src/hid.inc` handles local touch input. NetworkManager manages Wi-Fi. systemd-networkd manages wired and OTG interfaces. ModemManager handles the modem. OpenSSH, Samba and systemd-timesyncd provide shell access, file sharing and time sync.

## Factory accounts

**These public defaults may still work on a board. Change them for your deployment before granting network access.** The Web console accepts the local `nas` account. SSH permits `root` on this test image.

| Service | Username | Factory password | Notes |
| --- | --- | --- | --- |
| Web, SSH, local terminal | `nas` | `123123` | Use Cockpit administrative access for privileged tasks. |
| SSH and system administration | `root` | `123123` | Use `nas` for the Web console. |
| Windows TF share | `nas` | 8 random digits per board | On the touchscreen, open Files → Shared folder. The mirror masks it. |

**Upgrading from an older build** replaces the previous Samba password once. Subsequent restarts keep the new password. Enter all eight digits, including leading zeros. If Windows uses the old password, disconnect the share and remove the saved credentials for this board before reconnecting.

Use `passwd` and `sudo passwd root` to change the Linux passwords. Run `sudo /usr/local/libexec/tspi/share.py reset` to generate a new, independent Samba password and update the touchscreen.

<details>
<summary>31 locked Linux accounts</summary>

These accounts have no usable factory password. They support the base OS and background services.

- `daemon`, `bin`, `sys`, `sync`, `games`, `man`, `lp`, `mail`, `news`, `uucp`, `proxy`, `www-data`, `backup`, `list`, `irc`, `gnats`, `nobody`
- `systemd-network`, `systemd-resolve`, `messagebus`, `systemd-timesync`, `_apt`, `sshd`, `_rpc`, `uuidd`, `statd`, `avahi`
- `cockpit-ws`, `cockpit-wsinstance`, `tspi`, `tspi-browser`

Additional users, containers and registry credentials are managed separately.
</details>

## Web management and first use

![Web dashboard in English](docs/images/web-home-en.png)

The dashboard shows live board data with English selected for this browser preview.

1. **Connect over USB.** Attach a data cable to OTG. Leave Windows IPv4 on DHCP. The default board address is `192.168.7.2` and the computer receives `192.168.7.1`. Check the host key and certificate before using `ssh nas@192.168.7.2` or [Cockpit](https://192.168.7.2:9090/tspi). On a LAN, use the board address shown under Terminal → LAN.
2. **Choose an interface.** Open Networks → Wi-Fi settings. Scan, select the access point, enter the password and connect. A blank field can reuse a saved profile. Tests prefer wired Ethernet and use connected Wi-Fi when the cable is unplugged. Cellular and OTG are excluded.
3. **Test a connection.** Choose the gateway, Google, Baidu, Alibaba Cloud or GitHub, or tap IP / host to type a custom address. Five probes report replies, loss, minimum, average, maximum and deviation. Tap Test server to cycle through Cloudflare, Shanghai China Telecom, Duke Kunshan University and Nanjing University of Aeronautics and Astronautics. The Nanjing endpoint uses HTTP and receives only test data. Public tests use up to 12 MiB of payload. LAN mode uses iperf3 on TCP 5201 in the same subnet.
4. **Join a tailnet.** Scan the panel QR code or open the official login link on the Tailscale tab with Cockpit administrative access. First login blocks inbound connections. Change passwords and review access policies before allowing remote access. Turning Tailscale off stops the service, disables autostart and retains the login. The built-in TUN driver stays available. Signing out requires a new login. No subnet or exit routes are advertised by the UI.
5. **Manage storage.** Use Settings → TF card to mount or format a card. Formatting erases it. Open `\\192.168.7.2\TF` in Windows Explorer as `nas` using the password shown under Files → Shared folder. Save a backup before installing anything.

See [Web features](#web-features) for the nine tabs and their permissions.

**Using AI** Configure the tool as `nas`. Choose **AI → OpenCode or Codex → New session**. Check **Cloud first** or **Local only**, then tap **Mandarin + EN** or **English**. Each recording lasts up to 20 seconds. Cloud mode uploads audio when recording stops and falls back to on-device recognition on failure. Only **Send** submits reviewed text to the chat model. Fresh images have no user credentials and use local recognition until a speech service is configured.

**Switching models** Tap **Switch model** at the top of **New session** or **Resume chat**. Choose a model or tap **Enter ID**. Use **Filter** to narrow the list or **Use** to apply a full ID. The draft and session stay intact. A reply in progress finishes on the original model. Your next message uses the new one. OpenCode and Codex keep separate selections. **Reset** restores the active tool’s default without changing Web or CLI settings.

**Multiple endpoints** Sign in as `nas` and open **AI → Add endpoint**. Enter a label, URL, API key and model. Save and activate the profile. Keep up to 100 profiles and select **Use now** to change the OpenCode default. Codex uses its own configuration.

**Opening the Web AI tab reveals chat, speech and balance keys in plain text.** Select an account under **Official sign-ins** to reveal its access token. Change the public factory passwords first. Restrict access to trusted users and avoid screen sharing or recording while viewing this tab.

**Balances** Set up each account in **AI → Balances** on the Web, then tap **AI → Funds** on the panel. Select the provider that bills you. Running a DeepSeek model through a relay does not imply an official DeepSeek account. APIKEY.FAN requires a separate Usage API Key with balance permission. For MiMo, you can enter the same account’s standard speech API key in the balance settings.

**Characters** The AI chat and terminal render UTF-8. All 7,445 GB2312 characters passed hardware rendering tests. Serial and text file readers try UTF-8 first, then legacy Chinese encodings. Some complex scripts and emoji sequences have limited support.

Sign in as `nas` and open **AI → Web shell**. Run `opencode` or `codex` for the full interactive terminal interface. On the panel terminal, `opencode` opens text chat by default. Use `/exit` to return to Bash. See the [configuration guide in Chinese](docs/USAGE.md#ai).

**Docker administrators can control the entire host.** Use Cockpit administrative access only on trusted networks. The workbench uses the local Unix socket. It does not expose a Docker TCP listener.

## Firmware, backup and recovery

Full PC installation overwrites eMMC. Keep another copy of valuable data. Use the matching signed `update.img` and `update.json` under `/data/img-update/` on TF. Verify them from Settings → Firmware before confirming. TF updates write boot and rootfs through recovery. Backups are manual and unencrypted. Choose system only or include user data. Insufficient space cancels the backup. Protect copies containing credentials.

For UART flashing, place `esp32s3.bin` or the ESP-IDF directory, `ch584m.bin` / `.hex`, or `ch585.bin` / `.hex` in the same folder. Select the matching chip and review the file before confirming. See the [usage guide](docs/USAGE.md) and [test record](docs/VALIDATION.md) for constraints.

## R7 enclosure and parts

**R7 is the current enclosure.** The cap has a sound opening near the antenna edge for MIC2 on the 3.1-inch display board. The bore widens from Ø2.20 mm outside to Ø4.20 mm inside. The dark gray MIC label and orange ring are UV printed directly on the cap.

<table>
<tr><th>R7 · Front and air intake</th><th>R7 · Microphone opening and direct UV print</th></tr>
<tr>
<td><img src="hardware/R7/r7-front.png" width="430" alt="R7 Front and air intake"></td>
<td><img src="hardware/R7/r7-mic.png" width="430" alt="R7 Microphone opening and direct UV print"></td>
</tr>
</table>

<details>
<summary>Ethernet side and exploded view</summary>

<img src="hardware/R7/r7-lan.png" width="430" alt="R7 Rear ports and Ethernet">
<img src="hardware/R7/r7-parts.png" width="430" alt="R7 Cap, frame and base">

</details>

| Use case | Files | What to print |
| --- | --- | --- |
| New R7 build | [Full print and UV package](hardware/R7/TSPI-31-R7-Print-UV.zip) | One cap, one base and one frame, with six UV faces |
| Upgrade an existing R6 | [R7 cap upgrade](hardware/R7/TSPI-31-R7-Upgrade.zip) | Replace only the cap. Use the R7 artwork for both cap faces. Reuse the frame, base, fan and fasteners. |
| R6 archive | [R6 files](hardware/R6/README.md) · [R6 print package](hardware/R6/TSPI-31-R6-Print-UV.zip) | Reprint or compare the original enclosure without the microphone opening. |

[Assembly guide](hardware/R7/TSPI_R7_Assembly_Manual.pdf) · [Shell STEP](hardware/R7/TSPI_R7_Shell.step) · [Part STEPs](hardware/R7/01_STEP) · [UV drawings](hardware/R7/03_UV) · [UV placement](hardware/R7/R7_UV_Position.pdf) · [Fabrication notes and checksums](hardware/R7/README.md)

The bare enclosure measures 96 × 67 × 44.664 mm. Insert the microSD card before closing the case. MIC2 faces the main board. Keep cables and tape clear of the sound path around the rear edge of the display board. The screen in the render is illustrative. Physical fit, microphone pickup and fan noise still need testing on an assembled unit.

The [16-item BOM](BOM.md) lists LCSC C22440611, C42388916 and C19273641. Mount the 30 × 30 × 7 mm fan with four M3 × 15 mm flat-head screws and four M3 hex nuts. Connect the fan to the header's 5V and GND pins.

## Repository layout

```text
README.md / readme_en.md     Chinese and English project guides
agent.md                     Code and documentation maintenance
BOM.md / LICENSE             Parts and MITNC-1.0 terms
docs/                        FEATURES, USAGE, BUILD, MAINTENANCE, VALIDATION
  images/                    12 bilingual menu renders and 2 Web dashboards
firmware/
  git-nas/                   Cockpit configuration
  phase2/                    Package list and peripheral configuration
  tspi-terminal/
    src/                     LVGL pages, themes, fonts, rotation and mirroring
    linux/                   Modbus RTU, browser, AI, viewer, HID, network, storage and recovery
    units/                   systemd units
    web/                     Cockpit console and translation dictionary
    tests/ tools/ licenses/  Tests, asset generation and third-party notices
    agent-deps.sh            Install and verify OpenCode 2.7.0 and Codex CLI 0.180.0 for ARM64
    voice-deps.sh            Install mixed-language recognition, runtime libraries and Unicode fonts
    *.sh terminal.config     Build scripts and kernel options
hardware/R7/                 Current enclosure with microphone opening, STEP, UV and cap upgrade
hardware/R6/                 Archived enclosure without the microphone opening
tools/                       Frame export, documentation checks and local recovery
```

The repository excludes official SDKs, private keys, device settings and firmware. Builds remain local. No GitHub Release is published. See [build instructions](docs/BUILD.md), [maintenance](docs/MAINTENANCE.md) and [feature details](docs/FEATURES.md).

## License

Original material is covered by [MIT + NO CLAUDE License, MITNC-1.0](LICENSE), identified as `LicenseRef-MITNC-1.0`. Section 2 excludes Anthropic, PBC and the related parties it defines. Retain the license and copyright notices when redistributing. [Third-party components](firmware/tspi-terminal/licenses) retain their respective terms.

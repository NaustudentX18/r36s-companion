# R36S Companion OS - Detailed Function & Service Guide

This document provides a line-by-line and architectural breakdown of every script, background daemon, and application module running in the R36S Companion OS ecosystem.

---

## 1. System Services & Scripts (`scripts/` & `systemd/`)

### 1.1 USB Multi-Gadget Manager: `r36s-usb-gadget.sh`
- **Systemd Unit**: `systemd/r36s-usb-gadget.service`
- **Target**: Executed during early boot (`sysinit.target`) before general networking starts.
- **Location**: `/usr/local/bin/r36s-usb-gadget.sh`

#### Technical Mechanism:
The script leverages the Linux Kernel **ConfigFS** framework (`/sys/kernel/config/usb_gadget/`) to construct a multi-configuration composite USB device over the Raspberry Pi Zero 2 W OTG port:
1. **Module Initialization**: Loads `libcomposite.ko` into kernel space.
2. **Device Descriptor Construction**:
   - `idVendor`: `0x1d6b` (Linux Foundation)
   - `idProduct`: `0x0104` (Multifunction Composite Gadget)
   - `bcdDevice`: `0x0100` (Release 1.0)
   - `bMaxPower`: `250` (Declares maximum 500mA consumption to stay well within the R36S OTG 5V bus limit).
3. **Function 1: Ethernet Adapter (`ecm.usb0`)**:
   - Implements CDC-ECM (Communications Device Class - Ethernet Control Model).
   - Generates deterministic hardware MAC addresses:
     - Host (R36S) MAC: `48:6f:73:74:36:01`
     - Device (Pi) MAC: `42:61:64:67:65:01`
   - RK3326 Linux kernels (ArkOS, dArkOSRE, AmberELEC) contain native in-tree `cdc_ether.ko` support, causing the R36S to immediately recognize a wired Ethernet adapter upon physical connection.
4. **Function 2: Serial ACM Console (`acm.usb0`)**:
   - Creates `/dev/ttyGS0` as a high-speed serial debug bridge between the R36S and the Pi Zero 2 W without requiring network availability.
5. **UDC Binding**:
   - Links the composite structure to the primary USB Device Controller (`20980000.usb`).
   - Assigns static gateway address `192.168.7.1/24` to interface `usb0` and brings the link up.

---

### 1.2 Automated NAT & Packet Router: `r36s-nat.sh`
- **Systemd Unit**: `systemd/r36s-nat.service`
- **Location**: `/usr/local/bin/r36s-nat.sh`

#### Technical Mechanism:
Translates the R36S handheld's local link into an Internet-routable and remote-accessible connection:
1. **Sysctl IP Forwarding**: Enables `net.ipv4.ip_forward=1` to allow kernel packet transit between `usb0` (handheld), `wlan0` (local Wi-Fi), and `tailscale0` (encrypted WireGuard mesh).
2. **Firewall Rule Management**:
   - Outbound masquerade to local Wi-Fi:
     ```bash
     iptables -t nat -A POSTROUTING -o wlan0 -j MASQUERADE
     ```
   - Outbound masquerade to Tailscale mesh:
     ```bash
     iptables -t nat -A POSTROUTING -o tailscale0 -j MASQUERADE
     ```
   - Allows bidirectional stateful forwarding across both paths.
3. **Tailscale Remote Gateway**:
   When traveling, the R36S routes traffic bound for private home subnets (`192.168.4.x`) or Tailscale 100.x.y.z IPs directly through the encrypted `tailscale0` interface, reaching your home RomM server (`192.168.4.219:3690`) without opening ports on your home router.
4. **TCP Maximum Segment Size (MSS) Clamping**:
   ```bash
   iptables -t mangle -A POSTROUTING -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
   ```
   Prevents packet fragmentation issues when crossing the virtual USB CDC-ECM and WireGuard MTU thresholds, ensuring full-speed RetroAchievements, PortMaster, and game downloads.

---

### 1.3 Real-Time Clock Synchronizer: `r36s-time-watchdog.sh`
- **Systemd Unit**: `systemd/r36s-time-watchdog.service`
- **Location**: `/usr/local/bin/r36s-time-watchdog.sh`

#### The Problem Solved:
The R36S console hardware lacks an onboard battery-backed Real-Time Clock (RTC). Without network access, the system boots into epoch or the last recorded shutdown time, corrupting savegame timestamps and failing SSL handshakes.

#### Technical Mechanism:
- Runs in an infinite watchdog loop checking client presence (`ping -c 1 -W 1 192.168.7.2`).
- As soon as the R36S client connects to the USB network:
  1. Queries the Pi's validated NTP time (`date +"%Y-%m-%d %H:%M:%S"`).
  2. Injects the time into the R36S via SSH over the local USB bus:
     ```bash
     sshpass -p ark ssh -o StrictHostKeyChecking=no ark@192.168.7.2 "sudo date -s '${CURRENT_TIME}' && sudo hwclock -w 2>/dev/null || true"
     ```
  3. Enters an extended 60-second sleep interval to conserve battery power.

---

### 1.4 Wi-Fi Fallback Watchdog: `r36s-wifi-watchdog.sh`
- **Systemd Unit**: `systemd/r36s-wifi-watchdog.service`
- **Location**: `/usr/local/bin/r36s-wifi-watchdog.sh`

#### Technical Mechanism:
- Monitors `nmcli -t -f DEVICE,STATE dev` every 10 seconds.
- If `wlan0` remains disconnected for longer than 30 consecutive seconds (e.g., when travelling or out of home range):
  - Automatically switches the Wi-Fi chip into Access Point (AP) mode.
  - Broadcasts SSID `R36S-Companion` (WPA2-PSK: `r36scompanion`) on channel 6.
  - Enables users to connect their phone or laptop directly to the Pi Zero 2 W to configure a new hotspot or transfer game files without needing a keyboard or monitor.

---

## 2. Web Management Server (`src/app.py`)

The companion runs a lightweight, non-blocking Python HTTP server on port 80 designed to consume under 12 MB of RAM:

### API Endpoints:

| Endpoint | Method | Description | Parameters / Payload |
|---|---|---|---|
| `/` | `GET` | Serves the single-page responsive Cyberpunk dashboard | None |
| `/api/status` | `GET` | Returns live system telemetry | JSON: `{ "wifi_connected": bool, "ssid": str, "ip_wlan": str, "ip_r36s": str, "r36s_online": bool, "cpu_usage": float, "ram_usage": float, "temp_c": float, "disk_free": str, "uptime": str }` |
| `/api/wifi/scan` | `GET` | Triggers active Wi-Fi scan and returns available networks | JSON array of `{ "ssid": str, "signal": int, "security": str }` |
| `/api/wifi/connect` | `POST` | Connects the Pi to an external Wi-Fi access point | JSON: `{ "ssid": "NetworkName", "password": "SecretPassword" }` |
| `/api/wifi/hotspot` | `POST` | Toggles emergency fallback hotspot | JSON: `{ "enable": true/false }` |
| `/api/time/sync` | `POST` | Manually triggers clock injection to R36S | None |
| `/api/rom/upload` | `POST` | Streams multipart game files, extracts extension, and transfers to R36S | Multipart form data with file binary |
| `/api/romm/search` | `GET` | Proxies queries to user's remote RomM game library | Query param: `?q=query_string` |
| `/api/screen/page` | `POST` | Remotely switches the page shown on the 2.4" SPI TFT | JSON: `{ "page": 0..3 }` |
| `/api/screen/toggle`| `POST` | Toggles SPI TFT backlight on or off | None |

---

## 3. Hardware Display Engine (`src/hud.py`)

A high-speed, direct framebuffer rendering daemon targeting the secondary 2.4" SPI display (`/dev/fb1`):

### Framebuffer Optimization:
- Utilizes Python **NumPy** for zero-copy memory transformation:
  - Draws high-resolution vector and raster frames onto an off-screen `PIL.Image` canvas (320x240 RGB).
  - Converts RGB888 arrays to RGB565 (16-bit little-endian) format via vectorized bit shifts.
  - Directly writes raw byte arrays into `/dev/fb1` in a single continuous syscall (<2ms per frame render, <1% CPU overhead).

### Interactive Screen Modes:
1. **Page 0: Cyber-HUD Telemetry**
   - Live IP indicators for both R36S (`192.168.7.2`) and Home Wi-Fi (`192.168.4.x`).
   - Broadcom BCM2710A1 quad-core SoC temperature gauge with dynamic color alerts (>65°C turns amber, >75°C turns red).
   - CPU, RAM, and Storage capacity progress bars.
2. **Page 1: Quick-Connect Dynamic QR Code**
   - Automatically renders a high-contrast QR code pointing to the Companion web management portal URL (`http://<wlan0-ip>/` or `http://192.168.7.1`).
   - Allows users to simply point their smartphone camera at the 2.4" screen to open the web portal instantly.
3. **Page 2: Live Game Marquee**
   - Scans the active RetroArch or emulator process on the connected R36S over local SSH.
   - Displays the current game title and active playtime counter.
4. **Page 3: Touch Action Matrix**
   - 4 large touchable buttons via the onboard XPT2046 touch controller:
     - `[SYNC CLOCK]`: Instant NTP time push.
     - `[RESTART WIFI]`: Restarts networking service.
     - `[REBOOT PI]`: Gracefully cycles Pi Zero 2 W power.
     - `[SLEEP DISPLAY]`: Shuts down SPI backlight for power saving.

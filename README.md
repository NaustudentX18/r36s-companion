# R36S Companion OS

An open-source USB OTG smart gateway, auxiliary 2.4" SPI Cyber-HUD, and micro-server ecosystem for retro handheld consoles running Linux (ArkOS, dArkOSRE, AmberELEC).

![Banner](assets/logo.svg)

---

## Documentation Index

- **[Detailed Function & Service Guide](docs/FUNCTIONS_AND_SERVICES.md)**: In-depth technical breakdown of every script, background daemon, and application module.
- **[Comprehensive Project Roadmap](docs/ROADMAP.md)**: Phased development plan covering Bluetooth audio streaming, dual-screen emulators, RetroAchievements HUD, and cloud save sync.
- **[Hardware Wiring & Pinout Guide](docs/HARDWARE_PINOUT.md)**: 40-pin GPIO connection diagram, SPI overlays, and power consumption benchmarks.
- **[Web Portal REST API Reference](docs/API_REFERENCE.md)**: Full endpoint specification with JSON schemas and curl examples.

---

## Core Capabilities

1. **Zero-Config USB Ethernet (CDC-ECM)**: Emulates a native wired network card over USB OTG. The R36S detects it instantly upon plug-in.
2. **Dynamic DHCP & NAT Router**: Assigns a static lease (`192.168.7.2`) and routes all outbound handheld traffic through the Pi's Wi-Fi connection with automated MSS clamping.
3. **Tailscale Remote Mesh & Subnet Routing (Top Roadmap Priority)**: Access your home RomM server (`192.168.4.219:3690`), home NAS, and self-hosted apps securely from anywhere in the world over cellular hotspot or hotel Wi-Fi.
4. **Automated RTC Clock Synchronization**: Injects validated NTP network time into the R36S via SSH over USB to eliminate corrupted save timestamps.
5. **2.4" SPI TFT Cyber-HUD**: Direct framebuffer (`/dev/fb1`) telemetry display rendering system stats, temperature alerts, Tailscale status, and dynamic QR codes at 30 FPS with <1% CPU load.
6. **Cyberpunk Web Portal**: Responsive browser management console on port 80 for live status, Wi-Fi scanning, remote screen control, and RomM collection search.
7. **Wireless Game AirDrop**: Drag-and-drop game uploading via browser with automatic sorting into correct console directories on the R36S.
8. **Emergency Fallback Hotspot**: Automatically broadcasts `R36S-Companion` AP if the configured home network is unavailable.

---

## Function & Daemon Summary

| Component | Type | Primary Role |
|---|---|---|
| `scripts/r36s-usb-gadget.sh` | Shell / ConfigFS | Sets up dual-function USB gadget (CDC-ECM Ethernet + ACM Serial Console) with custom MAC addresses. |
| `scripts/r36s-nat.sh` | Shell / iptables | Handles IPv4 forwarding, NAT MASQUERADE across both `wlan0` and `tailscale0`, and TCP MSS clamping. |
| `scripts/r36s-time-watchdog.sh` | Daemon / SSH | Pings R36S on `192.168.7.2` and pushes exact NTP date/time into handheld system clock over SSH. |
| `scripts/r36s-wifi-watchdog.sh` | Daemon / NetworkManager | Monitors connection health; launches fallback AP if disconnected >30 seconds. |
| `src/hud.py` | Python / NumPy / Framebuffer | Renders 4 interactive pages (Telemetry, Portal/Tailscale QR, Game Marquee, Touch Controls) on `/dev/fb1`. |
| `src/app.py` | Python HTTP Server | Backend REST API server on port 80 powering the management portal and file uploader. |
| `src/index.html` | Frontend SPA | Cyberpunk dark-mode web console with real-time status and mobile touch navigation. |

---

## Project Roadmap Overview

- **🔥 TOP PRIORITY (v1.1.0 - Next Immediate Release)**: Tailscale Mesh & Subnet Routing for remote access to your home RomM server (`192.168.4.219:3690`), home NAS, and local self-hosted apps from anywhere in the world. Dynamic Tailscale Auth QR code on the 2.4" HUD.
- **Phase 1 (Current Core - v1.0.0)**: USB CDC-ECM gateway, 2.4" SPI telemetry HUD, web management portal, automated NTP clock injection, and fallback hotspot.
- **Phase 2 (Audio & Controller Proxy - v1.2.0)**: USB Audio Class 2.0 (`uac2`) Bluetooth audio relay (pair AirPods/wireless earbuds to R36S) and smartphone virtual gamepad input (`hid.usb0`).
- **Phase 3 (Dual-Screen Display - v1.3.0)**: 2.4" SPI screen used as secondary bottom touch screen for NDS/3DS emulators via lightweight GStreamer pipeline, plus real-time RetroAchievements badge notifications.
- **Phase 4 (Cloud Ecosystem - v1.4.0)**: Headless Syncthing cross-device save synchronization mesh, automated RomM scraper asset caching, and remote one-click firmware backup.

---

## Getting Started

### Method 1: Ready-to-Flash Image (Recommended)
1. Write the pre-built `r36s-pi-companion.img` directly to a micro-SD card (8GB+):
   ```bash
   sudo dd if=r36s-pi-companion.img of=/dev/sdX bs=4M oflag=direct status=progress conv=fsync
   ```
2. Insert card into Raspberry Pi Zero 2 W and power on.
3. Connect the Pi's USB OTG port to the R36S handheld OTG port.

### Method 2: Automated Installer
On any fresh Raspberry Pi OS (64-bit) installation:
```bash
git clone https://github.com/NaustudentX18/r36s-companion.git
cd r36s-companion
sudo ./scripts/install.sh
```

---

## License

MIT License. Copyright (c) 2026 NaustudentX18.

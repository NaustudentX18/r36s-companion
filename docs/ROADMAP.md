# R36S Companion OS - Comprehensive Project Roadmap

This roadmap outlines the phased development and feature expansion for the R36S Companion ecosystem.

---

## 🔥 TOP PRIORITY: Tailscale Remote Mesh & Home Server Access (v1.1.0 - Immediate Next Release)

> [!IMPORTANT]
> **Priority Status: HIGHEST ON ROADMAP**
> Allows the R36S handheld to securely access your home RomM server (`192.168.4.219:3690`), home NAS, personal file servers, and self-hosted apps from anywhere in the world (via phone mobile hotspot, hotel Wi-Fi, or guest networks) with zero open ports or firewall pinholes.

### Architecture & Capabilities:
1. **Zero-Configuration WireGuard Mesh**:
   - The Pi Zero 2 W runs the lightweight official Tailscale daemon (`tailscaled`).
   - Obtains a 100.x.y.z Tailscale IP and securely joins your private home tailnet.
2. **Subnet Routing & Exit Node Support**:
   - The Pi Zero 2 W acts as an autonomous Tailscale client or subnet router.
   - Any traffic initiated by the R36S (`192.168.7.2`) targeting home subnets (such as `192.168.4.0/24`) is automatically routed over `tailscale0` via iptables masquerading in `r36s-nat.sh`.
   - Your home RomM server, Syncthing storage pools, and desktop PCs appear to the R36S exactly as if you were sitting on your home couch.
3. **Seamless Dynamic QR Code Authentication**:
   - If unauthenticated, the 2.4" SPI TFT HUD automatically renders the Tailscale login QR code on Page 1.
   - Point your phone camera at the 2.4" screen to authenticate the dongle in 5 seconds.
4. **Web Portal Tailscale Hub**:
   - The companion dashboard (`app.py`) displays real-time Tailscale status, your private MagicDNS name, Tailnet connection state, and a one-click re-authenticate toggle.

---

## Phase 1: Core Connectivity & Telemetry (Completed - v1.0.0)

- [x] **Zero-Config USB CDC-ECM Tethering**: Automatic IP allocation (`192.168.7.2`) and outbound NAT routing over OTG.
- [x] **Automated Network Real-Time Clock Sync**: Background daemon injecting accurate NTP time to the R36S on link detection.
- [x] **2.4" SPI TFT Cyber-HUD**: 30 FPS double-buffered telemetry display (`/dev/fb1`) showing CPU, RAM, temperature, and IP addresses.
- [x] **Dynamic Web Management Portal**: Mobile-responsive dark cyberpunk interface for Wi-Fi management and status inspection.
- [x] **Emergency Fallback Hotspot**: Automatic creation of `R36S-Companion` AP when primary network is out of range.
- [x] **Web ROM AirDrop**: Drag-and-drop game file uploading with automatic console directory categorization.
- [x] **RomM Server Integration**: Built-in search client for remote RomM personal game collections.

---

## Phase 2: Audio & Peripheral Proxy (v1.2.0)

### 1. Bluetooth Audio Sink & Relay
- **Concept**: The R36S has a 3.5mm headphone jack but lacks wireless Bluetooth audio.
- **Implementation**:
  - Expose a standard USB Audio Class 2.0 gadget (`uac2.usb0`) to the R36S via `libcomposite`.
  - The R36S routes its master ALSA/PulseAudio sound output into the USB gadget.
  - The Pi Zero 2 W's onboard Bluetooth controller pairs with standard wireless headphones/earbuds (e.g., AirPods, Galaxy Buds, Sony XM series).
  - BlueZ + PipeWire routes incoming audio packets to the wireless headset with ultra-low latency (<40ms using aptX Low Latency / AAC).

### 2. Smartphone Virtual Gamepad & Keyboard Proxy
- **Concept**: Provide secondary control and text input without needing a physical keyboard attached to the R36S.
- **Implementation**:
  - Add a USB Human Interface Device (`hid.usb0`) gadget to the composite profile.
  - The Web Management Portal displays an on-screen D-Pad, face buttons, and virtual keyboard.
  - Button presses on a connected smartphone send low-latency WebSocket events to `app.py`, which writes raw HID scancodes to `/dev/hidg0`.
  - Enables convenient cheat entry, DOS/ScummVM text input, and multiplayer player 2 inputs.

---

## Phase 3: Dual-Screen & Auxiliary Gaming Features (v1.3.0)

### 1. Second-Screen NDS & 3DS Display
- **Concept**: Use the physical 2.4" SPI TFT as an auxiliary bottom touch screen for dual-screen emulators (DraStic, melonDS).
- **Implementation**:
  - Deploy a lightweight GStreamer or VNC pipeline over the USB link.
  - Emulator screen output on the R36S splits the top screen to the main 3.5" IPS panel and streams the bottom screen over `192.168.7.1`.
  - The 2.4" SPI screen renders the bottom inventory/map display.
  - Touch coordinates from the XPT2046 touch controller are streamed back to the R36S as virtual mouse events via `/dev/input/eventX`.

### 2. Real-Time RetroAchievements Notification HUD
- **Concept**: Display unlocked achievement badges, description, and game statistics on the 2.4" screen without obscuring gameplay on the main R36S display.
- **Implementation**:
  - RetroArch socket listener connects to RetroArch's network command interface (`UDP 55355`).
  - When an achievement triggers, the 2.4" display briefly flashes a full-screen badge banner with trophy art, point value, and title.

### 3. Smart Battery & Power Profiling
- **Concept**: Measure power draw trends over time and warn of impending low battery.
- **Implementation**:
  - Monitor USB supply voltage drop indicators.
  - Display estimated remaining handheld battery life based on cumulative playtime curves.

---

## Phase 4: Cloud Ecosystem & Seamless Synchronization (v1.4.0)

### 1. Automated Syncthing Multi-Device Mesh
- **Concept**: Seamless cross-platform game progress synchronization across R36S, Steam Deck, Android devices (like the Retroid Pocket Duo), and PC.
- **Implementation**:
  - Headless Syncthing daemon mirrors `/storage/roms/` and `/storage/saves/` across devices over Tailscale.
  - As soon as the R36S is docked or powered via the companion dongle, game saves are automatically synced without manual SD card swapping.

### 2. Autonomous RomM Boxart & State Downloader
- **Concept**: Keep game artwork, manuals, and cheat databases fully updated in the background.
- **Implementation**:
  - Background crawler syncs missing scraper assets (3D boxart, snaps, title screens) directly into the EmulationStation media paths during idle charging periods.

### 3. One-Click OTA Handheld Firmware Backups
- **Concept**: Full remote image backup over the USB network.
- **Implementation**:
  - Trigger `dd` or `partclone` over SSH directly from the companion web portal, saving compressed SD card backup images straight to the Pi's storage or a networked home NAS via Tailscale.

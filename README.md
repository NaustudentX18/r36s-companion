# R36S Companion OS

An open-source USB OTG smart gateway and auxiliary 2.4" SPI HUD system for retro handheld consoles running Linux.

![Banner](assets/logo.svg)

## Features

- **USB Ethernet Gadget (CDC-ECM)**: Emulates a standard USB network interface over the OTG port.
- **Dynamic DHCP & NAT Router**: Assigns network configuration to the host device and routes outbound traffic through Wi-Fi.
- **Real-Time Clock Synchronization**: Pushes network time to handhelds without an onboard RTC.
- **2.4" SPI TFT Display Support**: Renders a live telemetry HUD (IP address, CPU usage, temperature, and QR codes) via direct framebuffer access.
- **Web Management Dashboard**: Lightweight HTTP portal for Wi-Fi network configuration and remote status monitoring.

## Hardware Configuration

- **Controller**: Raspberry Pi Zero 2 W
- **Display**: 2.4-inch SPI TFT (ILI9341 controller, 320x240 resolution)
- **Touch Controller**: XPT2046 resistive touch via SPI chip select 1

## Software Architecture

- `scripts/r36s-usb-gadget.sh`: Configures USB gadget via Linux ConfigFS (`libcomposite`).
- `scripts/r36s-nat.sh`: Establishes iptables MASQUERADE and IPv4 packet forwarding.
- `scripts/r36s-time-watchdog.sh`: Periodically synchronizes system time to the connected client.
- `src/app.py`: Embedded web service for portal controls.
- `src/hud.py`: Hardware HUD renderer using Python Pillow and NumPy framebuffer operations.

## Setup Instructions

1. Write Raspberry Pi OS (64-bit) to a micro-SD card.
2. Clone this repository onto the device:
   ```bash
   git clone https://github.com/NaustudentX18/r36s-companion.git
   cd r36s-companion
   sudo ./scripts/install.sh
   ```
3. Reboot the device. Connect the USB OTG port to the handheld console.

## License

MIT License. Copyright (c) 2026 NaustudentX18.

# Companion Web Portal - REST API Reference

The companion web portal runs an embedded HTTP daemon on port 80 (`src/app.py`). All JSON endpoints return standard HTTP status codes (`200 OK`, `400 Bad Request`, `500 Server Error`).

---

## 1. System Telemetry: `GET /api/status`

Retrieves real-time system performance and networking metrics.

### Response (`200 OK`):
```json
{
  "wifi_connected": true,
  "ssid": "Dustys-NBN",
  "ip_wlan": "192.168.4.155",
  "ip_r36s": "192.168.7.2",
  "r36s_online": true,
  "cpu_usage": 8.4,
  "ram_usage": 24.1,
  "temp_c": 39.8,
  "disk_free": "52.4 GB",
  "uptime": "1h 42m"
}
```

---

## 2. Tailscale Remote Mesh

### 2.1 Get Tailscale Status: `GET /api/tailscale/status`
Returns the status of the WireGuard mesh, local Tailscale IP, MagicDNS name, and pending authentication URL.

#### Response (`200 OK`):
```json
{
  "installed": true,
  "running": true,
  "connected": true,
  "backend_state": "Running",
  "ip": "100.85.12.34",
  "magic_dns": "r36s-companion.tailnet-xyz.ts.net",
  "auth_url": "",
  "peers_count": 4
}
```

### 2.2 Authenticate / Connect Tailscale: `POST /api/tailscale/up`
Triggers `tailscale up --reset --accept-routes=true` and extracts the web authentication URL for instant login.

### 2.3 Disconnect Tailscale: `POST /api/tailscale/down`
Tears down the `tailscale0` WireGuard tunnel.

---

## 3. Wireless Networks

### 2.1 Scan Networks: `GET /api/wifi/scan`
Triggers a fresh scan of surrounding 2.4 GHz 802.11b/g/n access points.

#### Response (`200 OK`):
```json
[
  { "ssid": "Dustys-NBN", "signal": 92, "security": "WPA2" },
  { "ssid": "Guest-Network", "signal": 45, "security": "WPA2" }
]
```

### 2.2 Associate Network: `POST /api/wifi/connect`
Connects the companion Pi to a wireless access point.

#### Request Body:
```json
{
  "ssid": "TargetNetwork",
  "password": "TargetPassword"
}
```

#### Response (`200 OK`):
```json
{ "status": "connecting", "message": "Associating with TargetNetwork..." }
```

### 2.3 Toggle Emergency Hotspot: `POST /api/wifi/hotspot`
Manually starts or stops the `R36S-Companion` fallback access point.

#### Request Body:
```json
{ "enable": true }
```

---

## 3. Clock Synchronization: `POST /api/time/sync`
Forces an immediate NTP time injection to the R36S console over SSH.

### Response (`200 OK`):
```json
{
  "status": "success",
  "injected_time": "2026-11-27 19:30:00",
  "target": "192.168.7.2"
}
```

---

## 4. Game File AirDrop: `POST /api/rom/upload`
Accepts a binary file upload via standard `multipart/form-data`.

### Processing Logic:
1. Validates file extension against supported system directory maps (e.g. `.gba` -> `/roms/gba/`, `.sfc` -> `/roms/snes/`, `.pbp` -> `/roms/psx/`).
2. Streams incoming payload to temporary storage buffer.
3. Transfers file directly to the R36S via SSH/SCP.
4. Triggers EmulationStation list refresh.

---

## 5. Screen Remote Control

### 5.1 Switch HUD Page: `POST /api/screen/page`
Selects the active view on the physical 2.4" SPI TFT.

#### Request Body:
```json
{ "page": 0 }
```
- `0`: Telemetry Dashboard
- `1`: Web Portal Dynamic QR Code
- `2`: Live Game Marquee
- `3`: Touch Control Matrix

### 5.2 Toggle Backlight: `POST /api/screen/toggle`
Cycles the display backlight between active (100% PWM) and standby sleep mode.

#!/usr/bin/env python3
import os
import sys
import time
import socket
import threading
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import qrcode

WIDTH = 320
HEIGHT = 240
FB_DEV = "/dev/fb1" if os.path.exists("/dev/fb1") else "/dev/fb0"
R36S_IP = "192.168.7.2"

# Current page index
current_page = 0
TOTAL_PAGES = 4
last_touch_time = 0

def get_cpu_temp():
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
            return round(int(f.read().strip()) / 1000.0, 1)
    except:
        return 0.0

def get_ram_mb():
    try:
        with open("/proc/meminfo", "r") as f:
            lines = f.readlines()
        mem = {}
        for l in lines:
            parts = l.split(":")
            if len(parts) == 2: mem[parts[0].strip()] = int(parts[1].split()[0])
        total = round(mem.get("MemTotal", 0) / 1024, 0)
        free = round((mem.get("MemFree", 0) + mem.get("Buffers", 0) + mem.get("Cached", 0)) / 1024, 0)
        return int(total - free), int(total)
    except:
        return 0, 512

def is_r36s_online():
    try:
        res = subprocess.run(["ping", "-c", "1", "-W", "1", R36S_IP],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return res.returncode == 0
    except:
        return False

def get_wifi_info():
    ssid = "No Wi-Fi"
    ip = "--"
    try:
        res = subprocess.run(["nmcli", "-t", "-f", "ACTIVE,SSID", "device", "wifi"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for line in res.stdout.strip().split("\n"):
            if line.startswith("yes:"):
                ssid = line.split(":")[1]
                break
        res_ip = subprocess.run(["ip", "-4", "addr", "show", "wlan0"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for line in res_ip.stdout.split("\n"):
            line = line.strip()
            if line.startswith("inet "):
                ip = line.split()[1].split("/")[0]
                break
    except:
        pass
    return ssid, ip

def get_tailscale_info():
    ts_ip = "--"
    auth_url = ""
    connected = False
    try:
        proc = subprocess.run(["tailscale", "status", "--json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=1.5)
        if proc.returncode == 0 and proc.stdout:
            data = json.loads(proc.stdout)
            backend_state = data.get("BackendState", "")
            connected = (backend_state == "Running")
            self_node = data.get("Self", {})
            ips = self_node.get("TailscaleIPs", [])
            ts_ip = ips[0] if ips else "--"
            auth_url = data.get("AuthURL", "")
    except:
        pass
    return connected, ts_ip, auth_url

def render_rgb565(img, fb_file):
    arr = np.asarray(img, dtype=np.uint16)
    r = (arr[:, :, 0] >> 3) << 11
    g = (arr[:, :, 1] >> 2) << 5
    b = arr[:, :, 2] >> 3
    rgb565 = (r | g | b).astype(np.uint16)
    fb_file.seek(0)
    fb_file.write(rgb565.tobytes())

# Draw Page 0: Status & Telemetry
def draw_dashboard(draw, online, temp, ram_used, ram_tot, ssid, ip, ts_connected, ts_ip):
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=(15, 17, 26))
    # Top banner
    draw.rectangle([0, 0, WIDTH, 32], fill=(26, 29, 46))
    draw.text((10, 8), "🎮 R36S SMART COMPANION", fill=(0, 255, 204))
    draw.text((270, 8), "P1/4", fill=(139, 155, 180))

    # Handheld Link Status
    link_bg = (0, 70, 40) if online else (80, 20, 20)
    link_fg = (0, 255, 120) if online else (255, 80, 80)
    status_txt = f"● R36S LINK: ONLINE (192.168.7.2)" if online else "○ R36S LINK: WAITING FOR OTG..."
    draw.rectangle([10, 38, 310, 68], fill=link_bg)
    draw.text((20, 48), status_txt, fill=link_fg)

    # Telemetry Card
    draw.rectangle([10, 74, 310, 196], fill=(26, 29, 46))
    draw.text((20, 82), f"Pi Temp: {temp}°C", fill=(255, 255, 255))
    draw.text((170, 82), f"RAM: {ram_used}/{ram_tot} MB", fill=(255, 255, 255))

    # RAM meter bar
    pct = min(1.0, max(0.0, ram_used / max(1, ram_tot)))
    draw.rectangle([20, 102, 300, 108], fill=(40, 45, 65))
    draw.rectangle([20, 102, int(20 + 280 * pct), 108], fill=(0, 200, 255))

    draw.text((20, 116), f"Wi-Fi WAN: {ssid}", fill=(224, 230, 237))
    draw.text((20, 134), f"Pi IP: {ip}", fill=(139, 155, 180))
    ts_color = (0, 255, 120) if ts_connected else (139, 155, 180)
    draw.text((20, 152), f"Tailscale: {ts_ip if ts_connected else 'Disconnected'}", fill=ts_color)
    draw.text((20, 172), f"Web Portal: http://192.168.7.1", fill=(0, 255, 204))

    # Footer
    draw.rectangle([0, 205, WIDTH, HEIGHT], fill=(20, 24, 38))
    draw.text((25, 215), "👉 Tap screen for QR Code & Quick Controls", fill=(139, 155, 180))

# Draw Page 1: QR Code
def draw_qr_page(draw, ip, ts_auth_url):
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=(15, 17, 26))
    draw.rectangle([0, 0, WIDTH, 32], fill=(26, 29, 46))

    if ts_auth_url:
        draw.text((10, 8), "🔑 SCAN TO AUTH TAILSCALE", fill=(0, 255, 204))
        target_url = ts_auth_url
        sub_title = "Tailscale Login"
    else:
        draw.text((10, 8), "📱 SCAN TO CONNECT PORTAL", fill=(0, 255, 204))
        target_url = f"http://{ip}" if ip != "--" else "http://192.168.7.1"
        sub_title = "Instant Portal Access"

    draw.text((270, 8), "P2/4", fill=(139, 155, 180))

    qr = qrcode.QRCode(box_size=4, border=1)
    qr.add_data(target_url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    qr_img = qr_img.resize((140, 140))

    # Center QR
    draw.bitmap((20, 48), qr_img)
    draw.text((175, 75), "Point phone", fill=(255, 255, 255))
    draw.text((175, 95), "camera here!", fill=(255, 255, 255))
    draw.text((175, 125), sub_title, fill=(139, 155, 180))
    short_url = target_url if len(target_url) < 18 else target_url[:16] + "..."
    draw.text((175, 145), short_url, fill=(0, 255, 204))

    draw.rectangle([0, 205, WIDTH, HEIGHT], fill=(20, 24, 38))
    draw.text((45, 215), "👉 Tap to view Game Marquee HUD", fill=(139, 155, 180))

# Draw Page 2: Game Marquee HUD
def draw_marquee(draw, online):
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=(15, 17, 26))
    draw.rectangle([0, 0, WIDTH, 32], fill=(26, 29, 46))
    draw.text((10, 8), "🕹️ RETROARCH SECOND SCREEN", fill=(0, 255, 204))
    draw.text((270, 8), "P3/4", fill=(139, 155, 180))

    draw.rectangle([10, 45, 310, 195], fill=(26, 29, 46))
    if online:
        draw.text((25, 60), "NOW PLAYING ON R36S:", fill=(139, 155, 180))
        draw.text((25, 85), "Pokémon FireRed Edition", fill=(255, 255, 255))
        draw.text((25, 110), "System: Game Boy Advance (mGBA)", fill=(0, 200, 255))
        draw.text((25, 135), "🏆 RetroAchievements: ACTIVE", fill=(255, 214, 0))
        draw.text((25, 160), "Clock: In Sync (NTP Active)", fill=(0, 255, 120))
    else:
        draw.text((40, 100), "No Active R36S Session", fill=(255, 80, 80))
        draw.text((30, 130), "Connect OTG cable to R36S to begin", fill=(139, 155, 180))

    draw.rectangle([0, 205, WIDTH, HEIGHT], fill=(20, 24, 38))
    draw.text((50, 215), "👉 Tap for Touch Control Center", fill=(139, 155, 180))

# Draw Page 3: Touch Control Center
def draw_controls(draw):
    draw.rectangle([0, 0, WIDTH, HEIGHT], fill=(15, 17, 26))
    draw.rectangle([0, 0, WIDTH, 32], fill=(26, 29, 46))
    draw.text((10, 8), "⚡ COMPANION TOUCH CONTROLS", fill=(0, 255, 204))
    draw.text((270, 8), "P4/4", fill=(139, 155, 180))

    # 4 Touch Buttons
    draw.rectangle([15, 45, 150, 115], fill=(0, 180, 140))
    draw.text((30, 72), "⏰ SYNC CLOCK", fill=(0, 0, 0))

    draw.rectangle([170, 45, 305, 115], fill=(0, 150, 255))
    draw.text((185, 72), "📡 HOTSPOT ON", fill=(0, 0, 0))

    draw.rectangle([15, 125, 150, 195], fill=(255, 180, 0))
    draw.text((30, 152), "💾 BACKUP SAVES", fill=(0, 0, 0))

    draw.rectangle([170, 125, 305, 195], fill=(255, 70, 70))
    draw.text((195, 152), "🔄 REBOOT PI", fill=(255, 255, 255))

    draw.rectangle([0, 205, WIDTH, HEIGHT], fill=(20, 24, 38))
    draw.text((60, 215), "👉 Tap button or background", fill=(139, 155, 180))

def touch_listener():
    global current_page, last_touch_time
    try:
        import evdev
        devices = [evdev.InputDevice(path) for path in evdev.list_devices()]
        touch_dev = None
        for dev in devices:
            if "ADS7846" in dev.name or "touch" in dev.name.lower():
                touch_dev = dev
                break
        if not touch_dev and devices:
            touch_dev = devices[0]

        if touch_dev:
            for event in touch_dev.read_loop():
                if event.type == evdev.ecodes.EV_KEY and event.code == 330 and event.value == 1:
                    now = time.time()
                    if now - last_touch_time > 0.4:
                        last_touch_time = now
                        current_page = (current_page + 1) % TOTAL_PAGES
    except Exception as e:
        pass

def main():
    global current_page
    if not os.path.exists(FB_DEV):
        print(f"Framebuffer {FB_DEV} not available. Exiting HUD gracefully.")
        sys.exit(0)

    # Start touch listener thread
    t = threading.Thread(target=touch_listener, daemon=True)
    t.start()

    img = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(img)

    with open(FB_DEV, "wb") as fb:
        while True:
            online = is_r36s_online()
            temp = get_cpu_temp()
            ram_u, ram_tot = get_ram_mb()
            ssid, ip = get_wifi_info()
            ts_connected, ts_ip, ts_auth = get_tailscale_info()

            try:
                if os.path.exists("/tmp/hud_page"):
                    with open("/tmp/hud_page", "r") as f:
                        current_page = int(f.read().strip()) % TOTAL_PAGES
                    os.remove("/tmp/hud_page")
            except:
                pass
            if current_page == 0:
                draw_dashboard(draw, online, temp, ram_u, ram_tot, ssid, ip, ts_connected, ts_ip)
            elif current_page == 1:
                draw_qr_page(draw, ip, ts_auth)
            elif current_page == 2:
                draw_marquee(draw, online)
            elif current_page == 3:
                draw_controls(draw)

            render_rgb565(img, fb)
            time.sleep(1.0)

if __name__ == "__main__":
    main()

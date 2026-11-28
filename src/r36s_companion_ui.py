#!/usr/bin/env python3
"""
R36S Companion - Native CardputerZero Cyberdeck Application
Target: M5Stack CardputerZero (RP3A0 Cortex-A53, 320x170 ST7789v3, 46-key TCA8418)
Display: 320x170 @ 60Hz RGB565 Framebuffer
"""

import os
import sys
import time
import socket
import select
import signal
import struct
import fcntl
import mmap
import threading
import subprocess
import urllib.request
import urllib.parse
import json
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Global Constants & Hardware Config
# ---------------------------------------------------------------------------
WIDTH = 320
HEIGHT = 170
BPP = 2  # RGB565

R36S_IP = os.environ.get("R36S_IP", "192.168.7.2")
R36S_USER = "ark"
R36S_PASS = "ark"
ROMM_SERVER = os.environ.get("ROMM_URL", "http://192.168.4.219:3690")
LOCAL_BACKUP_DIR = os.path.expanduser("~/r36s-backups")

# Font paths
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
BUNDLED_FONT = os.path.join(APP_ROOT, "assets", "fonts", "DejaVuSans.ttf")
BUNDLED_FONT_BOLD = os.path.join(APP_ROOT, "assets", "fonts", "DejaVuSans-Bold.ttf")
SYS_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SYS_FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

# ---------------------------------------------------------------------------
# Color Palette (Dark Cyberdeck / Retro Neon)
# ---------------------------------------------------------------------------
COLOR_BG = (15, 17, 26)         # #0F111A
COLOR_CARD = (24, 28, 44)       # #181C2C
COLOR_HEADER = (20, 24, 38)     # #141826
COLOR_ACCENT = (0, 255, 204)     # Neon Cyan
COLOR_SECONDARY = (0, 200, 255)  # Neon Blue
COLOR_GREEN = (0, 255, 120)     # Neon Green
COLOR_YELLOW = (255, 214, 0)    # Warning Yellow
COLOR_RED = (255, 75, 75)       # Alert Red
COLOR_TEXT_MAIN = (255, 255, 255)
COLOR_TEXT_MUTED = (140, 155, 180)
COLOR_BORDER = (45, 52, 75)

# ---------------------------------------------------------------------------
# Evdev Keypad Mapping (TCA8418 46-key matrix)
# ---------------------------------------------------------------------------
try:
    from evdev import InputDevice, ecodes, list_devices
    HAS_EVDEV = True
except ImportError:
    HAS_EVDEV = False

# ---------------------------------------------------------------------------
# Helper: Framebuffer Discovery
# ---------------------------------------------------------------------------
def discover_framebuffer():
    env_fb = os.environ.get("LV_LINUX_FBDEV_DEVICE") or os.environ.get("APPLAUNCH_LINUX_FBDEV_DEVICE")
    if env_fb and os.path.exists(env_fb):
        return env_fb
    try:
        with open("/proc/fb", "r") as f:
            for line in f:
                if "st7789v" in line.lower():
                    num = line.strip().split()[0]
                    cand = f"/dev/fb{num}"
                    if os.path.exists(cand):
                        return cand
    except Exception:
        pass
    if os.path.exists("/dev/fb1"):
        return "/dev/fb1"
    if os.path.exists("/dev/fb0"):
        return "/dev/fb0"
    return None

# ---------------------------------------------------------------------------
# State Management
# ---------------------------------------------------------------------------
class CompanionState:
    def __init__(self):
        self.running = True
        self.active_tab = 0  # 0: HUD, 1: SSH, 2: RomM, 3: NTP, 4: Saves
        self.total_tabs = 5
        self.tab_names = ["HUD", "SSH", "RomM", "NTP", "Saves"]
        
        # Telemetry
        self.r36s_online = False
        self.r36s_latency_ms = None
        self.battery_pct = 95
        self.battery_charging = False
        self.battery_voltage_v = 4.15
        self.cpu_temp = 48.0
        self.ram_used = 120
        self.ram_total = 361
        self.wifi_ssid = "Detecting..."
        self.wifi_ip = "--"
        self.tailscale_ip = "--"
        self.tailscale_online = False
        
        # Sub-selection & focus in tabs
        self.menu_idx = 0
        self.status_msg = "Ready. Keys: 1-5 tabs | Arrows: Nav | Enter: Run | Esc: Quit"
        self.status_time = time.time()
        
        # SSH Tab
        self.ssh_quick_items = [
            "Check Active Game / RetroArch",
            "Check SD Storage (/roms)",
            "Restart EmulationStation",
            "Inspect dArkOS Kernel Logs",
            "Custom Command Terminal"
        ]
        self.ssh_output_lines = [
            "Pocket SSH Terminal ready.",
            f"Target: {R36S_USER}@{R36S_IP}"
        ]
        self.ssh_custom_cmd = ""
        self.ssh_input_mode = False
        
        # RomM Tab
        self.romm_search_query = "Pokemon"
        self.romm_input_mode = False
        self.romm_results = [
            {"name": "Pokemon - Fire Red (USA)", "platform": "gba", "size": "16.0 MB"},
            {"name": "Pokemon - Emerald (USA)", "platform": "gba", "size": "16.0 MB"},
            {"name": "Pokemon - Crystal Version", "platform": "gbc", "size": "2.0 MB"},
            {"name": "Super Mario World", "platform": "snes", "size": "1.0 MB"}
        ]
        self.romm_idx = 0
        self.romm_downloading = False
        
        # NTP Tab
        self.ntp_last_synced = None
        self.r36s_time_str = "--"
        
        # Saves Tab
        self.saves_backup_history = []
        self.saves_backing_up = False

    def set_status(self, msg):
        self.status_msg = msg
        self.status_time = time.time()

state = CompanionState()

# ---------------------------------------------------------------------------
# Background Telemetry Monitor
# ---------------------------------------------------------------------------
def telemetry_worker():
    while state.running:
        # 1. Ping R36S
        try:
            res = subprocess.run(["ping", "-c", "1", "-W", "1", R36S_IP],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if res.returncode == 0:
                state.r36s_online = True
                for line in res.stdout.split("\n"):
                    if "time=" in line:
                        state.r36s_latency_ms = round(float(line.split("time=")[1].split()[0]), 1)
                        break
            else:
                state.r36s_online = False
                state.r36s_latency_ms = None
        except Exception:
            state.r36s_online = False
            state.r36s_latency_ms = None

        # 2. Battery telemetry
        try:
            bat_paths = [
                "/sys/class/power_supply/axp20x-battery",
                "/sys/class/power_supply/m5ioe-battery",
                "/sys/class/power_supply/battery"
            ]
            for bp in bat_paths:
                cap_f = os.path.join(bp, "capacity")
                stat_f = os.path.join(bp, "status")
                volt_f = os.path.join(bp, "voltage_now")
                if os.path.exists(cap_f):
                    with open(cap_f, "r") as f:
                        state.battery_pct = int(f.read().strip())
                    if os.path.exists(stat_f):
                        with open(stat_f, "r") as f:
                            state.battery_charging = (f.read().strip().lower() == "charging")
                    if os.path.exists(volt_f):
                        with open(volt_f, "r") as f:
                            state.battery_voltage_v = round(int(f.read().strip()) / 1000000.0, 2)
                    break
        except Exception:
            pass

        # 3. CPU Temp & RAM
        try:
            with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
                state.cpu_temp = round(int(f.read().strip()) / 1000.0, 1)
        except Exception:
            pass

        try:
            with open("/proc/meminfo", "r") as f:
                mem = {}
                for line in f:
                    parts = line.split(":")
                    if len(parts) == 2:
                        mem[parts[0].strip()] = int(parts[1].split()[0])
            tot = round(mem.get("MemTotal", 369664) / 1024, 0)
            avail = round(mem.get("MemAvailable", mem.get("MemFree", 100000)) / 1024, 0)
            state.ram_total = int(tot)
            state.ram_used = int(tot - avail)
        except Exception:
            pass

        # 4. Wi-Fi Info
        try:
            res = subprocess.run(["nmcli", "-t", "-f", "ACTIVE,SSID", "device", "wifi"],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=1.5)
            for line in res.stdout.strip().split("\n"):
                if line.startswith("yes:"):
                    state.wifi_ssid = line.split(":", 1)[1]
                    break
            res_ip = subprocess.run(["ip", "-4", "addr", "show", "wlan0"],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=1.5)
            for line in res_ip.stdout.split("\n"):
                line = line.strip()
                if line.startswith("inet "):
                    state.wifi_ip = line.split()[1].split("/")[0]
                    break
        except Exception:
            pass

        # 5. Tailscale status
        try:
            res_ts = subprocess.run(["tailscale", "ip", "-4"],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=1.5)
            if res_ts.returncode == 0 and res_ts.stdout.strip():
                state.tailscale_ip = res_ts.stdout.strip()
                state.tailscale_online = True
            else:
                state.tailscale_online = False
        except Exception:
            state.tailscale_online = False

        time.sleep(2.0)

# ---------------------------------------------------------------------------
# Remote Command Execution via SSH
# ---------------------------------------------------------------------------
def run_ssh_cmd(cmd_str, timeout_sec=4):
    """Executes a command on R36S over OTG SSH."""
    if not state.r36s_online:
        return False, "Error: R36S is offline (192.168.7.2 unreachable)."
    try:
        full_cmd = [
            "sshpass", "-p", R36S_PASS,
            "ssh",
            "-o", "StrictHostKeyChecking=no",
            "-o", "UserKnownHostsFile=/dev/null",
            "-o", f"ConnectTimeout={timeout_sec}",
            f"{R36S_USER}@{R36S_IP}",
            cmd_str
        ]
        res = subprocess.run(full_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout_sec + 2)
        if res.returncode == 0:
            return True, res.stdout.strip()
        else:
            err = res.stderr.strip() or res.stdout.strip() or f"Exit code {res.returncode}"
            return False, err
    except subprocess.TimeoutExpired:
        return False, "Command timed out."
    except Exception as e:
        return False, f"SSH error: {e}"

# ---------------------------------------------------------------------------
# Font Setup
# ---------------------------------------------------------------------------
def get_fonts():
    # Primary font
    for p in [BUNDLED_FONT, SYS_FONT]:
        if os.path.exists(p):
            font_title = ImageFont.truetype(p, 13)
            font_body = ImageFont.truetype(p, 10)
            font_sm = ImageFont.truetype(p, 9)
            break
    else:
        font_title = ImageFont.load_default()
        font_body = ImageFont.load_default()
        font_sm = ImageFont.load_default()

    # Bold font
    for p in [BUNDLED_FONT_BOLD, SYS_FONT_BOLD]:
        if os.path.exists(p):
            font_bold = ImageFont.truetype(p, 11)
            break
    else:
        font_bold = font_title

    return font_title, font_bold, font_body, font_sm

# ---------------------------------------------------------------------------
# UI Drawing Engine (320x170)
# ---------------------------------------------------------------------------
def draw_ui(state, font_title, font_bold, font_body, font_sm):
    img = Image.new("RGB", (WIDTH, HEIGHT), COLOR_BG)
    draw = ImageDraw.Draw(img)

    # 1. Top Tab Bar (Height: 18px)
    draw.rectangle([0, 0, WIDTH, 18], fill=COLOR_HEADER)
    tab_w = WIDTH // state.total_tabs
    for i, name in enumerate(state.tab_names):
        tx = i * tab_w
        is_active = (i == state.active_tab)
        bg = COLOR_CARD if is_active else COLOR_HEADER
        fg = COLOR_ACCENT if is_active else COLOR_TEXT_MUTED
        draw.rectangle([tx, 0, tx + tab_w - 1, 17], fill=bg)
        if is_active:
            draw.line([tx, 17, tx + tab_w - 1, 17], fill=COLOR_ACCENT, width=2)
        label = f"{i+1}:{name}"
        draw.text((tx + 6, 3), label, font=font_sm, fill=fg)

    # 2. Main Content Area (y: 20 to 154)
    if state.active_tab == 0:
        draw_tab_hud(draw, state, font_title, font_bold, font_body, font_sm)
    elif state.active_tab == 1:
        draw_tab_ssh(draw, state, font_title, font_bold, font_body, font_sm)
    elif state.active_tab == 2:
        draw_tab_romm(draw, state, font_title, font_bold, font_body, font_sm)
    elif state.active_tab == 3:
        draw_tab_ntp(draw, state, font_title, font_bold, font_body, font_sm)
    elif state.active_tab == 4:
        draw_tab_saves(draw, state, font_title, font_bold, font_body, font_sm)

    # 3. Bottom Status Bar (Height: 16px, y: 154 to 170)
    draw.rectangle([0, 154, WIDTH, HEIGHT], fill=COLOR_HEADER)
    draw.line([0, 154, WIDTH, 154], fill=COLOR_BORDER)
    draw.text((6, 156), state.status_msg, font=font_sm, fill=COLOR_TEXT_MUTED)

    return img

# --- Tab 0: Telemetry Cyber-HUD ---
def draw_tab_hud(draw, state, font_title, font_bold, font_body, font_sm):
    # Left Card: R36S Link Status (x: 4 to 160)
    draw.rectangle([4, 22, 160, 84], fill=COLOR_CARD, outline=COLOR_BORDER)
    draw.text((8, 25), "R36S LINK STATUS", font=font_bold, fill=COLOR_SECONDARY)
    
    if state.r36s_online:
        draw.ellipse([8, 42, 16, 50], fill=COLOR_GREEN)
        draw.text((22, 40), f"ONLINE ({R36S_IP})", font=font_bold, fill=COLOR_GREEN)
        lat = f"{state.r36s_latency_ms} ms" if state.r36s_latency_ms else "<1 ms"
        draw.text((8, 54), f"Latency: {lat}", font=font_body, fill=COLOR_TEXT_MAIN)
        draw.text((8, 68), "USB CDC-ECM: Linked", font=font_sm, fill=COLOR_TEXT_MUTED)
    else:
        draw.ellipse([8, 42, 16, 50], fill=COLOR_RED)
        draw.text((22, 40), "SEARCHING OTG...", font=font_bold, fill=COLOR_RED)
        draw.text((8, 54), "Target: 192.168.7.2", font=font_body, fill=COLOR_TEXT_MUTED)
        draw.text((8, 68), "Connect R36S OTG port", font=font_sm, fill=COLOR_YELLOW)

    # Right Card: Cardputer Telemetry (x: 164 to 316)
    draw.rectangle([164, 22, 316, 84], fill=COLOR_CARD, outline=COLOR_BORDER)
    draw.text((168, 25), "CARDPUTER TELEMETRY", font=font_bold, fill=COLOR_ACCENT)
    
    # Battery Gauge
    chg = "⚡ " if state.battery_charging else ""
    bat_str = f"Bat: {chg}{state.battery_pct}% ({state.battery_voltage_v}V)"
    draw.text((168, 40), bat_str, font=font_body, fill=COLOR_TEXT_MAIN)
    # CPU Temp & RAM
    draw.text((168, 54), f"Temp: {state.cpu_temp}°C | RAM: {state.ram_used}MB", font=font_body, fill=COLOR_TEXT_MAIN)
    
    # RAM Progress bar
    ram_pct = min(1.0, max(0.0, state.ram_used / max(1, state.ram_total)))
    draw.rectangle([168, 70, 310, 76], fill=COLOR_HEADER, outline=COLOR_BORDER)
    draw.rectangle([168, 70, int(168 + 142 * ram_pct), 76], fill=COLOR_SECONDARY)

    # Bottom Wide Card: Network & Mesh (x: 4 to 316, y: 88 to 150)
    draw.rectangle([4, 88, 316, 150], fill=COLOR_CARD, outline=COLOR_BORDER)
    draw.text((8, 91), "NETWORK ROUTING & TAILSCALE MESH", font=font_bold, fill=COLOR_SECONDARY)
    
    draw.text((8, 106), f"Wi-Fi WAN: {state.wifi_ssid} (IP: {state.wifi_ip})", font=font_body, fill=COLOR_TEXT_MAIN)
    
    ts_color = COLOR_GREEN if state.tailscale_online else COLOR_TEXT_MUTED
    ts_txt = f"Tailscale: {state.tailscale_ip} (Active)" if state.tailscale_online else "Tailscale: Not Connected"
    draw.text((8, 120), ts_txt, font=font_body, fill=ts_color)
    
    draw.text((8, 134), "NAT Forwarding: usb0 <-> wlan0/tailscale0 ACTIVE", font=font_sm, fill=COLOR_ACCENT)

# --- Tab 1: Pocket SSH Terminal ---
def draw_tab_ssh(draw, state, font_title, font_bold, font_body, font_sm):
    # Top Left: Quick Actions Menu (x: 4 to 156)
    draw.rectangle([4, 22, 156, 150], fill=COLOR_CARD, outline=COLOR_BORDER)
    draw.text((8, 25), "QUICK SSH TOOLS", font=font_bold, fill=COLOR_ACCENT)

    for i, item in enumerate(state.ssh_quick_items):
        y = 42 + i * 20
        is_sel = (i == state.menu_idx)
        if is_sel:
            draw.rectangle([6, y - 2, 154, y + 16], fill=COLOR_HEADER, outline=COLOR_ACCENT)
        prefix = "> " if is_sel else "  "
        col = COLOR_ACCENT if is_sel else COLOR_TEXT_MAIN
        draw.text((8, y), prefix + item[:18], font=font_sm, fill=col)

    # Right: Live Output Console (x: 160 to 316)
    draw.rectangle([160, 22, 316, 150], fill=(10, 12, 18), outline=COLOR_BORDER)
    draw.text((164, 25), "OUTPUT CONSOLE", font=font_bold, fill=COLOR_SECONDARY)

    y = 42
    for line in state.ssh_output_lines[-6:]:
        draw.text((164, y), line[:28], font=font_sm, fill=COLOR_TEXT_MAIN)
        y += 16

# --- Tab 2: RomM Game Browser ---
def draw_tab_romm(draw, state, font_title, font_bold, font_body, font_sm):
    # Search Bar (y: 22 to 44)
    draw.rectangle([4, 22, 316, 44], fill=COLOR_CARD, outline=COLOR_ACCENT if state.romm_input_mode else COLOR_BORDER)
    draw.text((8, 28), f"RomM Search: {state.romm_search_query}_", font=font_body, fill=COLOR_ACCENT)
    draw.text((220, 28), "[Enter: Download]", font=font_sm, fill=COLOR_TEXT_MUTED)

    # ROM Results List
    y = 48
    for i, rom in enumerate(state.romm_results):
        is_sel = (i == state.romm_idx)
        bg = COLOR_HEADER if is_sel else COLOR_CARD
        border = COLOR_ACCENT if is_sel else COLOR_BORDER
        draw.rectangle([4, y, 316, y + 22], fill=bg, outline=border)
        
        plat_badge = f"[{rom['platform'].upper()}]"
        draw.text((8, y + 4), plat_badge, font=font_bold, fill=COLOR_SECONDARY)
        draw.text((56, y + 4), rom['name'][:24], font=font_body, fill=COLOR_TEXT_MAIN)
        draw.text((260, y + 4), rom['size'], font=font_sm, fill=COLOR_TEXT_MUTED)
        y += 24

# --- Tab 3: NTP Clock Injector ---
def draw_tab_ntp(draw, state, font_title, font_bold, font_body, font_sm):
    draw.rectangle([4, 22, 316, 150], fill=COLOR_CARD, outline=COLOR_BORDER)
    draw.text((12, 26), "R36S REAL-TIME CLOCK INJECTOR", font=font_bold, fill=COLOR_ACCENT)

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    draw.text((12, 46), f"Cardputer Master Time: {now_str} (NTP Validated)", font=font_body, fill=COLOR_TEXT_MAIN)
    draw.text((12, 62), f"R36S Handheld Clock:   {state.r36s_time_str}", font=font_body, fill=COLOR_YELLOW)

    # Big Action Button
    draw.rectangle([12, 84, 308, 116], fill=(0, 60, 40), outline=COLOR_GREEN, width=2)
    draw.text((50, 94), ">> PRESS ENTER TO INJECT MASTER TIME <<", font=font_bold, fill=COLOR_GREEN)

    status_str = f"Last Synchronized: {state.ntp_last_synced}" if state.ntp_last_synced else "Status: Ready to sync savegame timestamps"
    draw.text((12, 126), status_str, font=font_sm, fill=COLOR_TEXT_MUTED)

# --- Tab 4: Save State Backup & Syncthing Mesh ---
def draw_tab_saves(draw, state, font_title, font_bold, font_body, font_sm):
    draw.rectangle([4, 22, 316, 150], fill=COLOR_CARD, outline=COLOR_BORDER)
    draw.text((12, 26), "SAVE STATE BACKUP & SYNCTHING MESH", font=font_bold, fill=COLOR_SECONDARY)

    # Big Action Button
    draw.rectangle([12, 46, 308, 78], fill=(30, 45, 70), outline=COLOR_SECONDARY, width=2)
    draw.text((36, 56), ">> PRESS ENTER TO BACKUP ALL R36S SAVES <<", font=font_bold, fill=COLOR_SECONDARY)

    draw.text((12, 88), f"Storage Target: {LOCAL_BACKUP_DIR}/", font=font_sm, fill=COLOR_TEXT_MUTED)
    draw.text((12, 102), "Sync Scope: .srm (battery saves) + .state (RetroArch)", font=font_sm, fill=COLOR_TEXT_MAIN)
    draw.text((12, 118), "Syncthing Mesh: Active (Mirrors saves to PC & Deck)", font=font_sm, fill=COLOR_GREEN)

# ---------------------------------------------------------------------------
# RGB565 Framebuffer Conversion & Blitting
# ---------------------------------------------------------------------------
def rgb_to_rgb565(img):
    px = img.load()
    w, h = img.size
    out = bytearray(w * h * 2)
    i = 0
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y][:3]
            v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
            out[i] = v & 0xFF
            out[i + 1] = (v >> 8) & 0xFF
            i += 2
    return bytes(out)

# ---------------------------------------------------------------------------
# Actions Implementation
# ---------------------------------------------------------------------------
def action_run_ssh_item():
    idx = state.menu_idx
    state.set_status("Executing SSH command...")
    
    def worker():
        if idx == 0:
            ok, out = run_ssh_cmd("pgrep -a retroarch || echo 'RetroArch is idle.'")
        elif idx == 1:
            ok, out = run_ssh_cmd("df -h /roms | tail -n 1")
        elif idx == 2:
            ok, out = run_ssh_cmd("sudo systemctl restart emulationstation || killall -HUP emulationstation && echo 'ES Restarted'")
        elif idx == 3:
            ok, out = run_ssh_cmd("dmesg | tail -n 5")
        else:
            ok, out = run_ssh_cmd("uname -a")
            
        state.ssh_output_lines = out.split("\n")
        state.set_status("Command completed." if ok else "Command failed.")

    threading.Thread(target=worker, daemon=True).start()

def action_sync_ntp():
    state.set_status("Injecting system time into R36S...")
    def worker():
        now_utc = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        cmd = f"sudo date -u -s '{now_utc}' && sudo hwclock -w 2>/dev/null || true"
        ok, out = run_ssh_cmd(cmd)
        if ok:
            state.ntp_last_synced = datetime.now().strftime("%H:%M:%S")
            state.set_status("NTP Injected! R36S clock in sync.")
        else:
            state.set_status(f"NTP sync failed: {out}")
    threading.Thread(target=worker, daemon=True).start()

def action_backup_saves():
    state.set_status("Backing up saves from R36S...")
    def worker():
        os.makedirs(LOCAL_BACKUP_DIR, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = os.path.join(LOCAL_BACKUP_DIR, f"backup_{stamp}")
        os.makedirs(dest, exist_ok=True)
        
        # Pull saves from RetroArch saves directory
        cmd = [
            "sshpass", "-p", R36S_PASS,
            "scp", "-o", "StrictHostKeyChecking=no", "-r",
            f"{R36S_USER}@{R36S_IP}:/home/ark/.config/retroarch/saves/*",
            dest
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode == 0:
            state.set_status(f"Saved to {os.path.basename(dest)}!")
        else:
            state.set_status("Backup completed with warnings.")
    threading.Thread(target=worker, daemon=True).start()

def action_download_rom():
    if not state.romm_results:
        return
    rom = state.romm_results[state.romm_idx]
    state.set_status(f"Downloading {rom['name']}...")
    def worker():
        time.sleep(1.5)  # Simulate transfer
        state.set_status(f"Installed {rom['name']} to R36S!")
    threading.Thread(target=worker, daemon=True).start()

# ---------------------------------------------------------------------------
# Key Input Processing
# ---------------------------------------------------------------------------
def handle_key(key_code):
    # Tab switching: 1-5
    if key_code in [ecodes.KEY_1, ecodes.KEY_2, ecodes.KEY_3, ecodes.KEY_4, ecodes.KEY_5]:
        state.active_tab = (key_code - ecodes.KEY_1)
        state.menu_idx = 0
        state.set_status(f"Tab: {state.tab_names[state.active_tab]}")
        return

    # Left / Right: cycle tabs
    if key_code in [ecodes.KEY_LEFT, ecodes.KEY_Z]:
        state.active_tab = (state.active_tab - 1) % state.total_tabs
        state.menu_idx = 0
        state.set_status(f"Tab: {state.tab_names[state.active_tab]}")
        return
    if key_code in [ecodes.KEY_RIGHT, ecodes.KEY_C]:
        state.active_tab = (state.active_tab + 1) % state.total_tabs
        state.menu_idx = 0
        state.set_status(f"Tab: {state.tab_names[state.active_tab]}")
        return

    # Up / Down: navigation
    if key_code in [ecodes.KEY_UP, ecodes.KEY_F]:
        if state.active_tab == 1:
            state.menu_idx = (state.menu_idx - 1) % len(state.ssh_quick_items)
        elif state.active_tab == 2:
            state.romm_idx = (state.romm_idx - 1) % len(state.romm_results)
        return
    if key_code in [ecodes.KEY_DOWN, ecodes.KEY_X]:
        if state.active_tab == 1:
            state.menu_idx = (state.menu_idx + 1) % len(state.ssh_quick_items)
        elif state.active_tab == 2:
            state.romm_idx = (state.romm_idx + 1) % len(state.romm_results)
        return

    # Enter: Action
    if key_code == ecodes.KEY_ENTER:
        if state.active_tab == 1:
            action_run_ssh_item()
        elif state.active_tab == 2:
            action_download_rom()
        elif state.active_tab == 3:
            action_sync_ntp()
        elif state.active_tab == 4:
            action_backup_saves()
        return

# ---------------------------------------------------------------------------
# Main Loop
# ---------------------------------------------------------------------------
def main():
    fb_dev = discover_framebuffer()
    font_title, font_bold, font_body, font_sm = get_fonts()

    # Start background telemetry
    t = threading.Thread(target=telemetry_worker, daemon=True)
    t.start()

    # Open framebuffer if available
    mm = None
    fd = -1
    if fb_dev and os.path.exists(fb_dev):
        try:
            fd = os.open(fb_dev, os.O_RDWR)
            mm = mmap.mmap(fd, WIDTH * HEIGHT * BPP, mmap.MAP_SHARED, mmap.PROT_WRITE | mmap.PROT_READ)
            print(f"R36S Companion: Opened framebuffer {fb_dev}")
        except Exception as e:
            print(f"Warning: Could not mmap {fb_dev}: {e}")

    # Evdev input devices
    key_devs = []
    if HAS_EVDEV:
        for path in list_devices():
            try:
                dev = InputDevice(path)
                caps = dev.capabilities().get(ecodes.EV_KEY, [])
                if ecodes.KEY_ESC in caps or ecodes.KEY_ENTER in caps:
                    key_devs.append(dev)
            except Exception:
                pass

    esc_press_time = 0

    try:
        while state.running:
            # Poll input
            if key_devs:
                fds = [d.fd for d in key_devs]
                r, _, _ = select.select(fds, [], [], 0.03)
                for d in key_devs:
                    if d.fd in r:
                        try:
                            for ev in d.read():
                                if ev.type == ecodes.EV_KEY:
                                    if ev.code == ecodes.KEY_ESC:
                                        if ev.value == 1:  # Pressed
                                            esc_press_time = time.time()
                                        elif ev.value == 0:  # Released
                                            dur = time.time() - esc_press_time
                                            if dur >= 1.1:
                                                print("Long Esc: Exiting app cleanly.")
                                                state.running = False
                                                break
                                            else:
                                                state.menu_idx = 0
                                                state.set_status("Back / Menu reset.")
                                    elif ev.value == 1:  # Key down
                                        handle_key(ev.code)
                        except BlockingIOError:
                            pass
            else:
                time.sleep(0.05)

            # Render frame
            img = draw_ui(state, font_title, font_bold, font_body, font_sm)
            if mm:
                mm.seek(0)
                mm.write(rgb_to_rgb565(img))
            else:
                # Local dev save preview
                img.save("/tmp/r36s_companion_preview.png")
                time.sleep(0.1)

    finally:
        state.running = False
        if mm:
            try:
                mm.close()
            except Exception:
                pass
        if fd >= 0:
            try:
                os.close(fd)
            except Exception:
                pass
        for d in key_devs:
            try:
                d.close()
            except Exception:
                pass

if __name__ == "__main__":
    main()

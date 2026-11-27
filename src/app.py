#!/usr/bin/env python3
import os
import sys
import json
import time
import socket
import subprocess
import urllib.request
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

HOST = "0.0.0.0"
PORT = 80
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
ROMM_SERVER = os.environ.get("ROMM_URL", "http://192.168.4.219:3690")
R36S_IP = "192.168.7.2"

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(BACKUP_DIR, exist_ok=True)

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

def get_cpu_temp():
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
            return round(int(f.read().strip()) / 1000.0, 1)
    except:
        return 0.0

def get_ram_info():
    try:
        with open("/proc/meminfo", "r") as f:
            lines = f.readlines()
        mem = {}
        for line in lines:
            parts = line.split(":")
            if len(parts) == 2:
                mem[parts[0].strip()] = int(parts[1].split()[0])
        total = round(mem.get("MemTotal", 0) / 1024, 1)
        free = round((mem.get("MemFree", 0) + mem.get("Buffers", 0) + mem.get("Cached", 0)) / 1024, 1)
        used = round(total - free, 1)
        return {"total_mb": total, "used_mb": used, "free_mb": free}
    except:
        return {"total_mb": 512, "used_mb": 0, "free_mb": 512}

def ping_host(host, timeout_sec=1):
    try:
        res = subprocess.run(["ping", "-c", "1", "-W", str(timeout_sec), host],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode == 0:
            for line in res.stdout.split("\n"):
                if "time=" in line:
                    t = line.split("time=")[1].split()[0]
                    return True, float(t)
            return True, 1.0
        return False, None
    except:
        return False, None

def get_wifi_status():
    status = {"connected": False, "ssid": None, "ip": None, "signal": 0}
    try:
        res = subprocess.run(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "device", "wifi"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for line in res.stdout.strip().split("\n"):
            if line.startswith("yes:"):
                parts = line.split(":")
                if len(parts) >= 3:
                    status["connected"] = True
                    status["ssid"] = parts[1]
                    status["signal"] = int(parts[2]) if parts[2].isdigit() else 0
                break
        res_ip = subprocess.run(["ip", "-4", "addr", "show", "wlan0"],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for line in res_ip.stdout.split("\n"):
            line = line.strip()
            if line.startswith("inet "):
                status["ip"] = line.split()[1].split("/")[0]
                break
    except Exception as e:
        pass
    return status

def check_romm():
    try:
        req = urllib.request.Request(f"{ROMM_SERVER}/api/health", headers={"User-Agent": "R36S-Companion/1.0"})
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            return resp.status == 200
    except:
        return False

def get_tailscale_status():
    installed = os.path.exists("/usr/bin/tailscale") or os.path.exists("/usr/sbin/tailscale")
    if not installed:
        return {
            "installed": False,
            "running": False,
            "connected": False,
            "ip": "",
            "magic_dns": "",
            "auth_url": "",
            "peers_count": 0
        }
    try:
        proc = subprocess.run(["tailscale", "status", "--json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=2)
        if proc.returncode == 0 and proc.stdout:
            data = json.loads(proc.stdout)
            backend_state = data.get("BackendState", "Stopped")
            self_node = data.get("Self", {})
            ips = self_node.get("TailscaleIPs", [])
            ts_ip = ips[0] if ips else ""
            dns_name = self_node.get("DNSName", "").rstrip(".")
            auth_url = data.get("AuthURL", "")
            peers = data.get("Peer", {}) or {}
            return {
                "installed": True,
                "running": True,
                "connected": backend_state == "Running",
                "backend_state": backend_state,
                "ip": ts_ip,
                "magic_dns": dns_name,
                "auth_url": auth_url,
                "peers_count": len(peers)
            }
    except Exception:
        pass
    return {
        "installed": True,
        "running": False,
        "connected": False,
        "ip": "",
        "magic_dns": "",
        "auth_url": "",
        "peers_count": 0
    }

def sync_r36s_time():
    # Attempt time sync via SSH or date push
    cur_time = time.strftime("%Y-%m-%d %H:%M:%S")
    cmds = [
        f"ssh -o StrictHostKeyChecking=no -o ConnectTimeout=2 root@{R36S_IP} 'date -s \"{cur_time}\"'",
        f"ssh -o StrictHostKeyChecking=no -o ConnectTimeout=2 ark@{R36S_IP} 'sudo date -s \"{cur_time}\"'"
    ]
    for cmd in cmds:
        res = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if res.returncode == 0:
            return True, "Synced time to R36S via SSH"
    return False, "Could not contact R36S SSH (device offline or keys pending)"

class CompanionHandler(BaseHTTPRequestHandler):
    def _send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, filepath, content_type="text/html; charset=utf-8"):
        if not os.path.isfile(filepath):
            self.send_error(404, "File not found")
            return
        with open(filepath, "rb") as f:
            content = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self._send_file(os.path.join(BASE_DIR, "index.html"))
        elif path == "/api/status":
            r36s_online, r36s_lat = ping_host(R36S_IP, timeout_sec=1)
            internet_ok, inet_lat = ping_host("1.1.1.1", timeout_sec=1)
            romm_ok = check_romm()
            wifi = get_wifi_status()
            ram = get_ram_info()
            temp = get_cpu_temp()
            uptime_sec = 0
            try:
                with open("/proc/uptime", "r") as f:
                    uptime_sec = int(float(f.read().split()[0]))
            except:
                pass

            data = {
                "pi": {
                    "hostname": socket.gethostname(),
                    "cpu_temp_c": temp,
                    "ram": ram,
                    "uptime_sec": uptime_sec,
                    "internet": internet_ok,
                    "internet_latency_ms": inet_lat
                },
                "r36s": {
                    "ip": R36S_IP,
                    "online": r36s_online,
                    "latency_ms": r36s_lat
                },
                "wifi": wifi,
                "tailscale": get_tailscale_status(),
                "romm": {
                    "url": ROMM_SERVER,
                    "reachable": romm_ok
                }
            }
            self._send_json(data)

        elif path == "/api/tailscale/status":
            self._send_json(get_tailscale_status())

        elif path == "/api/wifi/scan":
            networks = []
            try:
                res = subprocess.run(["nmcli", "-t", "-f", "SSID,BSSID,SIGNAL,SECURITY", "device", "wifi", "list", "--rescan", "yes"],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                seen = set()
                for line in res.stdout.strip().split("\n"):
                    if not line:
                        continue
                    parts = line.split(":")
                    if len(parts) >= 4:
                        ssid = parts[0]
                        if ssid and ssid not in seen:
                            seen.add(ssid)
                            networks.append({
                                "ssid": ssid,
                                "signal": int(parts[2]) if parts[2].isdigit() else 0,
                                "security": parts[3]
                            })
            except Exception as e:
                pass
            self._send_json({"networks": networks})

        elif path == "/api/romm/search":
            query = urllib.parse.parse_qs(parsed.query).get("q", [""])[0]
            if not query:
                self._send_json({"results": []})
                return
            try:
                search_url = f"{ROMM_SERVER}/api/roms?search={urllib.parse.quote(query)}"
                req = urllib.request.Request(search_url, headers={"User-Agent": "R36S-Companion/1.0"})
                with urllib.request.urlopen(req, timeout=3) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    self._send_json(data)
            except Exception as e:
                self._send_json({"error": str(e), "results": []})
        else:
            self.send_error(404, "Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", 0))

        if path == "/api/wifi/connect":
            raw_data = self.rfile.read(length)
            try:
                data = json.loads(raw_data.decode("utf-8"))
                ssid = data.get("ssid")
                password = data.get("password")
                if not ssid:
                    self._send_json({"success": False, "error": "SSID required"}, 400)
                    return
                cmd = ["nmcli", "device", "wifi", "connect", ssid]
                if password:
                    cmd.extend(["password", password])
                res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if res.returncode == 0:
                    self._send_json({"success": True, "message": f"Connected to {ssid}"})
                else:
                    self._send_json({"success": False, "error": res.stderr.strip() or res.stdout.strip()})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, 500)

        elif path == "/api/screen/page":
            raw_data = self.rfile.read(length)
            try:
                data = json.loads(raw_data.decode("utf-8")) if raw_data else {}
                page = data.get("page", 0)
                with open("/tmp/hud_page", "w") as f:
                    f.write(str(page))
                self._send_json({"success": True, "page": page})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, 500)
        elif path == "/api/screen/toggle":
            raw_data = self.rfile.read(length)
            try:
                data = json.loads(raw_data.decode("utf-8")) if raw_data else {}
                action = data.get("action", "status")
                res = subprocess.run(["/usr/local/bin/r36s-screen.sh", action], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                self._send_json({"success": res.returncode == 0, "output": res.stdout.strip() or res.stderr.strip()})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, 500)
        elif path == "/api/time/sync":
            success, msg = sync_r36s_time()
            self._send_json({"success": success, "message": msg})

        elif path == "/api/tailscale/up":
            raw_data = self.rfile.read(length)
            try:
                # Initiate background login process if not connected
                cmd = ["tailscale", "up", "--reset", "--accept-routes=true", "--timeout=5s"]
                res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                st = get_tailscale_status()
                # Check for auth url in output
                out = (res.stderr + " " + res.stdout).strip()
                auth_url = ""
                for token in out.split():
                    if "tailscale.com" in token and ("https://" in token or "http://" in token):
                        auth_url = token.strip()
                        break
                if auth_url:
                    st["auth_url"] = auth_url
                self._send_json({"success": True, "status": st, "raw": out})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, 500)

        elif path == "/api/tailscale/down":
            try:
                res = subprocess.run(["tailscale", "down"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                self._send_json({"success": True, "message": "Tailscale disconnected"})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, 500)

        elif path == "/api/wifi/hotspot":
            raw_data = self.rfile.read(length)
            try:
                data = json.loads(raw_data.decode("utf-8")) if raw_data else {}
                action = data.get("action", "toggle")
                # Manage hotspot via nmcli
                if action == "start":
                    cmd = "nmcli device wifi hotspot ifname wlan0 ssid R36S-Companion password r36scompanion"
                else:
                    cmd = "nmcli connection down Hotspot || nmcli connection down R36S-Companion"
                res = subprocess.run(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                self._send_json({"success": res.returncode == 0, "output": res.stdout.strip() or res.stderr.strip()})
            except Exception as e:
                self._send_json({"success": False, "error": str(e)}, 500)

        elif path == "/api/rom/upload":
            # Simple multipart file ingest
            ctype = self.headers.get("Content-Type", "")
            if not ctype.startswith("multipart/form-data"):
                self._send_json({"success": False, "error": "Invalid Content-Type"}, 400)
                return
            boundary = ctype.split("boundary=")[1].encode()
            raw_body = self.rfile.read(length)
            parts = raw_body.split(b"--" + boundary)
            saved_files = []
            for part in parts:
                if b"filename=" in part:
                    header, filedata = part.split(b"\r\n\r\n", 1)
                    filedata = filedata.rstrip(b"\r\n")
                    h_str = header.decode("latin1", errors="ignore")
                    fname = h_str.split('filename="')[1].split('"')[0]
                    if fname:
                        # Auto-detect folder by extension
                        ext = os.path.splitext(fname)[1].lower().strip(".")
                        target_sub = ext
                        if ext in ["smc", "sfc"]: target_sub = "snes"
                        elif ext in ["nes"]: target_sub = "nes"
                        elif ext in ["gba"]: target_sub = "gba"
                        elif ext in ["gbc"]: target_sub = "gbc"
                        elif ext in ["gb"]: target_sub = "gb"
                        elif ext in ["md", "gen", "bin"]: target_sub = "genesis"
                        elif ext in ["nds"]: target_sub = "nds"
                        elif ext in ["n64", "z64"]: target_sub = "n64"
                        elif ext in ["chd", "iso", "pbp"]: target_sub = "psx"

                        target_dir = os.path.join(UPLOAD_DIR, target_sub)
                        os.makedirs(target_dir, exist_ok=True)
                        fpath = os.path.join(target_dir, fname)
                        with open(fpath, "wb") as out_f:
                            out_f.write(filedata)
                        saved_files.append({"filename": fname, "system": target_sub, "size": len(filedata)})

                        # Push to R36S if reachable
                        try:
                            subprocess.Popen(f"scp -o StrictHostKeyChecking=no '{fpath}' ark@{R36S_IP}:/roms/{target_sub}/ 2>/dev/null || true", shell=True)
                        except:
                            pass

            self._send_json({"success": True, "files": saved_files})
        else:
            self.send_error(404, "Not Found")

if __name__ == "__main__":
    print(f"Starting R36S Companion OS Web Portal on port {PORT}...")
    server = ThreadedHTTPServer((HOST, PORT), CompanionHandler)
    server.serve_forever()

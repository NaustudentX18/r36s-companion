#!/usr/bin/env bash
# ==============================================================================
# R36S Companion OS - Automated Provisioning Script
# Target: Raspberry Pi Zero 2 W / Raspberry Pi OS (Debian Bookworm/Trixie)
# ==============================================================================

set -euo pipefail

COLOR_RESET="\033[0m"
COLOR_GREEN="\033[1;32m"
COLOR_CYAN="\033[1;36m"
COLOR_YELLOW="\033[1;33m"
COLOR_RED="\033[1;31m"

log_info() {
    echo -e "${COLOR_CYAN}[INFO]${COLOR_RESET} $1"
}

log_success() {
    echo -e "${COLOR_GREEN}[SUCCESS]${COLOR_RESET} $1"
}

log_warn() {
    echo -e "${COLOR_YELLOW}[WARN]${COLOR_RESET} $1"
}

log_error() {
    echo -e "${COLOR_RED}[ERROR]${COLOR_RESET} $1" >&2
}

if [[ $EUID -ne 0 ]]; then
   log_error "This script must be run as root (use sudo)."
   exit 1
fi

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
log_info "Deploying R36S Companion OS from ${BASE_DIR}..."

# 1. System packages
log_info "Installing dependencies..."
apt-get update -y
apt-get install -y --no-install-recommends \
    dnsmasq \
    iptables \
    network-manager \
    python3 \
    python3-pip \
    python3-pil \
    python3-numpy \
    python3-qrcode \
    sshpass \
    curl \
    git

# 1b. Install Tailscale for Remote Home Mesh Access
log_info "Installing Tailscale..."
if ! command -v tailscale >/dev/null 2>&1; then
    curl -fsSL https://tailscale.com/install.sh | sh || log_warn "Tailscale install script skipped; can be installed manually."
fi

# 2. Kernel overlay configuration in /boot/firmware/config.txt
CONFIG_TXT="/boot/firmware/config.txt"
if [[ ! -f "$CONFIG_TXT" && -f "/boot/config.txt" ]]; then
    CONFIG_TXT="/boot/config.txt"
fi

log_info "Configuring kernel device tree parameters in ${CONFIG_TXT}..."
if ! grep -q "dtoverlay=dwc2" "$CONFIG_TXT"; then
    echo "dtoverlay=dwc2" >> "$CONFIG_TXT"
fi

if ! grep -q "fbtft" "$CONFIG_TXT"; then
    cat >> "$CONFIG_TXT" << 'EOF'
# SHCHV 2.4 inch SPI TFT Display & Touchscreen
dtoverlay=fbtft,spi0-0,ili9341,bgr,rotate=270,speed=32000000,fps=30,dc_pin=24,reset_pin=25
dtoverlay=ads7846,cs=1,penirq=22,speed=2000000,swapxy=0
EOF
fi

# 3. Kernel module loading for dwc2 and libcomposite
MODULES_FILE="/etc/modules"
for mod in dwc2 libcomposite; do
    if ! grep -q "^${mod}" "$MODULES_FILE" 2>/dev/null; then
        echo "$mod" >> "$MODULES_FILE"
    fi
done

# 4. Copy overlays
if [[ -f "${BASE_DIR}/overlays/tft9341.dtbo" ]]; then
    OVERLAY_DIR="/boot/firmware/overlays"
    [[ ! -d "$OVERLAY_DIR" ]] && OVERLAY_DIR="/boot/overlays"
    cp -v "${BASE_DIR}/overlays/tft9341.dtbo" "${OVERLAY_DIR}/"
fi

# 5. Network configuration
log_info "Deploying network routing configurations..."
cp -v "${BASE_DIR}/config/dnsmasq-r36s.conf" /etc/dnsmasq.d/
cp -v "${BASE_DIR}/config/99-r36s-sysctl.conf" /etc/sysctl.d/
cp -v "${BASE_DIR}/config/99-unmanage-usb0.conf" /etc/NetworkManager/conf.d/
sysctl --system >/dev/null 2>&1 || true

# 6. Service binary installation
log_info "Installing runtime binaries to /usr/local/bin..."
install -m 0755 "${BASE_DIR}/scripts/r36s-usb-gadget.sh" /usr/local/bin/
install -m 0755 "${BASE_DIR}/scripts/r36s-nat.sh" /usr/local/bin/
install -m 0755 "${BASE_DIR}/scripts/r36s-wifi-watchdog.sh" /usr/local/bin/
install -m 0755 "${BASE_DIR}/scripts/r36s-time-watchdog.sh" /usr/local/bin/
install -m 0755 "${BASE_DIR}/scripts/r36s-screen.sh" /usr/local/bin/

# 7. Companion portal app installation
log_info "Deploying web portal & display HUD to /opt/r36s-companion..."
mkdir -p /opt/r36s-companion/uploads /opt/r36s-companion/backups
cp -v "${BASE_DIR}/src/app.py" /opt/r36s-companion/
cp -v "${BASE_DIR}/src/index.html" /opt/r36s-companion/
cp -v "${BASE_DIR}/src/hud.py" /opt/r36s-companion/
chmod +x /opt/r36s-companion/app.py /opt/r36s-companion/hud.py

# 8. Systemd unit registration
log_info "Registering and enabling systemd units..."
cp -v "${BASE_DIR}/systemd/"*.service /etc/systemd/system/
systemctl daemon-reload

SERVICES=(
    r36s-usb-gadget.service
    r36s-nat.service
    r36s-wifi-watchdog.service
    r36s-time-watchdog.service
    r36s-companion-web.service
    r36s-hud.service
    dnsmasq.service
)

for svc in "${SERVICES[@]}"; do
    systemctl enable "$svc" 2>/dev/null || true
done

log_success "R36S Companion OS installed successfully!"
log_info "Reboot the Raspberry Pi to initialize OTG USB gadgets and SPI display."

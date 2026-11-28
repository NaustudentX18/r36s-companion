#!/usr/bin/env bash
# ==============================================================================
# Deploy R36S Companion to M5Stack CardputerZero (FogoZero)
# Target IP: 192.168.4.11 (or argument)
# SSH User: fogo / 5253
# ==============================================================================
set -euo pipefail

TARGET_HOST="${1:-192.168.4.11}"
TARGET_USER="fogo"
TARGET_PASS="5253"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEB_FILE="${SCRIPT_DIR}/dist/r36s-companion_1.1.0-m5stack1_arm64.deb"

echo "=========================================================="
echo "  Deploying R36S Companion to FogoZero (${TARGET_HOST})   "
echo "=========================================================="

if [[ ! -f "$DEB_FILE" ]]; then
    echo "Error: Debian package not found at ${DEB_FILE}" >&2
    exit 1
fi

echo "[1/4] Probing FogoZero connectivity at ${TARGET_HOST}..."
if ! ping -c 1 -W 2 "$TARGET_HOST" >/dev/null 2>&1; then
    echo "Target ${TARGET_HOST} is currently offline."
    echo "Please turn on your CardputerZero (check physical power slider switch on device)."
    echo "Waiting for device to connect to Wi-Fi..."
    while ! ping -c 1 -W 1 "$TARGET_HOST" >/dev/null 2>&1; do
        sleep 2
        printf "."
    done
    echo ""
    echo "FogoZero is ONLINE!"
fi

echo "[2/4] Uploading .deb package to FogoZero..."
sshpass -p "$TARGET_PASS" scp -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    "$DEB_FILE" "${TARGET_USER}@${TARGET_HOST}:/tmp/r36s-companion.deb"

echo "[3/4] Installing package onto FogoZero and configuring dependencies..."
sshpass -p "$TARGET_PASS" ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
    "${TARGET_USER}@${TARGET_HOST}" << 'EOF'
echo 5253 | sudo -S dpkg -i /tmp/r36s-companion.deb || echo 5253 | sudo -S apt-get install -fy
echo 5253 | sudo -S chmod +x /usr/share/APPLaunch/bin/r36s-companion
echo 5253 | sudo -S systemctl restart APPLaunch.service
echo "APPLaunch restarted. Verifying desktop entry registration:"
ls -la /usr/share/APPLaunch/applications/r36s-companion.desktop
ls -la /usr/share/APPLaunch/bin/r36s-companion
ls -la /usr/share/APPLaunch/share/images/r36s-companion.png
EOF

echo "[4/4] Deployment SUCCESSFUL!"
echo "The R36S Companion app is now installed and active in APPLaunch on FogoZero."
echo "You can navigate to it in APPLaunch to start the 320x170 Cyber-HUD."

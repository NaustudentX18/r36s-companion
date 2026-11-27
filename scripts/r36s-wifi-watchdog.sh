#!/bin/bash
# If not connected to any Wi-Fi within 45s of boot, spin up R36S-Companion hotspot
sleep 30

while true; do
    # Check if wlan0 has an IP address
    WLAN_IP=$(ip -4 addr show wlan0 2>/dev/null | grep -oP '(?<=inet\s)\d+(\.\d+){3}')
    if [ -z "$WLAN_IP" ]; then
        # Check if hotspot is already active
        HOTSPOT_ACTIVE=$(nmcli -t -f TYPE,STATE dev 2>/dev/null | grep -E 'wifi:connected \(local only\)|wifi:connected')
        if [ -z "$HOTSPOT_ACTIVE" ]; then
            echo "No Wi-Fi WAN connection found. Activating R36S-Companion Hotspot..."
            nmcli device wifi hotspot ifname wlan0 ssid R36S-Companion password r36scompanion 2>/dev/null || true
        fi
    fi
    sleep 30
done

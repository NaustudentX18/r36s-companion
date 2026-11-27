#!/bin/bash
CONFIG="/boot/firmware/config.txt"
[ ! -f "$CONFIG" ] && CONFIG="/boot/config.txt"

ACTION="$1"
case "$ACTION" in
    enable)
        echo "Enabling 2.4\" TFT SPI Screen and Touch overlays..."
        sed -i '/dtoverlay=fbtft/d' "$CONFIG"
        sed -i '/dtoverlay=ads7846/d' "$CONFIG"
        sed -i '/dtparam=spi=on/d' "$CONFIG"
        cat <<'CFG' >> "$CONFIG"
# --- SHCHV 2.4 Inch SPI TFT Display & Touch ---
dtparam=spi=on
dtoverlay=fbtft,spi0-0,ili9341,bgr,rotate=270,speed=32000000,fps=30,dc_pin=24,reset_pin=25
dtoverlay=ads7846,cs=1,penirq=22,speed=2000000,swapxy=0
CFG
        echo "Screen enabled in $CONFIG. Reboot required to apply kernel hardware overlay."
        ;;
    disable)
        echo "Disabling 2.4\" TFT SPI Screen overlays..."
        sed -i '/dtoverlay=fbtft/d' "$CONFIG"
        sed -i '/dtoverlay=ads7846/d' "$CONFIG"
        sed -i '/# --- SHCHV 2.4 Inch/d' "$CONFIG"
        echo "Screen disabled in $CONFIG."
        ;;
    status)
        echo "=== Screen Overlay Status in $CONFIG ==="
        grep -E "spi=on|fbtft|ads7846|tft9341" "$CONFIG" || echo "Screen is currently disabled."
        ;;
    *)
        echo "Usage: $0 {enable|disable|status}"
        exit 1
        ;;
esac

#!/usr/bin/env bash
set -euo pipefail

# 1. Install app source and assets
mkdir -p "$STAGE$APP_INSTALL_DIR"
cp -a src "$STAGE$APP_INSTALL_DIR/"
cp -a assets "$STAGE$APP_INSTALL_DIR/"
cp -a scripts "$STAGE$APP_INSTALL_DIR/"
cp -a config "$STAGE$APP_INSTALL_DIR/"

# 2. Install launcher binary wrapper
mkdir -p "$STAGE$INSTALL_PREFIX/bin"
cat > "$STAGE$INSTALL_PREFIX/bin/r36s-companion" << 'EOF'
#!/bin/sh
# Framebuffer discovery for CardputerZero ST7789v3
FB_NUM=$(grep -i "st7789v" /proc/fb 2>/dev/null | awk '{print $1}')
if [ -n "$FB_NUM" ]; then
    export LV_LINUX_FBDEV_DEVICE="/dev/fb$FB_NUM"
elif [ -e "/dev/fb1" ]; then
    export LV_LINUX_FBDEV_DEVICE="/dev/fb1"
else
    export LV_LINUX_FBDEV_DEVICE="/dev/fb0"
fi

exec python3 /usr/share/APPLaunch/apps/r36s-companion/src/r36s_companion_ui.py "$@"
EOF
chmod 0755 "$STAGE$INSTALL_PREFIX/bin/r36s-companion"

# 3. Install icon into APPLaunch images
mkdir -p "$STAGE$INSTALL_PREFIX/share/images"
if [[ -f packaging/icon.png ]]; then
    cp -v packaging/icon.png "$STAGE$INSTALL_PREFIX/share/images/r36s-companion.png"
elif [[ -f assets/r36s-companion.png ]]; then
    cp -v assets/r36s-companion.png "$STAGE$INSTALL_PREFIX/share/images/r36s-companion.png"
fi

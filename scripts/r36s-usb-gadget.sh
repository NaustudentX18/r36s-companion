#!/bin/bash
set -e

# Load modules
modprobe dwc2 2>/dev/null || true
modprobe libcomposite 2>/dev/null || true

# ConfigFS gadget setup
GADGET_DIR="/sys/kernel/config/usb_gadget/r36s"
if [ ! -d "$GADGET_DIR" ]; then
    mkdir -p "$GADGET_DIR"
    cd "$GADGET_DIR"

    # USB Vendor & Product IDs (Linux Foundation Multifunction Composite)
    echo 0x1d6b > idVendor
    echo 0x0104 > idProduct
    echo 0x0100 > bcdDevice
    echo 0x0200 > bcdUSB

    # Strings
    mkdir -p strings/0x409
    echo "R36S-COMPANION-01" > strings/0x409/serialnumber
    echo "Antigravity / OhMyPi" > strings/0x409/manufacturer
    echo "R36S Smart Companion Dongle" > strings/0x409/product

    # Configuration c.1
    mkdir -p configs/c.1/strings/0x409
    echo "CDC-ECM + ACM Serial" > configs/c.1/strings/0x409/configuration
    echo 250 > configs/c.1/MaxPower

    # CDC-ECM Ethernet Function
    mkdir -p functions/ecm.usb0
    echo "48:6f:73:74:36:01" > functions/ecm.usb0/host_addr
    echo "42:61:64:67:65:01" > functions/ecm.usb0/dev_addr
    ln -s functions/ecm.usb0 configs/c.1/

    # ACM Serial Function (Console)
    mkdir -p functions/acm.usb0
    ln -s functions/acm.usb0 configs/c.1/

    # Bind to UDC
    UDC_NAME=$(ls /sys/class/udc | head -n 1)
    if [ -n "$UDC_NAME" ]; then
        echo "$UDC_NAME" > UDC
        echo "Gadget bound to UDC: $UDC_NAME"
    else
        echo "Warning: No UDC available yet"
    fi
fi

# Configure usb0 interface
sleep 1
ip link set usb0 up 2>/dev/null || true
ip addr add 192.168.7.1/24 dev usb0 2>/dev/null || ip addr replace 192.168.7.1/24 dev usb0 2>/dev/null || true

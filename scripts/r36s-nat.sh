#!/bin/bash
# ==============================================================================
# R36S Companion OS - NAT & Packet Forwarding Engine
# Handles IPv4 packet routing across USB, Wi-Fi, and Tailscale interfaces
# ==============================================================================

set -e

# Enable kernel IPv4 transit
sysctl -w net.ipv4.ip_forward=1 >/dev/null 2>&1

# 1. Standard Wi-Fi (wlan0) Masquerade & Forwarding
iptables -t nat -C POSTROUTING -o wlan0 -j MASQUERADE 2>/dev/null || iptables -t nat -A POSTROUTING -o wlan0 -j MASQUERADE
iptables -C FORWARD -i usb0 -o wlan0 -j ACCEPT 2>/dev/null || iptables -A FORWARD -i usb0 -o wlan0 -j ACCEPT
iptables -C FORWARD -i wlan0 -o usb0 -m state --state RELATED,ESTABLISHED -j ACCEPT 2>/dev/null || iptables -A FORWARD -i wlan0 -o usb0 -m state --state RELATED,ESTABLISHED -j ACCEPT

# 2. Tailscale Mesh (tailscale0) Remote Forwarding
# Allows R36S to reach home server (RomM, NAS, PCs) from anywhere in the world
if ip link show tailscale0 >/dev/null 2>&1; then
    iptables -t nat -C POSTROUTING -o tailscale0 -j MASQUERADE 2>/dev/null || iptables -t nat -A POSTROUTING -o tailscale0 -j MASQUERADE
    iptables -C FORWARD -i usb0 -o tailscale0 -j ACCEPT 2>/dev/null || iptables -A FORWARD -i usb0 -o tailscale0 -j ACCEPT
    iptables -C FORWARD -i tailscale0 -o usb0 -m state --state RELATED,ESTABLISHED -j ACCEPT 2>/dev/null || iptables -A FORWARD -i tailscale0 -o usb0 -m state --state RELATED,ESTABLISHED -j ACCEPT
fi

# 3. TCP Maximum Segment Size (MSS) Clamping
# Prevents packet fragmentation deadlocks over the USB OTG CDC-ECM interface
iptables -C FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu 2>/dev/null || iptables -A FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu

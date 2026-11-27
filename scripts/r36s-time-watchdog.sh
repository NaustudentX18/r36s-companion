#!/bin/bash
# Automatically sync date to R36S when detected
R36S_IP="192.168.7.2"
LAST_STATE="offline"

while true; do
    if ping -c 1 -W 1 "$R36S_IP" >/dev/null 2>&1; then
        if [ "$LAST_STATE" = "offline" ]; then
            # R36S just booted or connected! Sync date
            sleep 2
            CURRENT_TIME=$(date -u +"%Y-%m-%d %H:%M:%S")
            ssh -o StrictHostKeyChecking=no -o ConnectTimeout=2 root@"$R36S_IP" "date -s '$CURRENT_TIME'" 2>/dev/null || \
            ssh -o StrictHostKeyChecking=no -o ConnectTimeout=2 ark@"$R36S_IP" "sudo date -s '$CURRENT_TIME'" 2>/dev/null || true
            LAST_STATE="online"
        fi
    else
        LAST_STATE="offline"
    fi
    sleep 10
done

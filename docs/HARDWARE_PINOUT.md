# Hardware Wiring & Pinout Guide

This guide details the physical connection between the **Raspberry Pi Zero 2 W** and the **SHCHV 2.4-inch SPI TFT Touch Screen** (ILI9341 display controller + XPT2046 touch controller).

---

## 40-Pin GPIO Header Mapping

| Pin # | Pi Pin Name | Display Board Label | Function Description |
|:---:|:---|:---|:---|
| **01** | `3.3V Power` | `VCC` | Logic 3.3V supply |
| **02** | `5.0V Power` | `LED+ / BL` | Backlight LED anode power |
| **06** | `GND` | `GND` | Ground reference |
| **19** | `GPIO 10 (MOSI)` | `SDI / MOSI` | SPI Master-Out Slave-In |
| **21** | `GPIO 09 (MISO)` | `SDO / MISO` | SPI Master-In Slave-Out (Touch) |
| **23** | `GPIO 11 (SCLK)` | `SCK / CLK` | SPI Serial Clock |
| **24** | `GPIO 08 (CE0)` | `LCD_CS` | ILI9341 Display Chip Select |
| **26** | `GPIO 07 (CE1)` | `TP_CS` | XPT2046 Touch Controller Chip Select |
| **18** | `GPIO 24` | `LCD_DC / RS` | Command / Data selection |
| **22** | `GPIO 25` | `LCD_RST` | Display hardware reset line |
| **15** | `GPIO 22` | `TP_IRQ` | Touch controller pen interrupt |

---

## Kernel Device Tree Overlay Configuration

The companion operating system loads these devices natively at boot via `/boot/firmware/config.txt`:

```ini
# SPI Display Driver (ILI9341 via fbtft)
dtoverlay=fbtft,spi0-0,ili9341,bgr,rotate=270,speed=32000000,fps=30,dc_pin=24,reset_pin=25

# Resistive Touch Driver (ADS7846/XPT2046)
dtoverlay=ads7846,cs=1,penirq=22,speed=2000000,swapxy=0
```

- **Bus Speed**: Display SPI bus clocked at 32 MHz for 30 FPS video refresh with zero tearing.
- **Rotation**: `270` degrees matches the landscape orientation of the handheld console.

---

## Power Consumption Benchmarks

| State | Current Draw @ 5V | Power Consumption |
|---|---|---|
| Idle (Screen On, Wi-Fi Associated) | ~160 mA | ~0.80 W |
| Heavy Routing (Game Download over Wi-Fi) | ~230 mA | ~1.15 W |
| Full Telemetry Refresh (30 FPS Framebuffer Write) | ~250 mA | ~1.25 W |

*Note: The R36S OTG USB port supplies up to 500 mA @ 5V (2.5W), providing more than 50% safety headroom during peak utilization.*

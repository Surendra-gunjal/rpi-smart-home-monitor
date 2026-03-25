# 🏠 Smart Home Monitor — Raspberry Pi

A real-time temperature & humidity monitor with automatic relay control (fan/AC), CSV data logging, and a live web dashboard — all running on a Raspberry Pi.

![Python](https://img.shields.io/badge/Python-3.8%2B-blue?logo=python)
![Platform](https://img.shields.io/badge/Platform-Raspberry%20Pi-red?logo=raspberry-pi)
![License](https://img.shields.io/badge/License-MIT-green)

---

## ✨ Features

- 📡 **DHT22 sensor** — reads temperature (°C) and humidity (%)
- 🔁 **Automatic relay control** — turns a fan or AC on/off based on temperature thresholds
- 💡 **Status LED** — visual indicator when relay is active
- 📊 **CSV logging** — every reading saved to `data/sensor_log.csv`
- 🌐 **Live web dashboard** — auto-refreshes every 5 seconds at `http://<pi-ip>:8080`
- 🔌 **JSON API** — GET `/api` returns the latest reading as JSON
- 🖥️ **Simulation mode** — runs on any machine without GPIO hardware for development

---

## 🛒 Hardware Required

| Component | Qty |
|-----------|-----|
| Raspberry Pi (any model with GPIO) | 1 |
| DHT22 temperature/humidity sensor | 1 |
| 5V single-channel relay module | 1 |
| LED + 220 Ω resistor | 1 |
| 10 kΩ pull-up resistor (for DHT22) | 1 |
| Jumper wires | several |

---

## 🔌 Wiring

```
DHT22 Data  ──[10kΩ pull-up to 3.3V]──► GPIO 4  (BCM)
Relay IN    ────────────────────────────► GPIO 17 (BCM)
LED Anode   ──[220Ω]────────────────────► GPIO 27 (BCM)
All GNDs    ────────────────────────────► GND
DHT22 VCC   ────────────────────────────► 3.3V
Relay VCC   ────────────────────────────► 5V
```

You can change all pin numbers at the top of `src/monitor.py`.

---

## 🚀 Getting Started

### 1. Clone the repo
```bash
git clone https://github.com/<your-username>/rpi-smart-home-monitor.git
cd rpi-smart-home-monitor
```

### 2. Install dependencies
```bash
pip install RPi.GPIO Adafruit_DHT
```

> On a non-Pi machine, skip this step — the script automatically enters **simulation mode**.

### 3. Run
```bash
python3 src/monitor.py
```

### 4. Open the dashboard
Navigate to `http://<raspberry-pi-ip>:8080` in your browser.

---

## ⚙️ Configuration

Edit the constants at the top of `src/monitor.py`:

| Variable | Default | Description |
|----------|---------|-------------|
| `DHT_PIN` | `4` | GPIO pin for DHT22 |
| `RELAY_PIN` | `17` | GPIO pin for relay |
| `LED_PIN` | `27` | GPIO pin for status LED |
| `TEMP_HIGH` | `30.0` | °C — relay turns ON above this |
| `TEMP_LOW` | `26.0` | °C — relay turns OFF below this |
| `READ_INTERVAL` | `5` | Seconds between readings |
| `WEB_PORT` | `8080` | Web dashboard port |

---

## 📁 Project Structure

```
rpi-smart-home-monitor/
├── src/
│   └── monitor.py       # Main application
├── data/
│   └── sensor_log.csv   # Auto-generated log file
├── docs/
│   └── wiring.md        # Detailed wiring guide
├── requirements.txt
└── README.md
```

---

## 📡 API

**GET `/api`** — Returns JSON:
```json
{
  "temperature": 27.4,
  "humidity": 58.2,
  "relay_on": true,
  "timestamp": "2025-03-25 14:32:10"
}
```

---

## 📜 License

MIT — free to use, modify, and share.

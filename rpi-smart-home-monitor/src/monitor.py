#!/usr/bin/env python3
"""
Smart Home Monitor — Raspberry Pi
Reads temperature/humidity (DHT22), controls relay, logs to CSV, serves a live web dashboard.
"""

import time
import csv
import os
import json
import threading
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler

# ── GPIO / sensor libraries (install with: pip install RPi.GPIO Adafruit_DHT)
try:
    import RPi.GPIO as GPIO
    import Adafruit_DHT
    SIMULATION = False
except ImportError:
    # Running on a non-Pi machine for development
    import random
    SIMULATION = True
    print("[WARN] Running in simulation mode (no GPIO/sensor libraries found)")

# ────────────────────────────────────────────────
# CONFIGURATION
# ────────────────────────────────────────────────
DHT_SENSOR   = None if SIMULATION else Adafruit_DHT.DHT22
DHT_PIN      = 4          # GPIO pin for DHT22 data line
RELAY_PIN    = 17         # GPIO pin controlling relay (fan / AC)
LED_PIN      = 27         # Status LED
TEMP_HIGH    = 30.0       # °C — turn relay ON above this
TEMP_LOW     = 26.0       # °C — turn relay OFF below this
LOG_FILE     = "data/sensor_log.csv"
READ_INTERVAL = 5         # seconds between readings
WEB_PORT     = 8080

# ────────────────────────────────────────────────
# SHARED STATE (thread-safe via lock)
# ────────────────────────────────────────────────
state_lock = threading.Lock()
latest = {
    "temperature": None,
    "humidity": None,
    "relay_on": False,
    "timestamp": None,
    "history": []          # last 60 readings
}


# ────────────────────────────────────────────────
# GPIO SETUP
# ────────────────────────────────────────────────
def setup_gpio():
    if SIMULATION:
        return
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    GPIO.setup(RELAY_PIN, GPIO.OUT, initial=GPIO.LOW)
    GPIO.setup(LED_PIN,   GPIO.OUT, initial=GPIO.LOW)


def set_relay(on: bool):
    if not SIMULATION:
        GPIO.output(RELAY_PIN, GPIO.HIGH if on else GPIO.LOW)
        GPIO.output(LED_PIN,   GPIO.HIGH if on else GPIO.LOW)
    with state_lock:
        latest["relay_on"] = on


def cleanup_gpio():
    if not SIMULATION:
        GPIO.cleanup()


# ────────────────────────────────────────────────
# SENSOR READING
# ────────────────────────────────────────────────
def read_sensor():
    if SIMULATION:
        temp = round(20 + random.uniform(0, 15), 1)
        hum  = round(40 + random.uniform(0, 40), 1)
        return temp, hum

    humidity, temperature = Adafruit_DHT.read_retry(DHT_SENSOR, DHT_PIN)
    if humidity is None or temperature is None:
        raise RuntimeError("DHT22 read failed")
    return round(temperature, 1), round(humidity, 1)


# ────────────────────────────────────────────────
# THERMOSTAT LOGIC
# ────────────────────────────────────────────────
def thermostat_control(temp: float):
    with state_lock:
        currently_on = latest["relay_on"]

    if temp >= TEMP_HIGH and not currently_on:
        set_relay(True)
        print(f"[RELAY] ON  — temp {temp}°C ≥ {TEMP_HIGH}°C")
    elif temp <= TEMP_LOW and currently_on:
        set_relay(False)
        print(f"[RELAY] OFF — temp {temp}°C ≤ {TEMP_LOW}°C")


# ────────────────────────────────────────────────
# LOGGING
# ────────────────────────────────────────────────
def ensure_log_file():
    os.makedirs("data", exist_ok=True)
    if not os.path.exists(LOG_FILE):
        with open(LOG_FILE, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "temperature_c", "humidity_pct", "relay_on"])


def log_reading(ts, temp, hum, relay_on):
    with open(LOG_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([ts, temp, hum, int(relay_on)])


# ────────────────────────────────────────────────
# WEB DASHBOARD  (simple built-in HTTP server)
# ────────────────────────────────────────────────
HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta http-equiv="refresh" content="5">
  <title>Smart Home Monitor</title>
  <style>
    body { font-family: monospace; background: #111; color: #e0e0e0; margin: 40px; }
    h1   { color: #00e5ff; letter-spacing: 3px; }
    .card { background: #1e1e1e; border: 1px solid #333; border-radius: 8px;
            padding: 20px 30px; display: inline-block; margin: 10px; min-width: 160px; }
    .val  { font-size: 2.5rem; font-weight: bold; color: #76ff03; }
    .lbl  { font-size: 0.75rem; color: #888; text-transform: uppercase; letter-spacing: 1px; }
    .on   { color: #ff5252; }
    .off  { color: #69f0ae; }
    table { border-collapse: collapse; margin-top: 30px; width: 100%; max-width: 600px; }
    th,td { border: 1px solid #333; padding: 8px 14px; text-align: left; }
    th    { background: #1e1e1e; color: #00e5ff; }
    tr:nth-child(even) { background: #161616; }
  </style>
</head>
<body>
  <h1>🏠 SMART HOME MONITOR</h1>
  <div class="card">
    <div class="lbl">Temperature</div>
    <div class="val">{{TEMP}} °C</div>
  </div>
  <div class="card">
    <div class="lbl">Humidity</div>
    <div class="val">{{HUM}} %</div>
  </div>
  <div class="card">
    <div class="lbl">Relay (Fan/AC)</div>
    <div class="val {{RELAY_CLS}}">{{RELAY}}</div>
  </div>
  <div class="card">
    <div class="lbl">Last Updated</div>
    <div style="font-size:1rem; margin-top:8px;">{{TS}}</div>
  </div>
  <h2 style="margin-top:40px; color:#555;">Recent Readings</h2>
  <table>
    <tr><th>Time</th><th>Temp (°C)</th><th>Humidity (%)</th><th>Relay</th></tr>
    {{ROWS}}
  </table>
  <p style="color:#444; margin-top:30px;">Auto-refreshes every 5 s &nbsp;|&nbsp; <a href="/api" style="color:#00e5ff;">JSON API</a></p>
</body>
</html>"""


class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # silence access logs

    def do_GET(self):
        with state_lock:
            snap = dict(latest)

        if self.path == "/api":
            payload = {
                "temperature": snap["temperature"],
                "humidity": snap["humidity"],
                "relay_on": snap["relay_on"],
                "timestamp": snap["timestamp"]
            }
            body = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
            return

        rows = ""
        for r in reversed(snap["history"][-20:]):
            relay_txt = "ON" if r["relay_on"] else "OFF"
            rows += f"<tr><td>{r['ts']}</td><td>{r['temp']}</td><td>{r['hum']}</td><td>{relay_txt}</td></tr>\n"

        temp_str  = str(snap["temperature"]) if snap["temperature"] else "—"
        hum_str   = str(snap["humidity"])    if snap["humidity"]    else "—"
        relay_str = "ON" if snap["relay_on"] else "OFF"
        relay_cls = "on" if snap["relay_on"] else "off"
        ts_str    = snap["timestamp"] or "—"

        html = (HTML_TEMPLATE
                .replace("{{TEMP}}", temp_str)
                .replace("{{HUM}}", hum_str)
                .replace("{{RELAY}}", relay_str)
                .replace("{{RELAY_CLS}}", relay_cls)
                .replace("{{TS}}", ts_str)
                .replace("{{ROWS}}", rows))

        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(html.encode())


def start_web_server():
    server = HTTPServer(("0.0.0.0", WEB_PORT), DashboardHandler)
    print(f"[WEB] Dashboard → http://localhost:{WEB_PORT}")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()


# ────────────────────────────────────────────────
# MAIN LOOP
# ────────────────────────────────────────────────
def main():
    print("=" * 50)
    print("  Smart Home Monitor — Raspberry Pi")
    print("=" * 50)
    setup_gpio()
    ensure_log_file()
    start_web_server()

    try:
        while True:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            try:
                temp, hum = read_sensor()
                print(f"[{ts}] Temp: {temp}°C  Hum: {hum}%")
                thermostat_control(temp)

                with state_lock:
                    latest["temperature"] = temp
                    latest["humidity"]    = hum
                    latest["timestamp"]   = ts
                    latest["history"].append({
                        "ts": ts, "temp": temp, "hum": hum,
                        "relay_on": latest["relay_on"]
                    })
                    if len(latest["history"]) > 60:
                        latest["history"].pop(0)

                log_reading(ts, temp, hum, latest["relay_on"])

            except Exception as e:
                print(f"[ERROR] {e}")

            time.sleep(READ_INTERVAL)

    except KeyboardInterrupt:
        print("\n[EXIT] Shutting down…")
    finally:
        set_relay(False)
        cleanup_gpio()


if __name__ == "__main__":
    main()

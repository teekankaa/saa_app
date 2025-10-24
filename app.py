from flask import Flask, render_template, Response
import sqlite3
import requests
import matplotlib.pyplot as plt
import io
import base64
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime

app = Flask(__name__)

DB_FILE = "saa.db"
API_KEY = "beecccad8c3ee334e9182304fe59313e"  # <-- Lisää oma avain tähän
CITY = "Helsinki"
URL = f"https://api.openweathermap.org/data/2.5/weather?q={CITY}&appid={API_KEY}&units=metric&lang=fi"

# --- Tietokannan alustaminen ---
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            city TEXT,
            temp REAL,
            description TEXT
        )
    """)
    conn.commit()
    conn.close()

# --- Hae sään API:sta ja tallenna ---
def fetch_weather():
    try:
        r = requests.get(URL)
        data = r.json()
        temp = data["main"]["temp"]
        desc = data["weather"][0]["description"]

        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        c.execute("INSERT INTO readings (timestamp, city, temp, description) VALUES (?, ?, ?, ?)",
                  (datetime.now().strftime("%Y-%m-%d %H:%M"), CITY, temp, desc))
        conn.commit()
        conn.close()

        print(f"[{datetime.now()}] Tieto tallennettu: {temp}°C, {desc}")
    except Exception as e:
        print("Virhe haussa:", e)

# --- Luo kuvaaja ---
def generate_plot():
    conn = sqlite3.connect(DB_FILE)
    df = conn.execute("SELECT timestamp, temp FROM readings ORDER BY timestamp").fetchall()
    conn.close()

    if not df:
        return None

    times, temps = zip(*df)
    plt.figure(figsize=(6, 3))
    plt.plot(times, temps, marker='o')
    plt.xticks(rotation=45, ha="right")
    plt.title("Helsingin lämpötila")
    plt.ylabel("°C")
    plt.tight_layout()

    buf = io.BytesIO()
    plt.savefig(buf, format="png")
    buf.seek(0)
    img_data = base64.b64encode(buf.read()).decode("utf-8")
    buf.close()
    plt.close()
    return img_data

# --- Flask-reitti pääsivulle ---
@app.route("/")
def index():
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    latest = cur.execute("SELECT * FROM readings ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()

    if latest:
        _, ts, city, temp, desc = latest
    else:
        ts, city, temp, desc = ("-", CITY, "-", "-")

    img_data = generate_plot()
    return render_template("index.html", timestamp=ts, city=city, temp=temp, desc=desc, plot=img_data)

# --- Aikataulutettu tehtävä ---
scheduler = BackgroundScheduler()
scheduler.add_job(fetch_weather, "interval", minutes=15)
scheduler.start()

if __name__ == "__main__":
    init_db()
    fetch_weather()  # hae heti kerran
    app.run(host="0.0.0.0", port=5000, debug=True)

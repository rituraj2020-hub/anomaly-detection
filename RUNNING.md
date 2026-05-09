# 🚀 How to Run — AnomalyGuard

Step-by-step instructions to set up and run the anomaly detection dashboard locally.

---

## Prerequisites

Make sure you have the following installed before starting:

| Requirement | Version | Check Command |
|---|---|---|
| Python | 3.8 or higher | `python3 --version` |
| pip | Latest | `pip3 --version` |
| A modern browser | Chrome / Firefox / Safari | — |

---

## Step 1 — Clone or Download the Project

If you have the ZIP file, extract it. If you're cloning:

```bash
git clone https://github.com/your-username/anomaly-detection.git
cd anomaly-detection
```

---

## Step 2 — Create a Virtual Environment (Recommended)

A virtual environment keeps project dependencies isolated from your system Python.

```bash
# Create the virtual environment
python3 -m venv .venv

# Activate it
# On macOS / Linux:
source .venv/bin/activate

# On Windows:
.venv\Scripts\activate
```

> You should see `(.venv)` appear at the start of your terminal prompt.

---

## Step 3 — Install Dependencies

```bash
pip3 install -r requirements.txt
```

This installs the following packages:

| Package | Purpose |
|---|---|
| `flask` | Web server framework |
| `flask-socketio` | WebSocket support for real-time updates |
| `simple-websocket` | WebSocket transport layer |
| `scikit-learn` | Isolation Forest ML model |
| `numpy` | Z-score calculations and array operations |
| `pandas` | Data handling utilities |
| `openpyxl` | Excel export support |
| `joblib` | ML model serialization |

---

## Step 4 — Run the Server

```bash
python3 app.py
```

You will see output like this:

```
============================================================
  🛡️  E-Commerce Anomaly Detection System
  📊 Dashboard: http://localhost:5001
  🤖 ML Engine: Isolation Forest + Z-Score Analysis
  🌍 Region Analytics: 30-Day Daily Drill-Down
  📋 Mode: Static 30-Day Dataset (~3000 orders)
============================================================

  ⏳ Generating 30-day order dataset (~3000 orders)...
  ✅ Dataset ready: 3240 orders across 30 days, 47 anomalies detected (1.23s)
```

> **Note:** The server generates ~3,000 orders and runs ML detection at startup. This takes 1–3 seconds — this is expected.

---

## Step 5 — Open the Dashboard

Open your browser and go to:

```
http://localhost:5001
```

The dashboard will load with:
- ✅ KPI summary cards at the top
- ✅ 30-day interactive bar chart (select any region)
- ✅ Anomaly alerts panel on the left
- ✅ Hourly timeline and category charts

---

## Step 6 — Explore the Dashboard

| Action | What to Do |
|---|---|
| **Switch region** | Use the dropdown at the top of the bar chart |
| **See spike days** | Look for 🔴 red bars in the bar chart |
| **See hidden anomalies** | Look for ⚡ yellow icons on bars |
| **Drill down** | Click any bar → customer-level breakdown opens |
| **View alerts** | Check the "Anomaly Alerts" panel on the left |
| **Check Z-scores** | In the drill-down modal, look at "Spend Z-Score" column |

---

## Stopping the Server

Press `Ctrl + C` in the terminal to stop the server.

To deactivate the virtual environment:

```bash
deactivate
```

---

## Troubleshooting

### Port already in use
```bash
# Find what's using port 5001
lsof -i :5001

# Kill it (replace PID with the number shown)
kill -9 <PID>
```

### Module not found error
Make sure your virtual environment is activated (you should see `(.venv)` in your terminal), then re-run:
```bash
pip3 install -r requirements.txt
```

### Browser shows blank page
Wait 2–3 seconds and refresh. The server may still be generating the dataset on first load.

---

## Project Structure (Quick Reference)

```
anomaly-detection/
├── app.py                    ← Start here — Flask server + API routes
├── requirements.txt          ← Python dependencies
├── RUNNING.md                ← This file
├── README.md                 ← Full project documentation
├── data/
│   ├── customers.py          ← 18 simulated customers across 6 regions
│   ├── products.py           ← 30 products across 8 categories
│   └── order_generator.py    ← Controlled 30-day data generation
├── engine/
│   ├── anomaly_detector.py   ← Isolation Forest + Z-Score detection
│   └── stats_tracker.py      ← Aggregation, KPIs, daily analytics
└── static/
    ├── index.html            ← Dashboard layout
    ├── style.css             ← Dark glassmorphism styling
    └── app.js                ← Canvas charts + drill-down modal
```

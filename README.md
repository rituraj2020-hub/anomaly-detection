# 🛡️ AnomalyGuard — E-Commerce Anomaly Detection System

A **real-time ML-powered anomaly detection dashboard** for Amazon-like e-commerce platforms. Simulates live order streams, detects suspicious buying patterns using **scikit-learn's Isolation Forest** and **Z-Score analysis**, and displays rich alert cards with full customer, product, and risk details.

![Dashboard Screenshot](docs/dashboard.png)

---

## 📐 Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Flask + SocketIO Server (app.py)         │
│                                                                 │
│  ┌──────────────────┐    ┌──────────────────────────────────┐   │
│  │  Order Generator  │───▶│        ML Detection Engine        │   │
│  │  (data/)          │    │        (engine/)                  │   │
│  │                   │    │                                   │   │
│  │ • 30 Products     │    │ • Isolation Forest (scikit-learn) │   │
│  │ • 20 Customers    │    │ • Z-Score (Quantity & Spend)      │   │
│  │ • 6 Regions       │    │ • Rapid-Fire Detection            │   │
│  │ • ~85% normal     │    │ • Bulk Purchase Rules             │   │
│  │ • ~15% anomalous  │    │ • Rolling Statistics Tracker      │   │
│  └──────────────────┘    └───────────┬──────────────────────┘   │
│                                      │                          │
│                            WebSocket (SocketIO)                 │
│                                      │                          │
└──────────────────────────────────────┼──────────────────────────┘
                                       │
                                       ▼
                        ┌──────────────────────────┐
                        │   Browser Dashboard       │
                        │   (static/)               │
                        │                           │
                        │ • KPI Cards               │
                        │ • Anomaly Alert Panel     │
                        │ • Live Order Feed         │
                        │ • Timeline & Donut Charts │
                        └──────────────────────────┘
```

### Component Overview

| Component | Path | Description |
|-----------|------|-------------|
| **Server** | `app.py` | Flask + SocketIO server with REST API and real-time WebSocket push |
| **Products** | `data/products.py` | Catalog of 30 Amazon-style products across 7 categories |
| **Customers** | `data/customers.py` | 20 simulated customers across 6 global regions |
| **Order Generator** | `data/order_generator.py` | Generates continuous order stream (~85% normal, ~15% anomalous) |
| **Anomaly Detector** | `engine/anomaly_detector.py` | Core ML engine — Isolation Forest + Z-Score + rule-based detection |
| **Stats Tracker** | `engine/stats_tracker.py` | Maintains rolling per-customer/per-product statistics |
| **Dashboard** | `static/index.html` | Real-time single-page dashboard |
| **Styles** | `static/style.css` | Premium dark theme with glassmorphism and animations |
| **Client Logic** | `static/app.js` | SocketIO client, charts, and DOM management |

---

## 🤖 ML Detection Methods

| Method | Technique | What It Detects |
|--------|-----------|-----------------|
| **Isolation Forest** | Unsupervised ML (scikit-learn) | Multi-dimensional outliers across quantity, spend, and frequency features |
| **Quantity Z-Score** | Statistical | Orders where quantity is >3σ above product average |
| **Spend Z-Score** | Statistical | Order totals >3σ above customer average spend |
| **Rapid-Fire Detection** | Frequency analysis | Same customer placing 5+ orders within 2 minutes |
| **Bulk Purchase Rule** | Threshold-based | Quantity exceeding 5× the product's normal maximum |

### Why Not LLMs?

LLMs are **not suitable** for real-time anomaly detection:
- Designed for language processing, not numerical pattern recognition
- Inference latency (~1–5s per call) is too slow for transaction monitoring
- Cannot maintain rolling statistical state across orders
- Cost-prohibitive at scale (thousands of transactions/minute)

Classical ML models like Isolation Forest run in **microseconds**, are proven for fraud/anomaly detection, and improve automatically as they see more data.

---

## ✅ Prerequisites

- **Python 3.8+** (tested on Python 3.9)
- **pip** (Python package manager)
- A modern web browser (Chrome, Firefox, Safari, Edge)

---

## 🚀 Getting Started

### 1. Clone / Navigate to the project

```bash
cd /path/to/anomaly-detection
```

### 2. Install dependencies

```bash
pip3 install -r requirements.txt
```

This installs: `flask`, `flask-socketio`, `simple-websocket`, `scikit-learn`, `numpy`, `pandas`

### 3. Start the server

```bash
python3 app.py
```

You should see:

```
============================================================
  🛡️  E-Commerce Anomaly Detection System
  📊 Dashboard: http://localhost:5001
  🤖 ML Engine: Isolation Forest + Z-Score Analysis
============================================================
```

### 4. Open the dashboard

Navigate to **http://localhost:5001** in your browser.

Orders begin generating automatically every 1–3 seconds. Anomaly alerts will appear within seconds.

---

## 🖥️ Dashboard Features

- **KPI Cards** — Total Orders, Anomalies Detected, Detection Rate, Active Customers (live-updating)
- **Anomaly Alert Panel** — Detailed cards showing:
  - Customer name, region, and city
  - Product name and category
  - Quantity ordered and order total
  - Account type and order ID
  - Triggered detection rules with severity
  - Risk score (0–100) with color-coded severity (Low / Medium / High / Critical)
  - Human-readable explanation of the anomaly
- **Live Order Feed** — Scrolling table with real-time order data and anomaly flags
- **Orders Timeline Chart** — Line chart showing order volume over time with anomaly markers
- **Anomalies by Category Chart** — Donut chart showing anomaly distribution across product categories

---

## 📡 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Serves the dashboard |
| `/api/stats` | GET | Returns KPI statistics (JSON) |
| `/api/anomalies` | GET | Returns last 50 detected anomalies (JSON) |
| `/api/orders/recent` | GET | Returns last 50 recent orders (JSON) |

### WebSocket Events (SocketIO)

| Event | Direction | Payload |
|-------|-----------|---------|
| `initial_data` | Server → Client | Stats, recent orders, anomaly history |
| `new_order` | Server → Client | Order data + analysis result |
| `anomaly_alert` | Server → Client | Full anomaly details with risk score and rules |
| `stats_update` | Server → Client | Updated KPI statistics |

---

## 📁 Project Structure

```
anomaly-detection/
├── app.py                      # Flask server entry point
├── requirements.txt            # Python dependencies
├── README.md                   # This file
├── data/
│   ├── __init__.py
│   ├── products.py             # Product catalog (30 items, 7 categories)
│   ├── customers.py            # Customer pool (20 customers, 6 regions)
│   └── order_generator.py      # Order simulation engine
├── engine/
│   ├── __init__.py
│   ├── anomaly_detector.py     # ML detection (Isolation Forest + Z-Score)
│   └── stats_tracker.py        # Rolling statistics tracker
└── static/
    ├── index.html              # Dashboard UI
    ├── style.css               # Dark theme styles
    └── app.js                  # Client-side real-time logic
```

---

## ⚙️ Configuration

Key parameters can be adjusted in the source:

| Parameter | Location | Default | Description |
|-----------|----------|---------|-------------|
| Anomaly rate | `app.py` → `OrderGenerator(anomaly_rate=)` | `0.15` (15%) | Percentage of generated orders that are anomalous |
| Server port | `app.py` → `socketio.run(port=)` | `5001` | HTTP server port |
| Z-Score threshold | `engine/anomaly_detector.py` | `3.0` | Standard deviations for flagging |
| Isolation Forest contamination | `engine/anomaly_detector.py` | `0.1` | Expected anomaly proportion for ML model |
| Rapid-fire window | `engine/anomaly_detector.py` | `120s` | Time window for frequency analysis |
| Min training samples | `engine/anomaly_detector.py` | `20` | Orders needed before Isolation Forest activates |

---

## 📜 License

This project was created as a use-case demonstration for anomaly detection in e-commerce.

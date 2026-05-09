"""
E-Commerce Anomaly Detection Server
Flask + SocketIO backend with STATIC 30-day dataset and ML detection.
Generates a full month's orders at startup and serves pre-analyzed results.
"""

import time
from flask import Flask, jsonify, send_from_directory
from flask_socketio import SocketIO

from data.order_generator import OrderGenerator
from engine.anomaly_detector import AnomalyDetector
from engine.stats_tracker import StatsTracker

# ── App Setup ──────────────────────────────────────────────────
app = Flask(__name__, static_folder="static", static_url_path="")
app.config["SECRET_KEY"] = "anomaly-detection-secret"
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# ── Core Components ───────────────────────────────────────────
stats_tracker = StatsTracker()
anomaly_detector = AnomalyDetector(stats_tracker)
order_generator = OrderGenerator(anomaly_rate=0.15)

# Store month metadata globally for the API to expose
MONTH_META = {}


# ── Pre-generate Static Dataset ──────────────────────────────

def generate_static_dataset():
    """
    Generate 30 days of orders, run anomaly detection on each,
    and populate the stats tracker. All data is ready before the server starts.
    """
    print("  ⏳ Generating 30-day order dataset (~3000 orders)...")
    start = time.time()

    global MONTH_META

    orders, meta = order_generator.generate_month_batch(num_days=30, orders_per_day=80)
    MONTH_META = meta

    analyzed_orders = []
    for order in orders:
        # Record the order (so stats are available for Z-score calculation)
        stats_tracker.record_order(order)

        day_type = order.get("day_type", "normal")

        # Only run ML detection on spike days — normal/hidden days stay clean
        if day_type == "spike":
            result = anomaly_detector.analyze_order(order)
        else:
            result = {
                "is_anomaly": False,
                "risk_score": 0,
                "triggered_rules": [],
                "explanation": "Normal order.",
                "features": {},
            }

        if result["is_anomaly"]:
            anomaly_data = {**order, **result}
            stats_tracker.record_anomaly(anomaly_data)

        analyzed_orders.append({**order, "analysis": result})


    elapsed = round(time.time() - start, 2)
    print(
        f"  ✅ Dataset ready: {len(orders)} orders across 30 days, "
        f"{stats_tracker.total_anomalies} anomalies detected ({elapsed}s)"
    )
    return analyzed_orders


# Generate dataset at module load time
all_orders = generate_static_dataset()


# ── Routes ────────────────────────────────────────────────────

@app.route("/")
def index():
    """Serve the dashboard."""
    return send_from_directory("static", "index.html")


@app.route("/api/stats")
def api_stats():
    """Return KPI statistics."""
    return jsonify(stats_tracker.get_kpi_stats())


@app.route("/api/anomalies")
def api_anomalies():
    """Return detected anomalies list."""
    return jsonify(stats_tracker.anomaly_history)


@app.route("/api/orders/recent")
def api_recent_orders():
    """Return last 600 orders (live-feed panel)."""
    return jsonify(stats_tracker.recent_orders)


@app.route("/api/timeline")
def api_timeline():
    """Return hourly order/anomaly timeline for the timeline chart."""
    return jsonify(stats_tracker.get_hourly_timeline())


@app.route("/api/region-stats")
def api_region_stats():
    """Return per-region aggregated stats (global, all 30 days)."""
    return jsonify(stats_tracker.get_region_stats())


@app.route("/api/region/<region_name>/customers")
def api_region_customers(region_name):
    """Global customer-level drill-down for a region (used by legacy chart)."""
    details = stats_tracker.get_region_customer_details(region_name)
    region_stats = stats_tracker.get_region_stats().get(region_name, {})
    return jsonify({
        "region": region_name,
        "summary": region_stats,
        "customers": details,
    })


# ── New 30-day endpoints ──────────────────────────────────────

@app.route("/api/region/<region_name>/daily")
def api_region_daily(region_name):
    """
    Return 30 days of daily stats for a specific region.
    Used by the daily bar chart on the dashboard.
    Response: {region, days: [...], avg_spend, meta}
    """
    result = stats_tracker.get_daily_region_data(region_name)
    return jsonify({
        "region": region_name,
        "days": result["days"],
        "avg_spend": result["avg_spend"],
        "meta": MONTH_META,
    })



@app.route("/api/region/<region_name>/day/<date>/details")
def api_region_day_details(region_name, date):
    """
    Return customer-level drill-down for a specific region + day.
    Used when the user clicks a bar in the daily chart.
    Response: {region, date, summary, customers: [...]}
    """
    data = stats_tracker.get_day_drilldown(region_name, date)
    return jsonify(data)


# ── SocketIO Events ──────────────────────────────────────────

@socketio.on("connect")
def handle_connect():
    """Send all data on client connect (static dataset)."""
    from data.customers import get_all_regions
    socketio.emit("initial_data", {
        "stats": stats_tracker.get_kpi_stats(),
        "recent_orders": stats_tracker.recent_orders,
        "anomalies": stats_tracker.anomaly_history,
        "region_stats": stats_tracker.get_region_stats(),
        "timeline": stats_tracker.get_hourly_timeline(),
        "available_regions": get_all_regions(),
        "month_meta": MONTH_META,
    })


# ── Main ──────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  🛡️  E-Commerce Anomaly Detection System")
    print("  📊 Dashboard: http://localhost:5001")
    print("  🤖 ML Engine: Isolation Forest + Z-Score Analysis")
    print("  🌍 Region Analytics: 30-Day Daily Drill-Down")
    print("  📋 Mode: Static 30-Day Dataset (~3000 orders)")
    print("=" * 60 + "\n")

    socketio.run(app, host="0.0.0.0", port=5001, debug=False, allow_unsafe_werkzeug=True)

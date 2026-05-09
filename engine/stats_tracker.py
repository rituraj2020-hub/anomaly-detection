"""
Statistics tracker that maintains rolling per-customer and per-product statistics.
Used by the anomaly detector to compute Z-scores and feature vectors.
Includes region-level aggregation and compensating anomaly detection.
Supports per-day, per-region drill-down for the 30-day analytics view.
"""

import numpy as np
from collections import defaultdict
from datetime import datetime


class StatsTracker:
    """Maintains rolling statistics for customers, products, and regions."""

    def __init__(self):
        # Per-customer stats
        self.customer_orders = defaultdict(list)       # customer_id -> [order dicts]
        self.customer_quantities = defaultdict(list)   # customer_id -> [quantities]
        self.customer_totals = defaultdict(list)        # customer_id -> [order totals]
        self.customer_regions = defaultdict(set)        # customer_id -> set of regions
        self.customer_timestamps = defaultdict(list)    # customer_id -> [epoch timestamps]
        self.customer_names = {}                        # customer_id -> name
        self.customer_cities = {}                       # customer_id -> city

        # Per-product stats
        self.product_quantities = defaultdict(list)    # product_id -> [quantities]
        self.product_totals = defaultdict(list)         # product_id -> [order totals]

        # Region-level stats (global)
        self.region_orders = defaultdict(int)           # region -> order count
        self.region_anomalies = defaultdict(int)        # region -> anomaly count
        self.region_total_spend = defaultdict(float)    # region -> total spend
        self.region_customers = defaultdict(set)        # region -> set of customer_ids
        self.region_anomaly_details = defaultdict(list) # region -> [anomaly dicts]

        # Daily per-region stats: region -> date_str -> day_bucket
        # Each day_bucket is a dict with keys: orders, anomalies, spend,
        # customers (set), anomaly_orders (list), customer_day_orders (cid -> list)
        self.daily_region_stats = {}

        # Global stats
        self.total_orders = 0
        self.total_anomalies = 0
        self.anomaly_history = []
        self.recent_orders = []
        self.category_anomalies = defaultdict(int)

    # ── Internal helpers ─────────────────────────────────────────

    def _get_day_bucket(self, region, date):
        """Return the mutable day bucket for region+date, creating it if needed."""
        if region not in self.daily_region_stats:
            self.daily_region_stats[region] = {}
        region_days = self.daily_region_stats[region]
        if date not in region_days:
            region_days[date] = {
                "orders": 0,
                "anomalies": 0,
                "spend": 0.0,
                "customers": set(),
                "anomaly_orders": [],
                "customer_day_orders": defaultdict(list),
            }
        return region_days[date]

    # ── Core record methods ───────────────────────────────────────

    def record_order(self, order):
        """Record an order and update all statistics."""
        cid = order["customer_id"]
        pid = order["product_id"]
        region = order["customer_region"]
        date = order.get("date", "unknown")

        self.customer_orders[cid].append(order)
        self.customer_quantities[cid].append(order["quantity"])
        self.customer_totals[cid].append(order["order_total"])
        self.customer_regions[cid].add(region)
        self.customer_timestamps[cid].append(order["epoch"])
        self.customer_names[cid] = order["customer_name"]
        self.customer_cities[cid] = order.get("customer_city", "")

        self.product_quantities[pid].append(order["quantity"])
        self.product_totals[pid].append(order["order_total"])

        # Global region tracking
        self.region_orders[region] += 1
        self.region_total_spend[region] += order["order_total"]
        self.region_customers[region].add(cid)

        # Daily per-region tracking
        bucket = self._get_day_bucket(region, date)
        bucket["orders"] += 1
        bucket["spend"] += order["order_total"]
        bucket["customers"].add(cid)
        bucket["customer_day_orders"][cid].append(order)

        self.total_orders += 1

        # Keep last 600 orders for the live feed (enough for one day)
        self.recent_orders.append(order)
        if len(self.recent_orders) > 600:
            self.recent_orders = self.recent_orders[-600:]

    def record_anomaly(self, anomaly):
        """Record a detected anomaly."""
        self.total_anomalies += 1
        self.anomaly_history.append(anomaly)
        self.category_anomalies[anomaly.get("product_category", "Unknown")] += 1

        region = anomaly.get("customer_region", "Unknown")
        date = anomaly.get("date", "unknown")

        # Global region anomaly tracking
        self.region_anomalies[region] += 1
        self.region_anomaly_details[region].append(anomaly)
        if len(self.region_anomaly_details[region]) > 50:
            self.region_anomaly_details[region] = self.region_anomaly_details[region][-50:]

        # Daily per-region anomaly tracking
        bucket = self._get_day_bucket(region, date)
        bucket["anomalies"] += 1
        bucket["anomaly_orders"].append(anomaly)

        if len(self.anomaly_history) > 200:
            self.anomaly_history = self.anomaly_history[-200:]

    # ── Stats queries ──────────────────────────────────────────────

    def get_customer_quantity_stats(self, customer_id):
        """Get mean and std of quantities for a customer."""
        quantities = self.customer_quantities.get(customer_id, [])
        if len(quantities) < 2:
            return 1.0, 1.0
        return float(np.mean(quantities)), float(np.std(quantities)) or 1.0

    def get_customer_total_stats(self, customer_id):
        """Get mean and std of order totals for a customer."""
        totals = self.customer_totals.get(customer_id, [])
        if len(totals) < 2:
            return 50.0, 30.0
        return float(np.mean(totals)), float(np.std(totals)) or 1.0

    def get_product_quantity_stats(self, product_id):
        """Get mean and std of quantities for a product."""
        quantities = self.product_quantities.get(product_id, [])
        if len(quantities) < 2:
            return 2.0, 1.0
        return float(np.mean(quantities)), float(np.std(quantities)) or 1.0

    def get_customer_order_frequency(self, customer_id, window_seconds=120):
        """Count how many orders a customer placed in the last N seconds."""
        timestamps = self.customer_timestamps.get(customer_id, [])
        if len(timestamps) < 2:
            return 0
        now = timestamps[-1]
        return sum(1 for t in timestamps[:-1] if now - t <= window_seconds)

    def get_customer_known_regions(self, customer_id):
        """Get set of regions a customer has ordered from before."""
        return self.customer_regions.get(customer_id, set())

    # ── Deviation helpers ─────────────────────────────────────────

    def _compute_customer_deviation(self, customer_id):
        """
        Z-score of customer's LAST order quantity vs. their historical average.
        Returns (z_score, direction) — direction is 'high', 'low', or 'normal'.
        """
        quantities = self.customer_quantities.get(customer_id, [])
        if len(quantities) < 3:
            return 0.0, "normal"

        historical = quantities[:-1]
        last_qty = quantities[-1]
        mean = float(np.mean(historical))
        std = float(np.std(historical))
        if std < 0.1:
            std = max(mean * 0.3, 1.0)

        z = (last_qty - mean) / std
        if z > 2.0:
            return round(z, 2), "high"
        elif z < -2.0:
            return round(z, 2), "low"
        return round(z, 2), "normal"

    def _compute_customer_day_deviation(self, cid, day_orders_list):
        """
        Z-score of customer's spend on a given day vs. their average daily spend.
        Returns (z_score, direction).
        """
        if not day_orders_list:
            return 0.0, "normal"

        # Build per-day spend map across ALL orders for this customer
        daily_spend = defaultdict(float)
        for o in self.customer_orders.get(cid, []):
            daily_spend[o.get("date", "unknown")] += o["order_total"]

        if len(daily_spend) < 3:
            return 0.0, "normal"

        values = list(daily_spend.values())
        mean = float(np.mean(values))
        std = float(np.std(values))
        if std < 0.1:
            std = max(mean * 0.3, 1.0)

        target_date = day_orders_list[0].get("date", "unknown")
        current_spend = daily_spend.get(target_date, 0.0)
        z = (current_spend - mean) / std

        if z > 2.0:
            return round(z, 2), "high"
        elif z < -2.0:
            return round(z, 2), "low"
        return round(z, 2), "normal"

    # ── Daily region analytics ────────────────────────────────────

    def get_daily_region_data(self, region):
        """
        Return daily stats for the given region sorted by date (30 days).
        Each entry: {date, orders, anomalies, spend, anomaly_rate, has_hidden}.
        Also returns avg_spend (30-day average) for the baseline reference line.
        """
        region_days = self.daily_region_stats.get(region, {})
        result = []

        for date in sorted(region_days.keys()):
            bucket = region_days[date]
            orders = bucket["orders"]
            anomalies = bucket["anomalies"]
            spend = bucket["spend"]
            anomaly_rate = round(anomalies / orders * 100, 1) if orders > 0 else 0.0

            # Detect hidden compensating anomalies on clean (0-anomaly) days
            has_hidden = False
            if anomalies == 0:
                for cid, cust_orders in bucket["customer_day_orders"].items():
                    _, direction = self._compute_customer_day_deviation(cid, cust_orders)
                    if direction != "normal":
                        has_hidden = True
                        break

            result.append({
                "date": date,
                "orders": orders,
                "anomalies": anomalies,
                "spend": round(spend, 2),
                "anomaly_rate": anomaly_rate,
                "has_hidden": has_hidden,
            })

        # Compute 30-day average spend for baseline reference line
        # Exclude spike days (anomalies > 0) so avg reflects "normal" expectation
        normal_spends = [d["spend"] for d in result if d["anomalies"] == 0 and not d["has_hidden"]]
        avg_spend = round(float(np.mean(normal_spends)), 2) if normal_spends else 0.0

        return {"days": result, "avg_spend": avg_spend}

    def get_day_drilldown(self, region, date):
        """
        Customer-level drill-down for a specific region + day.
        Returns who caused anomalies and Z-score deviations on that day.
        """
        bucket = self.daily_region_stats.get(region, {}).get(date)
        if not bucket:
            return {"region": region, "date": date, "summary": {}, "customers": []}

        orders_count = bucket["orders"]
        anomalies_count = bucket["anomalies"]
        spend = bucket["spend"]
        anomaly_orders = bucket["anomaly_orders"]

        customer_summaries = []
        for cid, cust_day_orders in bucket["customer_day_orders"].items():
            if not cust_day_orders:
                continue

            sample = cust_day_orders[0]
            day_spend = sum(o["order_total"] for o in cust_day_orders)
            day_qty = sum(o["quantity"] for o in cust_day_orders)
            cust_anomalies = [a for a in anomaly_orders if a.get("customer_id") == cid]
            z_score, direction = self._compute_customer_day_deviation(cid, cust_day_orders)

            customer_summaries.append({
                "customer_id": cid,
                "customer_name": sample.get("customer_name", "Unknown"),
                "customer_city": sample.get("customer_city", ""),
                "order_count": len(cust_day_orders),
                "total_spend": round(day_spend, 2),
                "total_quantity": day_qty,
                "anomaly_count": len(cust_anomalies),
                "spend_z_score": z_score,
                "deviation_direction": direction,
                "anomalous_orders": [
                    {
                        "order_id": a.get("order_id"),
                        "product_name": a.get("product_name"),
                        "quantity": a.get("quantity"),
                        "order_total": a.get("order_total"),
                        "risk_score": a.get("risk_score"),
                        "anomaly_type": a.get("anomaly_type"),
                        "triggered_rules": [r["rule"] for r in a.get("triggered_rules", [])],
                    }
                    for a in cust_anomalies
                ],
            })

        customer_summaries.sort(key=lambda c: (-(c["anomaly_count"]), -(abs(c["spend_z_score"]))))

        return {
            "region": region,
            "date": date,
            "summary": {
                "orders": orders_count,
                "anomalies": anomalies_count,
                "spend": round(spend, 2),
                "anomaly_rate": round(anomalies_count / orders_count * 100, 1) if orders_count > 0 else 0.0,
                "unique_customers": len(bucket["customers"]),
            },
            "customers": customer_summaries,
        }

    # ── Global region stats ───────────────────────────────────────

    def get_region_stats(self):
        """Per-region aggregated stats for the region chart (with compensating detection)."""
        from data.customers import get_all_regions
        all_regions = get_all_regions()

        region_stats = {}
        for region in all_regions:
            orders = self.region_orders.get(region, 0)
            anomalies = self.region_anomalies.get(region, 0)
            spend = self.region_total_spend.get(region, 0.0)
            customers = self.region_customers.get(region, set())
            anomaly_rate = round(anomalies / orders * 100, 1) if orders > 0 else 0.0

            customer_flags = []
            for cid in customers:
                z, direction = self._compute_customer_deviation(cid)
                if direction != "normal":
                    customer_flags.append({
                        "customer_id": cid,
                        "customer_name": self.customer_names.get(cid, "Unknown"),
                        "z_score": z,
                        "direction": direction,
                    })

            has_compensating = len(customer_flags) > 0 and anomalies == 0

            region_stats[region] = {
                "orders": orders,
                "anomalies": anomalies,
                "spend": round(spend, 2),
                "anomaly_rate": anomaly_rate,
                "active_customers": len(customers),
                "has_compensating_anomalies": has_compensating,
                "hidden_anomaly_count": len(customer_flags),
                "customer_flags": customer_flags,
            }

        return region_stats

    def get_region_customer_details(self, region):
        """Customer-level drill-down for a region (global, not day-specific)."""
        customers_in_region = self.region_customers.get(region, set())
        result = []

        for cid in customers_in_region:
            quantities = self.customer_quantities.get(cid, [])
            totals = self.customer_totals.get(cid, [])
            orders = self.customer_orders.get(cid, [])

            cust_anomaly_count = sum(
                1 for a in self.region_anomaly_details.get(region, [])
                if a.get("customer_id") == cid
            )
            cust_anomalies = [
                a for a in self.region_anomaly_details.get(region, [])
                if a.get("customer_id") == cid
            ][-5:]

            z, direction = self._compute_customer_deviation(cid)

            result.append({
                "customer_id": cid,
                "customer_name": self.customer_names.get(cid, "Unknown"),
                "customer_city": self.customer_cities.get(cid, ""),
                "order_count": len(orders),
                "anomaly_count": cust_anomaly_count,
                "total_spend": round(sum(totals), 2),
                "avg_quantity": round(float(np.mean(quantities)), 1) if quantities else 0,
                "last_quantity": quantities[-1] if quantities else 0,
                "quantity_z_score": z,
                "deviation_direction": direction,
                "recent_anomalies": [
                    {
                        "order_id": a.get("order_id"),
                        "product_name": a.get("product_name"),
                        "quantity": a.get("quantity"),
                        "order_total": a.get("order_total"),
                        "risk_score": a.get("risk_score"),
                        "triggered_rules": [r["rule"] for r in a.get("triggered_rules", [])],
                    }
                    for a in cust_anomalies
                ],
            })

        result.sort(key=lambda c: (-(c["anomaly_count"]), -(abs(c["quantity_z_score"]))))
        return result

    # ── KPIs and timeline ─────────────────────────────────────────

    def get_kpi_stats(self):
        """KPI statistics for the dashboard header cards."""
        active_customers = len(self.customer_orders)
        detection_rate = (
            round(self.total_anomalies / self.total_orders * 100, 1)
            if self.total_orders > 0 else 0
        )
        return {
            "total_orders": self.total_orders,
            "total_anomalies": self.total_anomalies,
            "detection_rate": detection_rate,
            "active_customers": active_customers,
            "category_anomalies": dict(self.category_anomalies),
        }

    def get_hourly_timeline(self):
        """
        Aggregate orders and anomalies by hour of day for the timeline chart.
        Returns list of {hour, label, orders, anomalies} for 24 hours.
        """
        from datetime import datetime as dt
        hourly_orders = defaultdict(int)
        hourly_anomalies = defaultdict(int)

        for order in self.recent_orders:
            try:
                ts = dt.fromisoformat(order["timestamp"])
                hourly_orders[ts.hour] += 1
            except (ValueError, KeyError):
                pass

        for anomaly in self.anomaly_history:
            try:
                ts = dt.fromisoformat(anomaly["timestamp"])
                hourly_anomalies[ts.hour] += 1
            except (ValueError, KeyError):
                pass

        return [
            {"hour": h, "label": f"{h:02d}:00",
             "orders": hourly_orders.get(h, 0),
             "anomalies": hourly_anomalies.get(h, 0)}
            for h in range(24)
        ]

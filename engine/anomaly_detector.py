"""
ML-powered anomaly detection engine using Isolation Forest + Z-Score analysis.
Detects suspicious e-commerce buying patterns in real-time.
"""

import numpy as np
from sklearn.ensemble import IsolationForest
from datetime import datetime


class AnomalyDetector:
    """
    Dual-approach anomaly detector:
    1. Isolation Forest — catches multi-dimensional outliers
    2. Z-Score Analysis — flags univariate spikes in quantity/spend
    """

    def __init__(self, stats_tracker):
        self.stats = stats_tracker
        self.isolation_forest = IsolationForest(
            n_estimators=100,
            contamination=0.1,
            random_state=42,
        )
        self.training_data = []
        self.is_trained = False
        self.min_training_samples = 20

    def analyze_order(self, order):
        """
        Analyze an order for anomalies using ML + statistical methods.
        Returns: dict with is_anomaly, risk_score, triggered_rules, explanation
        """
        features = self._extract_features(order)
        triggered_rules = []
        risk_scores = []

        # --- Rule 1: Quantity Spike (Z-Score) ---
        qty_z = self._quantity_z_score(order)
        if qty_z > 3.0:
            severity = min(qty_z / 3.0, 3.0)  # 1.0 - 3.0 scale
            risk = min(int(30 * severity), 90)
            triggered_rules.append({
                "rule": "Quantity Spike",
                "detail": f"Quantity {order['quantity']} is {qty_z:.1f}σ above product average",
                "severity": round(severity, 1),
            })
            risk_scores.append(risk)

        # --- Rule 2: Spend Anomaly (Z-Score) ---
        spend_z = self._spend_z_score(order)
        if spend_z > 3.0:
            severity = min(spend_z / 3.0, 3.0)
            risk = min(int(25 * severity), 85)
            triggered_rules.append({
                "rule": "Spend Anomaly",
                "detail": f"Order total ${order['order_total']:,.2f} is {spend_z:.1f}σ above customer average",
                "severity": round(severity, 1),
            })
            risk_scores.append(risk)

        # --- Rule 3: Rapid-Fire Orders ---
        order_freq = self.stats.get_customer_order_frequency(
            order["customer_id"], window_seconds=120
        )
        if order_freq >= 5:
            severity = min(order_freq / 5.0, 3.0)
            risk = min(int(20 * severity), 70)
            triggered_rules.append({
                "rule": "Rapid-Fire Orders",
                "detail": f"Customer placed {order_freq} orders in the last 2 minutes",
                "severity": round(severity, 1),
            })
            risk_scores.append(risk)

        # --- Rule 4: Bulk Purchase Detection ---
        from data.products import get_product_by_id
        product = get_product_by_id(order["product_id"])
        if product and order["quantity"] > product["max_normal_quantity"] * 5:
            ratio = order["quantity"] / product["max_normal_quantity"]
            severity = min(ratio / 10.0, 3.0)
            risk = min(int(35 * severity), 95)
            triggered_rules.append({
                "rule": "Bulk Purchase",
                "detail": f"Bought {order['quantity']} units (normal max: {product['max_normal_quantity']}), {ratio:.0f}x normal",
                "severity": round(severity, 1),
            })
            risk_scores.append(risk)

        # --- Isolation Forest (if trained) ---
        if self.is_trained:
            prediction = self.isolation_forest.predict([features])
            anomaly_score = -self.isolation_forest.score_samples([features])[0]
            if prediction[0] == -1:  # anomaly
                severity = min(anomaly_score * 2, 3.0)
                risk = min(int(30 * severity), 80)
                triggered_rules.append({
                    "rule": "ML Isolation Forest",
                    "detail": f"Multi-feature outlier detected (anomaly score: {anomaly_score:.3f})",
                    "severity": round(severity, 1),
                })
                risk_scores.append(risk)

        # Update training data
        self.training_data.append(features)
        self._retrain_if_needed()

        # Compute final risk score
        is_anomaly = len(triggered_rules) > 0
        risk_score = min(sum(risk_scores), 100) if risk_scores else 0

        # Build explanation
        explanation = self._build_explanation(order, triggered_rules, risk_score)

        return {
            "is_anomaly": is_anomaly,
            "risk_score": risk_score,
            "triggered_rules": triggered_rules,
            "explanation": explanation,
            "features": {
                "quantity_z_score": round(qty_z, 2),
                "spend_z_score": round(spend_z, 2),
                "order_frequency_2min": order_freq,
                "isolation_forest_trained": self.is_trained,
            },
        }

    def _extract_features(self, order):
        """Extract feature vector for Isolation Forest."""
        cust_qty_mean, cust_qty_std = self.stats.get_customer_quantity_stats(
            order["customer_id"]
        )
        prod_qty_mean, prod_qty_std = self.stats.get_product_quantity_stats(
            order["product_id"]
        )
        cust_total_mean, cust_total_std = self.stats.get_customer_total_stats(
            order["customer_id"]
        )
        order_freq = self.stats.get_customer_order_frequency(
            order["customer_id"], window_seconds=120
        )

        return [
            order["quantity"],
            order["order_total"],
            order["quantity"] / max(prod_qty_mean, 1),   # qty ratio vs product avg
            order["order_total"] / max(cust_total_mean, 1),  # spend ratio vs customer avg
            order_freq,
        ]

    def _quantity_z_score(self, order):
        """Compute Z-score for order quantity vs product average."""
        mean, std = self.stats.get_product_quantity_stats(order["product_id"])
        if std < 0.1:
            std = 1.0
        return abs(order["quantity"] - mean) / std

    def _spend_z_score(self, order):
        """Compute Z-score for order total vs customer average."""
        mean, std = self.stats.get_customer_total_stats(order["customer_id"])
        if std < 0.1:
            std = 1.0
        return abs(order["order_total"] - mean) / std

    def _retrain_if_needed(self):
        """Retrain Isolation Forest when enough data is collected."""
        if len(self.training_data) >= self.min_training_samples and (
            len(self.training_data) % 10 == 0  # retrain every 10 orders
        ):
            try:
                X = np.array(self.training_data[-500:])  # use last 500 samples
                self.isolation_forest.fit(X)
                self.is_trained = True
            except Exception:
                pass  # silently skip if training fails

    def _build_explanation(self, order, triggered_rules, risk_score):
        """Build a human-readable explanation of the anomaly."""
        if not triggered_rules:
            return "Order appears normal."

        risk_level = "LOW"
        if risk_score >= 70:
            risk_level = "CRITICAL"
        elif risk_score >= 40:
            risk_level = "HIGH"
        elif risk_score >= 20:
            risk_level = "MEDIUM"

        rules_text = ", ".join(r["rule"] for r in triggered_rules)

        return (
            f"⚠️ {risk_level} RISK — Customer '{order['customer_name']}' "
            f"({order['customer_region']}) ordered {order['quantity']}x "
            f"'{order['product_name']}' for ${order['order_total']:,.2f}. "
            f"Triggered: {rules_text}. Risk Score: {risk_score}/100."
        )

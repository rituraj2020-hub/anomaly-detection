"""
Order generator that simulates e-commerce transactions.
Produces realistic 30-day region profiles:
  - Most days: normal spend near the region's baseline average
  - 3 days per region: anomaly spike (bulk/fraud orders)
  - 1 day per region: hidden anomaly (Z-score deviation, no formal alert)
"""

import random
import time
import uuid
from datetime import datetime, timedelta

from data.products import PRODUCTS
from data.customers import CUSTOMERS, get_customers_by_region


class OrderGenerator:
    """Generates simulated e-commerce orders with configurable anomaly rate."""

    def __init__(self, anomaly_rate=0.15):
        # anomaly_rate kept for compatibility but not used in generate_month_batch
        self.anomaly_rate = anomaly_rate
        self.order_count = 0

    def generate_order(self, customer=None, product=None, timestamp=None, epoch=None):
        """Generate a single order — may be normal or anomalous."""
        self.order_count += 1
        if customer is None:
            customer = random.choice(CUSTOMERS)
        if product is None:
            product = random.choice(PRODUCTS)

        is_anomalous_intent = random.random() < self.anomaly_rate

        if is_anomalous_intent:
            order = self._generate_anomalous_order(customer, product)
        else:
            order = self._generate_normal_order(customer, product)

        order["order_id"] = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        order["timestamp"] = timestamp if timestamp else datetime.now().isoformat()
        order["epoch"] = epoch if epoch else time.time()

        return order

    # ── Multi-Day Batch Generation ────────────────────────────

    def generate_month_batch(self, num_days=30, orders_per_day=80):
        """
        Generate orders across 30 days with a controlled per-region profile.

        Per region:
          - 24-26 days: NORMAL (spend within ±25% of region baseline)
          - 3 days: ANOMALY SPIKE (injected bulk/fraud orders)
          - 1 day: HIDDEN ANOMALY (spend looks normal at region level but one
                   customer's spend Z-score is high; no formal anomaly alert)

        Returns (all_orders_sorted, metadata_dict).
        """
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        start_date = today - timedelta(days=num_days - 1)

        ALL_REGIONS = list(set(c["region"] for c in CUSTOMERS))

        # ── Per-region controlled day schedule ──────────────────
        region_schedules = {}  # region -> {spike_dates, hidden_date}
        spike_days_meta = []
        compensating_days_meta = []

        for region in ALL_REGIONS:
            # Pick 3 distinct spike days + 1 distinct hidden day (not overlapping)
            indices = random.sample(range(num_days), 4)
            spike_indices = set(indices[:3])
            hidden_index = indices[3]
            region_schedules[region] = {
                "spike_indices": spike_indices,
                "hidden_index": hidden_index,
            }
            for i in spike_indices:
                d = (start_date + timedelta(days=i)).strftime("%Y-%m-%d")
                spike_days_meta.append(f"{region}:{d}")
            hidden_date = (start_date + timedelta(days=hidden_index)).strftime("%Y-%m-%d")
            compensating_days_meta.append(f"{region}:{hidden_date}")

        all_orders = []

        for day_offset in range(num_days):
            day_date = start_date + timedelta(days=day_offset)
            date_str = day_date.strftime("%Y-%m-%d")
            is_weekend = day_date.weekday() >= 5

            # Generate orders for each region separately under the controlled model
            for region in ALL_REGIONS:
                sched = region_schedules[region]
                is_spike = day_offset in sched["spike_indices"]
                is_hidden = day_offset == sched["hidden_index"]

                region_customers = get_customers_by_region(region)
                if not region_customers:
                    continue

                # Volume: fewer on weekends
                base_vol = max(10, int(orders_per_day / len(ALL_REGIONS)))
                day_vol = int(base_vol * (0.65 if is_weekend else 1.0))
                day_vol = max(8, day_vol + random.randint(-3, 3))

                if is_spike:
                    orders = self._generate_spike_day(
                        region_customers, day_date, date_str, day_vol
                    )
                elif is_hidden:
                    orders = self._generate_hidden_anomaly_day(
                        region_customers, day_date, date_str, day_vol
                    )
                else:
                    orders = self._generate_normal_day(
                        region_customers, day_date, date_str, day_vol
                    )

                all_orders.extend(orders)

        all_orders.sort(key=lambda o: o["epoch"])
        return all_orders, {
            "spike_days": spike_days_meta,
            "compensating_days": compensating_days_meta,
            "num_days": num_days,
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": today.strftime("%Y-%m-%d"),
        }

    # ── Controlled Day Generators ─────────────────────────────

    def _generate_normal_day(self, region_customers, day_date, date_str, num_orders):
        """
        Normal day: all customers buy at their typical quantity.
        Spend stays within ±25% of the region's expected baseline.
        """
        orders = []
        pool = region_customers * ((num_orders // max(len(region_customers), 1)) + 1)
        random.shuffle(pool)

        for i in range(num_orders):
            customer = pool[i % len(pool)]
            product = random.choice(PRODUCTS)
            order = self._generate_normal_order(customer, product)
            ts = self._random_ts(day_date)
            order["order_id"] = f"ORD-{uuid.uuid4().hex[:8].upper()}"
            order["timestamp"] = ts.isoformat()
            order["epoch"] = ts.timestamp()
            order["date"] = date_str
            order["is_generated_anomaly"] = False
            order["day_type"] = "normal"
            orders.append(order)

        return orders

    def _generate_spike_day(self, region_customers, day_date, date_str, num_orders):
        """
        Spike day: most orders are normal, but 3-5 anomalous bulk orders
        are injected from 1-2 customers. This drives a clear anomaly spike.
        """
        orders = self._generate_normal_day(region_customers, day_date, date_str, num_orders)
        # Re-tag all base orders as spike (so detection runs on entire day)
        for o in orders:
            o["day_type"] = "spike"

        # Pick 1-2 customers to generate bulk anomalies
        bad_actors = random.sample(region_customers, min(2, len(region_customers)))
        num_anomalies = random.randint(3, 5)

        for _ in range(num_anomalies):
            customer = random.choice(bad_actors)
            product = random.choice(PRODUCTS)
            order = self._generate_anomalous_order(customer, product)
            ts = self._random_ts(day_date, hour_range=(14, 22))  # spikes happen afternoon/eve
            order["order_id"] = f"ORD-{uuid.uuid4().hex[:8].upper()}"
            order["timestamp"] = ts.isoformat()
            order["epoch"] = ts.timestamp()
            order["date"] = date_str
            order["day_type"] = "spike"
            orders.append(order)

        return orders

    def _generate_hidden_anomaly_day(self, region_customers, day_date, date_str, num_orders):
        """
        Hidden anomaly day: all orders look normal at the aggregate level
        (no formal anomaly flags), but ONE customer has unusually high spend
        (just below detection threshold) — detectable only via Z-score on
        their historical daily spend pattern.

        Strategy:
          - All customers get normal orders (baseline)
          - One chosen customer additionally gets 3-5 mid-range orders with
            quantity at 8-14x(max_normal), price is moderate so total spend
            is elevated but not bulk-purchase-threshold-triggering.
        """
        # Base normal orders, re-tagged as 'hidden'
        orders = self._generate_normal_day(region_customers, day_date, date_str, num_orders)
        for o in orders:
            o["day_type"] = "hidden"

        # Pick one "suspicious" customer
        suspect = random.choice(region_customers)

        # Inject elevated (but not anomaly-triggering) orders in the evening
        num_elevated = random.randint(3, 5)
        for _ in range(num_elevated):
            # Use cheaper products so unit × qty stays below extreme thresholds
            affordable = [p for p in PRODUCTS if p["price"] < 30]
            product = random.choice(affordable) if affordable else random.choice(PRODUCTS)

            # Quantity: above max_normal but below formal anomaly threshold (10x)
            subtle_qty = random.randint(
                product["max_normal_quantity"] * 3,
                product["max_normal_quantity"] * 8,
            )
            total = round(subtle_qty * product["price"], 2)

            ts = self._random_ts(day_date, hour_range=(17, 23))
            order = {
                "customer_id": suspect["id"],
                "customer_name": suspect["name"],
                "customer_region": suspect["region"],
                "customer_city": suspect["city"],
                "account_type": suspect["account_type"],
                "product_id": product["id"],
                "product_name": product["name"],
                "product_category": product["category"],
                "unit_price": product["price"],
                "quantity": subtle_qty,
                "order_total": total,
                "is_generated_anomaly": False,   # won't trigger formal detection
                "anomaly_type": None,
                "order_id": f"ORD-{uuid.uuid4().hex[:8].upper()}",
                "timestamp": ts.isoformat(),
                "epoch": ts.timestamp(),
                "date": date_str,
                "day_type": "hidden",
            }
            orders.append(order)

        return orders

    # ── Helpers ───────────────────────────────────────────────

    def _random_ts(self, day_date, hour_range=None):
        """Return a random datetime within a day (or hour range)."""
        if hour_range:
            hour = random.randint(hour_range[0], hour_range[1])
        else:
            hour = self._weighted_hour()
        return day_date.replace(
            hour=hour,
            minute=random.randint(0, 59),
            second=random.randint(0, 59),
        )

    def _weighted_hour(self):
        """Return hour weighted toward business hours."""
        if random.random() < 0.7:
            return random.randint(8, 19)
        else:
            return random.choice(list(range(0, 8)) + list(range(20, 24)))

    def _generate_normal_order(self, customer, product):
        """Generate a normal order with typical quantity."""
        quantity = random.randint(1, product["max_normal_quantity"])
        total = round(quantity * product["price"], 2)

        return {
            "customer_id": customer["id"],
            "customer_name": customer["name"],
            "customer_region": customer["region"],
            "customer_city": customer["city"],
            "account_type": customer["account_type"],
            "product_id": product["id"],
            "product_name": product["name"],
            "product_category": product["category"],
            "unit_price": product["price"],
            "quantity": quantity,
            "order_total": total,
            "is_generated_anomaly": False,
            "anomaly_type": None,
        }

    def _generate_anomalous_order(self, customer, product):
        """Generate an anomalous order (bulk buy, high-value, or unusual region)."""
        anomaly_type = random.choice([
            "bulk_purchase",
            "bulk_purchase",       # weighted more: main use case
            "extreme_bulk",
            "high_value_spike",
            "rapid_multi_buy",
        ])

        if anomaly_type == "bulk_purchase":
            quantity = random.randint(
                product["max_normal_quantity"] * 10,
                product["max_normal_quantity"] * 50
            )
        elif anomaly_type == "extreme_bulk":
            quantity = random.randint(
                product["max_normal_quantity"] * 50,
                product["max_normal_quantity"] * 200
            )
        elif anomaly_type == "high_value_spike":
            expensive_products = [p for p in PRODUCTS if p["price"] > 80]
            if expensive_products:
                product = random.choice(expensive_products)
            quantity = random.randint(5, 30)
        elif anomaly_type == "rapid_multi_buy":
            quantity = random.randint(
                product["max_normal_quantity"] * 3,
                product["max_normal_quantity"] * 15
            )
        else:
            quantity = product["max_normal_quantity"] * 20

        total = round(quantity * product["price"], 2)

        return {
            "customer_id": customer["id"],
            "customer_name": customer["name"],
            "customer_region": customer["region"],
            "customer_city": customer["city"],
            "account_type": customer["account_type"],
            "product_id": product["id"],
            "product_name": product["name"],
            "product_category": product["category"],
            "unit_price": product["price"],
            "quantity": quantity,
            "order_total": total,
            "is_generated_anomaly": True,
            "anomaly_type": anomaly_type,
        }

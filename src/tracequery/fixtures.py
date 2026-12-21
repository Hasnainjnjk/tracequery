"""Seeded synthetic commerce data and an independent Python result oracle."""

import hashlib
import json
import random
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from .catalog import SCHEMA

VARIANTS = {
    "standard": "Ordinary commerce sample",
    "split-payments": "One order can have multiple captured payments",
    "pending-refunds": "Unsettled refunds must not reduce net cash",
    "no-sales": "No eligible sales; zero and null denominators differ",
}


def records(variant="standard", seed=41):
    if variant not in VARIANTS:
        raise ValueError("Unknown synthetic snapshot")
    rng = random.Random(seed)
    data = {table: [] for table in SCHEMA}
    countries = ["Pakistan", "Germany", "Canada", "United Kingdom", "United States"]
    names = [
        "Field notebook",
        "Desk lamp",
        "Travel mug",
        "Cable kit",
        "Canvas tote",
        "Studio headphones",
        "Pocket journal",
        "Monitor stand",
        "Wireless mouse",
        "Desk mat",
        "USB hub",
        "Reading light",
    ]
    data["customers"] = [
        {
            "customer_id": i,
            "country": countries[(i - 1) % 5],
            "segment": "business" if i % 4 == 0 else "consumer",
        }
        for i in range(1, 181)
    ]
    data["products"] = [
        {
            "product_id": i + 1,
            "name": name,
            "category": ["Stationery", "Workspace", "Accessories"][i % 3],
        }
        for i, name in enumerate(names)
    ]
    for order_id in range(1, 541):
        month = 7 + (order_id - 1) // 90
        status = (
            "cancelled"
            if order_id % 13 == 0
            else "pending"
            if order_id % 17 == 0
            else "paid"
            if order_id % 3 == 0
            else "completed"
        )
        if variant == "no-sales":
            status = "cancelled"
        data["orders"].append(
            {
                "order_id": order_id,
                "customer_id": rng.randint(1, 180),
                "ordered_at": f"2025-{month:02d}-{1 + (order_id % 28):02d}",
                "status": status,
            }
        )
        total = 0
        for _ in range(rng.randint(1, 4)):
            product_id, quantity = rng.randint(1, 12), rng.randint(1, 4)
            price = 650 + product_id * 315
            data["order_items"].append(
                {
                    "item_id": len(data["order_items"]) + 1,
                    "order_id": order_id,
                    "product_id": product_id,
                    "quantity": quantity,
                    "unit_price_cents": price,
                }
            )
            total += price * quantity
        captured = status in ("paid", "completed")
        parts = (
            [total // 2, total - total // 2]
            if variant == "split-payments" and order_id % 2 == 0
            else [total]
        )
        for part_index, part in enumerate(parts):
            payment_id = len(data["payments"]) + 1
            data["payments"].append(
                {
                    "payment_id": payment_id,
                    "order_id": order_id,
                    "amount_cents": part,
                    "status": "captured" if captured else "pending",
                }
            )
            if captured and order_id % 7 == 0:
                refund_amount = (
                    total // 5 - sum(previous // 5 for previous in parts[:part_index])
                    if part_index == len(parts) - 1
                    else part // 5
                )
                data["refunds"].append(
                    {
                        "refund_id": len(data["refunds"]) + 1,
                        "payment_id": payment_id,
                        "amount_cents": refund_amount,
                        "status": "settled",
                    }
                )
            if captured and (order_id % 11 == 0 or variant == "pending-refunds"):
                data["refunds"].append(
                    {
                        "refund_id": len(data["refunds"]) + 1,
                        "payment_id": payment_id,
                        "amount_cents": part // 10,
                        "status": "pending",
                    }
                )
    return data


def fingerprint(data):
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def create_snapshot(path: Path, variant="standard", seed=41):
    data = records(variant, seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as con:
        for table, columns in SCHEMA.items():
            definitions = ", ".join(
                f'"{column}" {kind} NOT NULL' for column, kind in columns.items()
            )
            con.execute(f'CREATE TABLE "{table}" ({definitions})')
            marks = ",".join("?" for _ in columns)
            con.executemany(
                f'INSERT INTO "{table}" VALUES ({marks})',
                [tuple(row[column] for column in columns) for row in data[table]],
            )
        for table, column in [
            ("orders", "order_id"),
            ("order_items", "order_id"),
            ("payments", "order_id"),
            ("refunds", "payment_id"),
            ("customers", "customer_id"),
            ("products", "product_id"),
        ]:
            con.execute(f'CREATE INDEX "ix_{table}_{column}" ON "{table}"("{column}")')
        con.commit()
    return fingerprint(data)


def oracle(data, metric_id):
    """Compute expected results without executing SQL or reading catalog query text."""
    eligible = {o["order_id"]: o for o in data["orders"] if o["status"] in ("paid", "completed")}
    customers = {c["customer_id"]: c for c in data["customers"]}
    products = {p["product_id"]: p for p in data["products"]}
    gross, units = defaultdict(int), Counter()
    for row in data["order_items"]:
        if row["order_id"] in eligible:
            gross[row["order_id"]] += row["quantity"] * row["unit_price_cents"]
            units[row["product_id"]] += row["quantity"]
    captured = {
        p["payment_id"]: p
        for p in data["payments"]
        if p["status"] == "captured" and p["order_id"] in eligible
    }
    net, refunded = defaultdict(int), set()
    for payment in captured.values():
        net[payment["order_id"]] += payment["amount_cents"]
    for refund in data["refunds"]:
        if refund["status"] == "settled" and refund["payment_id"] in captured:
            order_id = captured[refund["payment_id"]]["order_id"]
            net[order_id] -= refund["amount_cents"]
            refunded.add(order_id)
    if metric_id == "net_revenue":
        return [[sum(net.values())]]
    if metric_id == "gross_sales":
        return [[sum(gross.values())]]
    if metric_id == "average_order_value":
        return [[sum(gross.values()) / len(gross) if gross else None]]
    if metric_id == "repeat_customers":
        return [
            [
                sum(
                    count >= 2
                    for count in Counter(o["customer_id"] for o in eligible.values()).values()
                )
            ]
        ]
    if metric_id == "refund_rate":
        return [[len(refunded) / len(net) if net else None]]
    if metric_id == "top_products":
        return [
            [products[key]["name"], value]
            for key, value in sorted(units.items(), key=lambda x: (-x[1], x[0]))[:5]
        ]
    if metric_id == "order_status":
        return [list(x) for x in sorted(Counter(o["status"] for o in data["orders"]).items())]
    if metric_id == "monthly_net_revenue":
        months = defaultdict(int)
        for order_id, amount in net.items():
            months[eligible[order_id]["ordered_at"][:7]] += amount
        return [[month, amount] for month, amount in sorted(months.items())]
    if metric_id == "country_sales":
        countries = defaultdict(int)
        for order_id, amount in gross.items():
            countries[customers[eligible[order_id]["customer_id"]]["country"]] += amount
        return [
            [country, amount]
            for country, amount in sorted(countries.items(), key=lambda x: (-x[1], x[0]))
        ]
    raise ValueError("Unknown metric")

"""The semantic contract is explicit; 'revenue' alone is deliberately ambiguous."""

from dataclasses import asdict, dataclass

SCHEMA = {
    "customers": {"customer_id": "INTEGER", "country": "TEXT", "segment": "TEXT"},
    "products": {"product_id": "INTEGER", "name": "TEXT", "category": "TEXT"},
    "orders": {
        "order_id": "INTEGER",
        "customer_id": "INTEGER",
        "ordered_at": "TEXT",
        "status": "TEXT",
    },
    "order_items": {
        "item_id": "INTEGER",
        "order_id": "INTEGER",
        "product_id": "INTEGER",
        "quantity": "INTEGER",
        "unit_price_cents": "INTEGER",
    },
    "payments": {
        "payment_id": "INTEGER",
        "order_id": "INTEGER",
        "amount_cents": "INTEGER",
        "status": "TEXT",
    },
    "refunds": {
        "refund_id": "INTEGER",
        "payment_id": "INTEGER",
        "amount_cents": "INTEGER",
        "status": "TEXT",
    },
}

GROSS = """WITH gross AS (
 SELECT o.order_id, o.customer_id, o.ordered_at,
 SUM(i.quantity * i.unit_price_cents) AS gross_cents
 FROM orders o JOIN order_items i ON i.order_id = o.order_id
 WHERE o.status IN ('paid', 'completed')
 GROUP BY o.order_id, o.customer_id, o.ordered_at
) """

NET = """WITH captured AS (
 SELECT o.order_id, o.ordered_at, SUM(p.amount_cents) AS captured_cents
 FROM orders o JOIN payments p ON p.order_id = o.order_id
 WHERE o.status IN ('paid', 'completed') AND p.status = 'captured'
 GROUP BY o.order_id, o.ordered_at
), settled AS (
 SELECT p.order_id, SUM(r.amount_cents) AS refund_cents
 FROM payments p JOIN refunds r ON r.payment_id = p.payment_id
 WHERE p.status = 'captured' AND r.status = 'settled'
 GROUP BY p.order_id
), net AS (
 SELECT c.order_id, c.ordered_at, c.captured_cents - COALESCE(s.refund_cents, 0) AS net_cents
 FROM captured c LEFT JOIN settled s ON s.order_id = c.order_id
) """


@dataclass(frozen=True)
class Metric:
    id: str
    name: str
    definition: str
    question: str
    sql: str
    unit: str = "count"
    chart: str = "number"


METRICS = [
    Metric(
        "monthly_net_revenue",
        "Monthly net revenue",
        "Captured payments less settled refunds, by order month. Only paid/completed orders; cash proxy, not accounting revenue recognition.",
        "What is net revenue by month?",
        NET
        + "SELECT substr(ordered_at, 1, 7) AS month, SUM(net_cents) AS net_revenue_cents FROM net GROUP BY 1 ORDER BY 1",
        "cents",
        "bar",
    ),
    Metric(
        "net_revenue",
        "Net revenue",
        "Captured cash less settled refunds for paid/completed orders. Pending payments and refunds do not count.",
        "What is total net revenue?",
        NET + "SELECT COALESCE(SUM(net_cents), 0) AS net_revenue_cents FROM net",
        "cents",
    ),
    Metric(
        "gross_sales",
        "Gross merchandise sales",
        "Sum quantity times unit price for items on paid/completed orders; excludes cancelled/pending orders. Before refunds.",
        "What are gross merchandise sales?",
        GROSS + "SELECT COALESCE(SUM(gross_cents), 0) AS gross_sales_cents FROM gross",
        "cents",
    ),
    Metric(
        "average_order_value",
        "Average order value",
        "Gross merchandise sales divided by the count of paid/completed orders with items. Null when no eligible orders exist.",
        "What is the average order value?",
        GROSS + "SELECT AVG(gross_cents) AS average_order_value_cents FROM gross",
        "cents",
    ),
    Metric(
        "top_products",
        "Top products by units",
        "Five products with the most units on paid/completed orders. Break ties by product ID.",
        "Which products sold the most units?",
        "SELECT p.name AS product, SUM(i.quantity) AS units FROM order_items i JOIN orders o ON o.order_id=i.order_id JOIN products p ON p.product_id=i.product_id WHERE o.status IN ('paid','completed') GROUP BY p.product_id, p.name ORDER BY units DESC, p.product_id LIMIT 5",
        "count",
        "bar",
    ),
    Metric(
        "repeat_customers",
        "Repeat customers",
        "Number of customers with at least two distinct paid/completed orders. Count customers once.",
        "How many repeat customers do we have?",
        "SELECT COUNT(*) AS repeat_customers FROM (SELECT customer_id FROM orders WHERE status IN ('paid','completed') GROUP BY customer_id HAVING COUNT(DISTINCT order_id) >= 2)",
    ),
    Metric(
        "refund_rate",
        "Refunded order rate",
        "Distinct captured paid/completed orders with at least one settled refund divided by all captured eligible orders. Null when denominator is zero.",
        "What is the refunded order rate?",
        "SELECT 1.0 * COUNT(DISTINCT CASE WHEN r.status='settled' THEN o.order_id END) / NULLIF(COUNT(DISTINCT o.order_id),0) AS refund_rate FROM orders o JOIN payments p ON p.order_id=o.order_id AND p.status='captured' LEFT JOIN refunds r ON r.payment_id=p.payment_id WHERE o.status IN ('paid','completed')",
        "ratio",
    ),
    Metric(
        "country_sales",
        "Gross sales by country",
        "Gross merchandise sales for eligible orders grouped by the customer's country. Country is a synthetic dimension.",
        "Show gross sales by country",
        GROSS
        + "SELECT c.country, SUM(g.gross_cents) AS gross_sales_cents FROM gross g JOIN customers c ON c.customer_id=g.customer_id GROUP BY c.country ORDER BY gross_sales_cents DESC, c.country",
        "cents",
        "bar",
    ),
    Metric(
        "order_status",
        "Order status mix",
        "All orders grouped by recorded status, including pending/cancelled. No customer or item joins.",
        "Show the order status breakdown",
        "SELECT status, COUNT(*) AS orders FROM orders GROUP BY status ORDER BY status",
        "count",
        "bar",
    ),
]
BY_ID = {metric.id: metric for metric in METRICS}


def public_catalog():
    return {
        "metrics": [asdict(metric) for metric in METRICS],
        "tables": SCHEMA,
        "relationships": [
            "orders.customer_id -> customers.customer_id",
            "order_items.order_id -> orders.order_id",
            "order_items.product_id -> products.product_id",
            "payments.order_id -> orders.order_id",
            "refunds.payment_id -> payments.payment_id",
        ],
        "conventions": [
            "All monetary columns are integer cents in synthetic USD.",
            "Dates refer to order placement, not payment settlement.",
            "One-to-many item, payment and refund joins can multiply amounts.",
            "The word revenue needs a gross/net definition.",
        ],
    }

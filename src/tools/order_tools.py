"""
order_tools.py — eComBot order tools (Day 03 → Day 04 upgrade)
--------------------------------------------------------------
Each function is a plain Python callable with type hints and a docstring.
ADK auto-generates the JSON schema — no decorator is needed.

Day 03 (mock): functions use MOCK_ORDERS / MOCK_PRODUCTS dicts.
Day 04 (live):  functions try PostgreSQL first; fall back to mock if DB
                is unavailable (SESSION_BACKEND=memory or no Docker).

Tool surface:
  get_order_status   — look up an order by ID; writes last_order_id to state.
  cancel_order       — cancel a confirmed/processing order.
  lookup_product     — search the product catalog by name, category, budget.
  save_customer_name — write the customer's name to session state.
  get_session_summary — read stored state and return a summary dict.

Passed directly to LlmAgent(tools=[...]) in support_agent.py.
"""

import logging
from typing import Any

from google.adk.tools import ToolContext

log = logging.getLogger(__name__)

# ── Mock data (Day 03 baseline / offline fallback) ─────────────────────────

MOCK_ORDERS: dict[str, dict[str, Any]] = {
    "ORD-001": {
        "order_id": "ORD-001",
        "status": "Shipped",
        "eta": "5 Jul 2026",
        "carrier": "BlueDart",
        "items": ["Samsung Galaxy A55 (6GB/128GB)"],
        "total": "₹32,999",
    },
    "ORD-002": {
        "order_id": "ORD-002",
        "status": "Processing",
        "eta": "7 Jul 2026",
        "carrier": "DTDC",
        "items": ["Xiaomi Redmi Note 13 (8GB/256GB)"],
        "total": "₹18,999",
    },
    "ORD-003": {
        "order_id": "ORD-003",
        "status": "Delivered",
        "eta": "Already delivered",
        "carrier": "FedEx",
        "items": ["Sony Bravia 43\" 4K TV", "HDMI Cable 2m"],
        "total": "₹42,499",
    },
    "ORD-004": {
        "order_id": "ORD-004",
        "status": "Confirmed",
        "eta": "10 Jul 2026",
        "carrier": "Delhivery",
        "items": ["boAt Rockerz 450 Headphones"],
        "total": "₹1,299",
    },
}

MOCK_PRODUCTS: list[dict[str, Any]] = [
    {
        "product_id": "PROD-001",
        "name": "Samsung Galaxy A55",
        "category": "smartphone",
        "price": 32999,
        "specs": "6.6-inch AMOLED, 6GB/128GB, 50MP camera, 5000mAh",
        "warranty": "1 year manufacturer warranty",
        "in_stock": True,
    },
    {
        "product_id": "PROD-002",
        "name": "Xiaomi Redmi Note 13",
        "category": "smartphone",
        "price": 18999,
        "specs": "6.67-inch AMOLED, 8GB/256GB, 108MP camera, 5000mAh",
        "warranty": "1 year manufacturer warranty",
        "in_stock": True,
    },
    {
        "product_id": "PROD-003",
        "name": "OnePlus Nord CE 3 Lite",
        "category": "smartphone",
        "price": 16999,
        "specs": "6.72-inch LCD, 8GB/128GB, 108MP camera, 5000mAh",
        "warranty": "1 year manufacturer warranty",
        "in_stock": True,
    },
    {
        "product_id": "PROD-004",
        "name": "Sony Bravia 43\" 4K TV",
        "category": "television",
        "price": 38999,
        "specs": "43-inch, 4K UHD, Android TV, Dolby Audio",
        "warranty": "2 years manufacturer warranty",
        "in_stock": True,
    },
    {
        "product_id": "PROD-005",
        "name": "Skyworth 32\" HD Decoder",
        "category": "decoder",
        "price": 5499,
        "specs": "HD satellite decoder, USB PVR, HDMI output",
        "warranty": "1 year manufacturer warranty",
        "in_stock": False,
    },
    {
        "product_id": "PROD-006",
        "name": "boAt Rockerz 450 Headphones",
        "category": "accessories",
        "price": 1299,
        "specs": "Over-ear Bluetooth, 15hr battery, 40mm drivers",
        "warranty": "1 year manufacturer warranty",
        "in_stock": True,
    },
]

# ── DB helper — returns None if PostgreSQL is unavailable ──────────────────

def _db_available() -> bool:
    try:
        from src.services.db import check_connection
        return check_connection()
    except Exception:
        return False


# ── Tools ──────────────────────────────────────────────────────────────────


def get_order_status(order_id: str, tool_context: ToolContext) -> dict[str, Any]:
    """
    Look up the status of an order by its order ID.

    Uses PostgreSQL when available (Day 04+); falls back to mock data
    automatically if the database is not running (SESSION_BACKEND=memory).

    Args:
        order_id: The order reference number, e.g. "ORD-001".
        tool_context: ADK tool context for writing session state.

    Returns:
        A dict with order_id, status, eta, carrier, items, and total.
        On error, returns {"error": "<reason>"}.
    """
    if not order_id or not order_id.upper().startswith("ORD-"):
        return {"error": "Invalid order ID format. Order IDs look like ORD-001."}

    oid = order_id.strip().upper()

    # ── Try PostgreSQL first ───────────────────────────────────────────────
    if _db_available():
        try:
            from src.services.db import query_all, query_one
            row = query_one(
                "SELECT order_id, customer_name, status, carrier, eta, total_inr "
                "FROM orders WHERE order_id = %s",
                (oid,),
            )
            if row is None:
                return {"error": f"Order {oid} was not found."}

            items = query_all(
                "SELECT product_name, quantity FROM order_items WHERE order_id = %s",
                (oid,),
            )
            tool_context.state["last_order_id"] = oid
            tool_context.state["customer_name"] = tool_context.state.get(
                "customer_name", row["customer_name"]
            )
            return {
                "order_id": row["order_id"],
                "status": row["status"],
                "eta": row["eta"],
                "carrier": row["carrier"],
                "items": [f"{i['product_name']} x{i['quantity']}" for i in items],
                "total": f"₹{float(row['total_inr']):,.2f}",
            }
        except Exception as exc:
            log.warning("DB order lookup failed, using mock: %s", exc)

    # ── Mock fallback ──────────────────────────────────────────────────────
    order = MOCK_ORDERS.get(oid)
    if order is None:
        return {"error": f"Order {oid} was not found."}
    tool_context.state["last_order_id"] = oid
    return order


def cancel_order(order_id: str, tool_context: ToolContext) -> dict[str, Any]:
    """
    Cancel an order. Only 'Confirmed' or 'Processing' orders can be cancelled.

    Resolves "current" as a shorthand for the last order in session state.

    Args:
        order_id: The order reference number, or "current" to use the session value.
        tool_context: ADK tool context for reading/writing session state.

    Returns:
        A dict with order_id and confirmation_message on success.
        On error, returns {"error": "<reason>"}.
    """
    # Resolve "current" shorthand
    if not order_id or order_id.strip().lower() in ("", "current"):
        order_id = tool_context.state.get("last_order_id", "")
    if not order_id:
        return {"error": "No order ID provided. Please specify an order reference."}

    if not order_id.upper().startswith("ORD-"):
        return {"error": "Invalid order ID format. Order IDs look like ORD-001."}

    oid = order_id.strip().upper()

    # ── Try PostgreSQL first ───────────────────────────────────────────────
    if _db_available():
        try:
            from src.services.db import execute, query_one
            row = query_one(
                "SELECT order_id, status FROM orders WHERE order_id = %s", (oid,)
            )
            if row is None:
                return {"error": f"Order {oid} was not found."}
            if row["status"] not in ("Confirmed", "Processing"):
                return {
                    "error": (
                        f"Order {oid} cannot be cancelled — "
                        f"it is already '{row['status']}'."
                    )
                }
            execute(
                "UPDATE orders SET status = 'Cancelled' WHERE order_id = %s", (oid,)
            )
            tool_context.state["cancelled_order_id"] = oid
            return {
                "order_id": oid,
                "confirmation_message": (
                    f"Order {oid} has been successfully cancelled. "
                    "A refund will be processed within 5–7 business days."
                ),
            }
        except Exception as exc:
            log.warning("DB cancel failed, using mock: %s", exc)

    # ── Mock fallback ──────────────────────────────────────────────────────
    order = MOCK_ORDERS.get(oid)
    if order is None:
        return {"error": f"Order {oid} was not found."}
    cancellable_statuses = {"Confirmed", "Processing"}
    if order["status"] not in cancellable_statuses:
        return {
            "error": (
                f"Order {order['order_id']} cannot be cancelled — "
                f"it is already '{order['status']}'."
            )
        }
    tool_context.state["cancelled_order_id"] = oid
    return {
        "order_id": oid,
        "confirmation_message": (
            f"Order {oid} has been successfully cancelled. "
            "A refund will be processed within 5–7 business days."
        ),
    }


def lookup_product(
    query: str = "",
    category: str = "",
    max_budget: int = 0,
) -> dict[str, Any]:
    """
    Search the product catalog by name keyword, category, or budget.

    Uses PostgreSQL when available (Day 04+); falls back to mock data.

    Args:
        query: Keyword to match against product names (case-insensitive).
        category: Filter by category — smartphone, television, decoder, accessories.
        max_budget: Maximum price in INR; 0 means no limit.

    Returns:
        {"products": [...]} on success, or {"error": "..."} if nothing found.
    """
    # ── Try PostgreSQL first ───────────────────────────────────────────────
    if _db_available():
        try:
            from src.services.db import query_all
            sql = (
                "SELECT name, price_inr, specs, warranty, in_stock "
                "FROM products WHERE 1=1"
            )
            params: list = []
            if category:
                sql += " AND LOWER(category) = LOWER(%s)"
                params.append(category)
            if max_budget > 0:
                sql += " AND price_inr <= %s"
                params.append(max_budget)
            if query:
                sql += " AND LOWER(name) LIKE LOWER(%s)"
                params.append(f"%{query}%")
            sql += " ORDER BY price_inr ASC"
            rows = query_all(sql, params or None)
            if not rows:
                return {"error": "No products found matching your search criteria."}
            return {
                "products": [
                    {
                        "name": r["name"],
                        "price": f"₹{float(r['price_inr']):,.0f}",
                        "specs": r["specs"],
                        "warranty": r["warranty"],
                        "in_stock": r["in_stock"],
                    }
                    for r in rows
                ]
            }
        except Exception as exc:
            log.warning("DB product lookup failed, using mock: %s", exc)

    # ── Mock fallback ──────────────────────────────────────────────────────
    results = list(MOCK_PRODUCTS)
    if category:
        results = [p for p in results if p["category"].lower() == category.lower()]
    if max_budget > 0:
        results = [p for p in results if p["price"] <= max_budget]
    if query:
        q = query.lower()
        results = [p for p in results if q in p["name"].lower()]
    if not results:
        return {"error": "No products found matching your search criteria."}
    return {
        "products": [
            {
                "name": p["name"],
                "price": f"₹{p['price']:,}",
                "specs": p["specs"],
                "warranty": p["warranty"],
                "in_stock": p["in_stock"],
            }
            for p in results
        ]
    }


def save_customer_name(name: str, tool_context: ToolContext) -> dict[str, str]:
    """
    Save the customer's name to the session so it can be used in later turns.

    Args:
        name: The customer's first name or full name.
        tool_context: ADK tool context for writing session state.

    Returns:
        {"saved": "true", "name": "<name>"}
    """
    tool_context.state["customer_name"] = name.strip()
    return {"saved": "true", "name": name.strip()}


def get_session_summary(tool_context: ToolContext) -> dict[str, Any]:
    """
    Return a summary of what is known about the current session — customer name,
    last order looked up, and any cancelled order.

    Args:
        tool_context: ADK tool context for reading session state.

    Returns:
        A dict with customer_name, last_order_id, and cancelled_order_id
        (each is None if not yet set in this session).
    """
    return {
        "customer_name": tool_context.state.get("customer_name"),
        "last_order_id": tool_context.state.get("last_order_id"),
        "cancelled_order_id": tool_context.state.get("cancelled_order_id"),
    }

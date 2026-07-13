"""
orders_server.py — eComBot FastMCP Orders Server (Day 08)
==========================================================
Exposes order-management tools over FastMCP (Streamable HTTP).
Run as a standalone process:
    python -m src.services.mcp_servers.orders_server

Connects on http://127.0.0.1:8760/mcp by default.

Tools:
  get_order_status(order_id)     → status, ETA, carrier, items, total
  get_order_details(order_id)    → full order record including items
  cancel_order(order_id, confirmed) → cancel a cancellable order
"""

import os
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

from mcp.server.fastmcp import FastMCP

HOST = os.getenv("ORDERS_SERVER_HOST", "127.0.0.1")
PORT = int(os.getenv("ORDERS_SERVER_PORT", "8760"))

mcp = FastMCP("ecombot-orders", log_level="WARNING", host=HOST, port=PORT)

# ── Mock order data (mirrors init_db.sql) ─────────────────────────────────
_ORDERS: dict[str, dict] = {
    "ORD-001": {
        "order_id": "ORD-001", "customer_name": "Priya Sharma",
        "status": "Shipped", "carrier": "BlueDart", "eta": "8 Jul 2026",
        "items": ["Samsung Galaxy A55 (6GB/128GB) x1"], "total": "₹32,999",
    },
    "ORD-002": {
        "order_id": "ORD-002", "customer_name": "Ravi Patel",
        "status": "Processing", "carrier": "DTDC", "eta": "10 Jul 2026",
        "items": ["Xiaomi Redmi Note 13 (8GB/256GB) x1"], "total": "₹18,999",
    },
    "ORD-003": {
        "order_id": "ORD-003", "customer_name": "Aisha Mehta",
        "status": "Delivered", "carrier": "FedEx", "eta": "Already delivered",
        "items": ['Sony Bravia 43" 4K TV x1', "HDMI Cable 2m x1"], "total": "₹42,499",
    },
    "ORD-004": {
        "order_id": "ORD-004", "customer_name": "James Liu",
        "status": "Confirmed", "carrier": "Delhivery", "eta": "12 Jul 2026",
        "items": ["boAt Rockerz 450 Headphones x1"], "total": "₹1,299",
    },
    "ORD-005": {
        "order_id": "ORD-005", "customer_name": "Maria Santos",
        "status": "Cancelled", "carrier": "BlueDart", "eta": "Cancelled",
        "items": ['Skyworth 32" HD Decoder x1'], "total": "₹5,499",
    },
}

_CANCELLABLE = {"Confirmed", "Processing"}


@mcp.tool()
def get_order_status(order_id: str) -> dict:
    """
    Look up the current status of an order by its order ID.

    Args:
        order_id: Order reference in the format ORD-001.

    Returns:
        Order status, ETA, carrier, items, and total — or an error dict.
    """
    if not order_id or not order_id.upper().startswith("ORD-"):
        return {"error": "Invalid order ID format. Use ORD-001 style IDs."}
    order = _ORDERS.get(order_id.strip().upper())
    if not order:
        return {"error": f"Order {order_id.upper()} not found."}
    return order


@mcp.tool()
def get_order_details(order_id: str) -> dict:
    """
    Return full order details including all line items.

    Args:
        order_id: Order reference in the format ORD-001.

    Returns:
        Complete order record or an error dict.
    """
    if not order_id or not order_id.upper().startswith("ORD-"):
        return {"error": "Invalid order ID format."}
    order = _ORDERS.get(order_id.strip().upper())
    if not order:
        return {"error": f"Order {order_id.upper()} not found."}
    return {**order, "item_count": len(order["items"])}


@mcp.tool()
def cancel_order(order_id: str, confirmed: bool = False) -> dict:
    """
    Cancel an order. Only Confirmed or Processing orders can be cancelled.
    Pass confirmed=True after the customer explicitly agrees.

    Args:
        order_id: Order reference in the format ORD-001.
        confirmed: Must be True to actually cancel; prevents accidental cancellation.

    Returns:
        Confirmation dict on success, or error dict.
    """
    if not order_id or not order_id.upper().startswith("ORD-"):
        return {"error": "Invalid order ID format."}
    oid = order_id.strip().upper()
    order = _ORDERS.get(oid)
    if not order:
        return {"error": f"Order {oid} not found."}
    if order["status"] not in _CANCELLABLE:
        return {"error": f"Order {oid} cannot be cancelled — status is '{order['status']}'."}
    if not confirmed:
        return {
            "confirmation_required": True,
            "message": (
                f"Order {oid} ({order['items'][0] if order['items'] else 'item'}) "
                "is about to be cancelled. Call again with confirmed=True to proceed."
            ),
        }
    # Reflect cancellation in the mock store
    _ORDERS[oid] = {**order, "status": "Cancelled", "eta": "Cancelled"}
    return {
        "order_id": oid,
        "cancelled": True,
        "message": f"Order {oid} has been cancelled. Refund within 5–7 business days.",
    }


if __name__ == "__main__":
    print(f"eComBot Orders MCP server → http://{HOST}:{PORT}/mcp")
    mcp.run(transport="streamable-http")

"""
inventory_server.py — eComBot FastMCP Inventory Server (Day 08)
================================================================
Exposes product inventory tools over FastMCP (stdio transport).
The agent spawns this as a subprocess via StdioConnectionParams.

Tools:
  check_stock(product_id)          → stock level and availability
  list_products(category, budget)  → filtered product list
"""

import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("ecombot-inventory", log_level="WARNING")

# ── Mock inventory data ───────────────────────────────────────────────────
_PRODUCTS: dict[str, dict] = {
    "PROD-001": {
        "product_id": "PROD-001", "name": "Samsung Galaxy A55",
        "category": "smartphone", "price_inr": 32999,
        "specs": "6.6\" AMOLED, 6GB/128GB, 50MP, 5000mAh, IP67",
        "warranty": "1 year", "in_stock": True, "stock_qty": 45,
    },
    "PROD-002": {
        "product_id": "PROD-002", "name": "Xiaomi Redmi Note 13",
        "category": "smartphone", "price_inr": 18999,
        "specs": "6.67\" AMOLED 120Hz, 8GB/256GB, 108MP, 5000mAh",
        "warranty": "1 year", "in_stock": True, "stock_qty": 78,
    },
    "PROD-003": {
        "product_id": "PROD-003", "name": "OnePlus Nord CE 3 Lite",
        "category": "smartphone", "price_inr": 16999,
        "specs": "6.72\" LCD 120Hz, 8GB/128GB, 108MP, 5000mAh, 67W",
        "warranty": "1 year", "in_stock": True, "stock_qty": 32,
    },
    "PROD-004": {
        "product_id": "PROD-004", "name": 'Sony Bravia 43" 4K TV',
        "category": "television", "price_inr": 38999,
        "specs": "43\" 4K UHD, Android TV 11, Dolby Audio, HDMI ARC",
        "warranty": "2 years", "in_stock": True, "stock_qty": 12,
    },
    "PROD-005": {
        "product_id": "PROD-005", "name": 'Skyworth 32" HD Decoder',
        "category": "decoder", "price_inr": 5499,
        "specs": "HD satellite, USB PVR, HDMI output, EPG",
        "warranty": "1 year", "in_stock": False, "stock_qty": 0,
    },
    "PROD-006": {
        "product_id": "PROD-006", "name": "boAt Rockerz 450 Headphones",
        "category": "accessories", "price_inr": 1299,
        "specs": "Bluetooth 5.0, 15hr battery, 40mm drivers, foldable",
        "warranty": "1 year", "in_stock": True, "stock_qty": 120,
    },
    "PROD-007": {
        "product_id": "PROD-007", "name": "HDMI Cable 2m (4K)",
        "category": "accessories", "price_inr": 499,
        "specs": "HDMI 2.0, 4K@60Hz, gold-plated, braided nylon, 2m",
        "warranty": "6 months", "in_stock": True, "stock_qty": 250,
    },
    "PROD-008": {
        "product_id": "PROD-008", "name": "Samsung 45W USB-C Charger",
        "category": "accessories", "price_inr": 1899,
        "specs": "45W Super Fast Charge, USB-C PD, Galaxy compatible",
        "warranty": "1 year", "in_stock": True, "stock_qty": 60,
    },
}


@mcp.tool()
def check_stock(product_id: str) -> dict:
    """
    Check the current stock level for a product.

    Args:
        product_id: Product reference such as PROD-001.

    Returns:
        Dict with product name, in_stock flag, stock_qty, and price.
        Returns an error dict if the product is not found.
    """
    if not product_id or not product_id.upper().startswith("PROD-"):
        return {"error": "Invalid product ID format. Use PROD-001 style IDs."}
    prod = _PRODUCTS.get(product_id.strip().upper())
    if not prod:
        return {"error": f"Product {product_id.upper()} not found in inventory."}
    return {
        "product_id": prod["product_id"],
        "name": prod["name"],
        "in_stock": prod["in_stock"],
        "stock_qty": prod["stock_qty"],
        "price": f"₹{prod['price_inr']:,}",
    }


@mcp.tool()
def list_products(category: str = "", max_budget_inr: int = 0) -> dict:
    """
    List available products, optionally filtered by category and budget.

    Args:
        category: One of smartphone, television, decoder, accessories.
        max_budget_inr: Maximum price in INR; 0 means no limit.

    Returns:
        Dict with a products list; each item has name, price, specs, warranty, in_stock.
        Returns an error if no products match.
    """
    results = list(_PRODUCTS.values())
    if category:
        results = [p for p in results if p["category"].lower() == category.lower()]
    if max_budget_inr > 0:
        results = [p for p in results if p["price_inr"] <= max_budget_inr]
    if not results:
        return {"error": "No products found matching those criteria."}
    return {
        "products": [
            {
                "name": p["name"], "price": f"₹{p['price_inr']:,}",
                "specs": p["specs"], "warranty": p["warranty"],
                "in_stock": p["in_stock"],
            }
            for p in sorted(results, key=lambda x: x["price_inr"])
        ]
    }


if __name__ == "__main__":
    # Stdio transport — spawned as a subprocess by the ADK agent
    mcp.run(transport="stdio")

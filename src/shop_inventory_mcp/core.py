"""The shop's questions and answers. The MCP server and the CLI both call this file.

Every query is parameterised and the database is opened read-only, so nothing an
AI sends can change the shop's data.
"""

import difflib
import os
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from . import sample_data

MAX_RESULTS = 50
MAX_DAYS = 365


class ShopError(Exception):
    """A problem the caller can fix. The message says how."""


def db_path() -> Path:
    return Path(os.environ.get("SHOP_DB") or Path.cwd() / "shop.db")


def _query(sql: str, args: tuple = ()) -> list[dict[str, Any]]:
    path = db_path()
    if not path.exists():
        if os.environ.get("SHOP_DB"):
            raise ShopError(f"No database at {path}. Check the SHOP_DB setting.")
        sample_data.create(path)
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(sql, args)]


def _check_range(name: str, value: int, highest: int) -> None:
    if not 1 <= value <= highest:
        raise ShopError(f"{name} must be between 1 and {highest}, got {value}.")


def _check_category(category: str | None) -> str | None:
    if category is None:
        return None
    known = [r["category"] for r in _query("SELECT DISTINCT category FROM products ORDER BY 1")]
    if category.strip().lower() not in known:
        raise ShopError(f"No category '{category}'. Use one of: {', '.join(known)}.")
    return category.strip().lower()


def _period(days: int) -> tuple[str, str]:
    """The last `days` days of recorded sales, so old sample data still works."""
    last = _query("SELECT MAX(sold_on) AS day FROM sales")[0]["day"]
    if last is None:
        raise ShopError("No sales have been recorded yet.")
    start = date.fromisoformat(last) - timedelta(days=days - 1)
    return start.isoformat(), last


def search_products(query: str = "", category: str | None = None, limit: int = 10) -> dict[str, Any]:
    _check_range("limit", limit, MAX_RESULTS)
    category = _check_category(category)
    # Every word must appear, so "tea green" still finds "Green Tea Bags".
    where, args = ["1=1"], []
    for word in query.split():
        where.append("(instr(lower(name), ?) OR instr(lower(sku), ?))")
        args += [word.lower()] * 2
    if category:
        where.append("category = ?")
        args.append(category)
    rows = _query(
        f"SELECT sku, name, category, price, stock FROM products WHERE {' AND '.join(where)} ORDER BY name",
        tuple(args),
    )
    return {"total_matches": len(rows), "products": rows[:limit]}


def get_product(sku: str) -> dict[str, Any]:
    sku = sku.strip().upper()
    rows = _query("SELECT * FROM products WHERE sku = ?", (sku,))
    if not rows:
        known = [r["sku"] for r in _query("SELECT sku FROM products")]
        close = difflib.get_close_matches(sku, known, n=3)
        hint = f"Did you mean {', '.join(close)}?" if close else "Search by name to find the SKU."
        raise ShopError(f"No product with SKU '{sku}'. {hint}")
    product = rows[0]
    start, end = _period(30)
    sold = _query(
        "SELECT COALESCE(SUM(quantity), 0) AS n FROM sales WHERE sku = ? AND sold_on BETWEEN ? AND ?",
        (sku, start, end),
    )[0]["n"]
    product["status"] = _status(product["stock"], product["reorder_level"])
    product["sold_last_30_days"] = sold
    product["days_of_stock_left"] = round(product["stock"] / (sold / 30), 1) if sold else None
    return product


def _status(stock: int, reorder_level: int) -> str:
    if stock == 0:
        return "out of stock"
    return "low stock" if stock <= reorder_level else "in stock"


def low_stock(category: str | None = None) -> dict[str, Any]:
    category = _check_category(category)
    rows = _query(
        """SELECT sku, name, category, stock, reorder_level FROM products
           WHERE stock <= reorder_level AND (? IS NULL OR category = ?)
           ORDER BY CAST(stock AS REAL) / reorder_level, name""",
        (category, category),
    )
    return {"count": len(rows), "products": rows}


def sales_summary(days: int = 30, category: str | None = None) -> dict[str, Any]:
    _check_range("days", days, MAX_DAYS)
    category = _check_category(category)
    start, end = _period(days)
    rows = _query(
        """SELECT s.sku, p.name, p.category, SUM(s.quantity) AS units,
                  SUM(s.quantity * s.unit_price) AS revenue,
                  SUM(s.quantity * (s.unit_price - p.cost)) AS gross_profit
           FROM sales s JOIN products p USING (sku)
           WHERE s.sold_on BETWEEN ? AND ? AND (? IS NULL OR p.category = ?)
           GROUP BY s.sku ORDER BY revenue DESC""",
        (start, end, category, category),
    )
    by_category: dict[str, int] = {}
    for r in rows:
        by_category[r["category"]] = by_category.get(r["category"], 0) + r["revenue"]
    return {
        "from": start,
        "to": end,
        "units": sum(r["units"] for r in rows),
        "revenue": sum(r["revenue"] for r in rows),
        "gross_profit": sum(r["gross_profit"] for r in rows),
        "revenue_by_category": by_category,
        "top_products": [{k: r[k] for k in ("sku", "name", "units", "revenue")} for r in rows[:5]],
    }


def inventory_summary() -> dict[str, Any]:
    return _query(
        """SELECT COUNT(*) AS products, SUM(stock) AS units, SUM(stock * cost) AS value_at_cost,
                  SUM(stock * price) AS value_at_price, SUM(stock = 0) AS out_of_stock,
                  SUM(stock > 0 AND stock <= reorder_level) AS low_stock
           FROM products"""
    )[0]

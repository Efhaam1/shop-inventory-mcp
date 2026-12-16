"""Creates shop.db with made-up products and 90 days of made-up sales."""

import os
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

LAST_DAY = date(2026, 12, 15)
DAYS = 90

# sku, name, category, price (PKR), cost (PKR), stock, reorder level, average sold per day
PRODUCTS = [
    ("GRO-001", "Basmati Rice 5kg", "grocery", 2150, 1870, 42, 15, 2.1),
    ("GRO-002", "Wheat Flour 10kg", "grocery", 1480, 1330, 9, 20, 2.8),
    ("GRO-003", "Cooking Oil 1L", "grocery", 560, 505, 64, 30, 4.2),
    ("GRO-004", "Sugar 1kg", "grocery", 165, 148, 120, 40, 6.0),
    ("GRO-005", "Black Tea 450g", "grocery", 890, 775, 11, 12, 1.6),
    ("GRO-006", "Red Lentils 1kg", "grocery", 340, 290, 38, 15, 1.4),
    ("GRO-007", "Chickpeas 1kg", "grocery", 420, 360, 27, 12, 0.9),
    ("GRO-008", "Iodised Salt 800g", "grocery", 70, 52, 85, 25, 2.2),
    ("DAI-001", "Milk 1L", "dairy", 290, 268, 18, 40, 11.0),
    ("DAI-002", "Yogurt 500g", "dairy", 210, 180, 22, 15, 3.4),
    ("DAI-003", "Butter 200g", "dairy", 480, 420, 14, 10, 1.1),
    ("DAI-004", "Cheddar Slices 10pk", "dairy", 620, 540, 0, 8, 0.8),
    ("BEV-001", "Mineral Water 1.5L", "beverages", 110, 82, 96, 48, 7.5),
    ("BEV-002", "Cola 1.5L", "beverages", 230, 198, 51, 24, 4.6),
    ("BEV-003", "Mango Juice 1L", "beverages", 310, 262, 19, 18, 1.9),
    ("BEV-004", "Green Tea Bags 30pk", "beverages", 450, 375, 16, 8, 0.6),
    ("SNK-001", "Salted Crisps 60g", "snacks", 100, 78, 140, 50, 8.3),
    ("SNK-002", "Chocolate Biscuits", "snacks", 150, 121, 33, 35, 5.1),
    ("SNK-003", "Roasted Peanuts 200g", "snacks", 260, 205, 24, 12, 1.2),
    ("SNK-004", "Milk Chocolate Bar", "snacks", 220, 180, 47, 20, 3.0),
    ("HOU-001", "Dish Soap 500ml", "household", 320, 265, 29, 12, 1.5),
    ("HOU-002", "Laundry Powder 1kg", "household", 640, 555, 6, 10, 1.3),
    ("HOU-003", "Bin Bags 20pk", "household", 280, 215, 31, 10, 0.7),
    ("HOU-004", "Tissue Box 150pk", "household", 190, 152, 44, 20, 2.5),
    ("HOU-005", "LED Bulb 12W", "household", 350, 270, 3, 12, 0.9),
    ("PER-001", "Bath Soap 4pk", "personal care", 520, 446, 26, 12, 1.7),
    ("PER-002", "Shampoo 200ml", "personal care", 495, 415, 13, 10, 1.0),
    ("PER-003", "Toothpaste 120g", "personal care", 275, 226, 35, 15, 1.8),
    ("PER-004", "Hand Sanitiser 100ml", "personal care", 180, 128, 52, 10, 0.2),
    ("PER-005", "Razor 5pk", "personal care", 390, 310, 17, 8, 0.4),
]

SCHEMA = """
CREATE TABLE products (
    sku TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    price INTEGER NOT NULL,
    cost INTEGER NOT NULL,
    stock INTEGER NOT NULL CHECK (stock >= 0),
    reorder_level INTEGER NOT NULL
);
CREATE TABLE sales (
    id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES products(sku),
    sold_on TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price INTEGER NOT NULL
);
CREATE INDEX sales_by_day ON sales (sold_on, sku);
"""


def create(path: Path) -> None:
    """Build the database at path. The fixed seed gives the same data every time."""
    rng = random.Random(64)
    # Build in a temporary file, then move it, so a reader never sees half a database.
    building = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    building.unlink(missing_ok=True)
    db = sqlite3.connect(building)
    try:
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO products VALUES (?,?,?,?,?,?,?)", [p[:7] for p in PRODUCTS])
        for back in range(DAYS - 1, -1, -1):
            day = LAST_DAY - timedelta(days=back)
            busy = 1.35 if day.weekday() >= 5 else 0.9
            for sku, _, _, price, _, _, _, per_day in PRODUCTS:
                sold = round(rng.gauss(per_day * busy, per_day * 0.4 + 0.3))
                if sold > 0:
                    db.execute(
                        "INSERT INTO sales (sku, sold_on, quantity, unit_price) VALUES (?,?,?,?)",
                        (sku, day.isoformat(), sold, price),
                    )
        db.commit()
    finally:
        db.close()
    building.replace(path)

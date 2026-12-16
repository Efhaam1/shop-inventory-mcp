import sqlite3

import pytest

from shop_inventory_mcp import core


def test_search_matches_every_word_in_any_order():
    found = core.search_products("tea green")
    assert [p["name"] for p in found["products"]] == ["Green Tea Bags 30pk"]


def test_search_reports_total_even_when_limited():
    found = core.search_products(limit=3)
    assert len(found["products"]) == 3
    assert found["total_matches"] == 30


@pytest.mark.parametrize("text", ["%", "_", "' OR 1=1 --", "'; DROP TABLE products; --"])
def test_search_treats_sql_as_plain_text(text):
    assert core.search_products(text)["total_matches"] == 0
    assert core.inventory_summary()["products"] == 30


def test_wrong_sku_suggests_the_right_one():
    with pytest.raises(core.ShopError, match="Did you mean GRO-002"):
        core.get_product("gro-02")


def test_low_stock_puts_out_of_stock_first_and_includes_the_boundary(shop_db):
    with sqlite3.connect(shop_db) as db:
        db.execute("UPDATE products SET stock = reorder_level WHERE sku = 'GRO-001'")
    low = core.low_stock()
    assert low["products"][0]["stock"] == 0
    assert "GRO-001" in [p["sku"] for p in low["products"]]


def test_sales_summary_matches_hand_worked_numbers(shop_db):
    with sqlite3.connect(shop_db) as db:
        db.execute("DELETE FROM sales")
        db.executemany(
            "INSERT INTO sales (sku, sold_on, quantity, unit_price) VALUES (?,?,?,?)",
            [("DAI-001", "2026-12-15", 2, 290), ("GRO-004", "2026-12-09", 3, 165), ("GRO-004", "2026-12-08", 99, 165)],
        )
    week = core.sales_summary(days=7)
    assert (week["from"], week["to"]) == ("2026-12-09", "2026-12-15")
    assert week["units"] == 5
    assert week["revenue"] == 2 * 290 + 3 * 165
    assert week["gross_profit"] == 2 * (290 - 268) + 3 * (165 - 148)


def test_product_that_never_sold_has_no_days_left(shop_db):
    with sqlite3.connect(shop_db) as db:
        db.execute("DELETE FROM sales WHERE sku = 'PER-005'")
    assert core.get_product("PER-005")["days_of_stock_left"] is None


@pytest.mark.parametrize("days", [0, -1, 366])
def test_bad_day_range_is_refused(days):
    with pytest.raises(core.ShopError, match="between 1 and 365"):
        core.sales_summary(days)


def test_database_is_opened_read_only():
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        core._query("UPDATE products SET price = 1")


def test_missing_configured_database_is_an_error_not_sample_data(tmp_path, monkeypatch):
    monkeypatch.setenv("SHOP_DB", str(tmp_path / "typo.db"))
    with pytest.raises(core.ShopError, match="Check the SHOP_DB setting"):
        core.inventory_summary()

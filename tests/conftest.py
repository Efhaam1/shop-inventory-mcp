import pytest

from shop_inventory_mcp import sample_data


@pytest.fixture(autouse=True)
def shop_db(tmp_path, monkeypatch):
    path = tmp_path / "shop.db"
    sample_data.create(path)
    monkeypatch.setenv("SHOP_DB", str(path))
    return path

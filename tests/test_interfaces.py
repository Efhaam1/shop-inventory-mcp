"""Both front doors, tested the way an AI agent uses them."""

import json
import os
import subprocess
import sys

import pytest
from mcp import Client, StdioServerParameters, stdio_client

from shop_inventory_mcp.server import mcp


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "shop_inventory_mcp.cli", *args], capture_output=True, text=True, encoding="utf-8"
    )


async def test_server_lists_five_read_only_tools():
    async with Client(mcp) as client:
        tools = (await client.list_tools()).tools
    assert sorted(t.name for t in tools) == [
        "get_inventory_summary",
        "get_product",
        "get_sales_summary",
        "list_low_stock",
        "search_products",
    ]
    assert all(t.annotations.read_only_hint and t.description for t in tools)


async def test_server_works_as_a_separate_program(shop_db):
    """Starts the real server process and talks to it over stdio, like Claude Desktop does."""
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "shop_inventory_mcp.server"], env={**os.environ, "SHOP_DB": str(shop_db)}
    )
    async with Client(stdio_client(params)) as client:
        result = await client.call_tool("get_product", {"sku": "DAI-001"})
    assert result.structured_content["name"] == "Milk 1L"


@pytest.mark.parametrize(
    ("tool", "arguments", "message"),
    [
        ("get_product", {"sku": "NOPE-1"}, "No product with SKU"),
        ("list_low_stock", {"category": "toys"}, "Use one of: beverages"),
        ("get_sales_summary", {"days": 0}, "greater than or equal to 1"),
        ("get_product", {}, "required"),
    ],
)
async def test_bad_input_gives_the_ai_a_readable_error(tool, arguments, message):
    async with Client(mcp) as client:
        result = await client.call_tool(tool, arguments)
    assert result.is_error
    assert message in result.content[0].text


@pytest.mark.parametrize(
    ("tool", "arguments", "command"),
    [
        ("search_products", {"query": "tea"}, ["search", "tea"]),
        ("get_product", {"sku": "DAI-001"}, ["product", "DAI-001"]),
        ("list_low_stock", {"category": "dairy"}, ["low-stock", "--category", "dairy"]),
        ("get_sales_summary", {"days": 7}, ["sales", "--days", "7"]),
        ("get_inventory_summary", {}, ["inventory"]),
    ],
)
async def test_mcp_and_cli_give_the_same_answer(tool, arguments, command):
    async with Client(mcp) as client:
        over_mcp = (await client.call_tool(tool, arguments)).structured_content
    over_cli = run_cli(*command, "--json")
    assert over_cli.returncode == 0
    assert json.loads(over_cli.stdout) == over_mcp


def test_cli_failure_is_visible_to_scripts():
    result = run_cli("product", "NOPE-1", "--json")
    assert result.returncode == 1
    assert result.stdout == ""
    assert "No product with SKU" in result.stderr

"""MCP server: the shop's questions as tools any MCP app can use."""

from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from . import core

mcp = MCPServer(
    "shop-inventory",
    instructions="Answers questions about one shop's stock and sales. Read-only. All money is in PKR.",
)

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
Category = Annotated[
    str | None,
    Field(description="grocery, dairy, beverages, snacks, household or personal care. Omit for all."),
]


def answer(question, *args) -> dict[str, Any]:
    """Run a core function. Problems the AI can fix go back to it as a readable message."""
    try:
        return question(*args)
    except core.ShopError as error:
        raise ToolError(str(error)) from error


@mcp.tool(annotations=READ_ONLY)
def search_products(
    query: Annotated[str, Field(max_length=100, description="Words from the name or SKU, e.g. 'green tea'.")] = "",
    category: Category = None,
    limit: Annotated[int, Field(ge=1, le=core.MAX_RESULTS)] = 10,
) -> dict[str, Any]:
    """Find products by name, SKU or category. Returns SKU, price and stock for each match."""
    return answer(core.search_products, query, category, limit)


@mcp.tool(annotations=READ_ONLY)
def get_product(
    sku: Annotated[str, Field(max_length=20, description="Exact SKU, e.g. 'DAI-001'. Use search_products to find it.")],
) -> dict[str, Any]:
    """Get one product's price, cost, stock, recent sales and how many days its stock will last."""
    return answer(core.get_product, sku)


@mcp.tool(annotations=READ_ONLY)
def list_low_stock(category: Category = None) -> dict[str, Any]:
    """List products at or below their reorder level, most urgent first. Includes out-of-stock items."""
    return answer(core.low_stock, category)


@mcp.tool(annotations=READ_ONLY)
def get_sales_summary(
    days: Annotated[int, Field(ge=1, le=core.MAX_DAYS, description="How many recent days to cover.")] = 30,
    category: Category = None,
) -> dict[str, Any]:
    """Total units, revenue, gross profit and the top five sellers over recent days."""
    return answer(core.sales_summary, days, category)


@mcp.tool(annotations=READ_ONLY)
def get_inventory_summary() -> dict[str, Any]:
    """Whole-shop stock totals: product count, units, stock value, and how many are low or out."""
    return answer(core.inventory_summary)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()

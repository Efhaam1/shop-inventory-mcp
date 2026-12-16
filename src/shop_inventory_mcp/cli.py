"""Command line version of the same tools, following CLI-Anything's conventions.

Every command takes --json. Errors go to stderr with exit code 1, so an AI agent
or a script can tell that something failed.
"""

import json
from typing import Any

import click

from . import core


def show(data: dict[str, Any], as_json: bool) -> None:
    if as_json:
        click.echo(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
        return
    for key, value in data.items():
        if isinstance(value, list):
            click.echo(f"{key}:")
            for row in value:
                click.echo("  " + "  ".join(str(v) for v in row.values()))
        else:
            click.echo(f"{key}: {value}")


def answer(as_json: bool, question, *args) -> None:
    try:
        data = question(*args)
    except core.ShopError as error:
        raise click.ClickException(str(error)) from error
    show(data, as_json)


json_option = click.option("--json", "as_json", is_flag=True, help="Print JSON for scripts and AI agents.")
category_option = click.option("--category", help="Only this category.")


@click.group()
def main() -> None:
    """Ask about the shop's stock and sales. Read-only. Money is in PKR."""


@main.command()
@click.argument("query", default="")
@category_option
@click.option("--limit", default=10, show_default=True)
@json_option
def search(query: str, category: str | None, limit: int, as_json: bool) -> None:
    """Find products by name or SKU."""
    answer(as_json, core.search_products, query, category, limit)


@main.command()
@click.argument("sku")
@json_option
def product(sku: str, as_json: bool) -> None:
    """Show one product's price, stock and recent sales."""
    answer(as_json, core.get_product, sku)


@main.command("low-stock")
@category_option
@json_option
def low_stock(category: str | None, as_json: bool) -> None:
    """List products that need reordering."""
    answer(as_json, core.low_stock, category)


@main.command()
@click.option("--days", default=30, show_default=True)
@category_option
@json_option
def sales(days: int, category: str | None, as_json: bool) -> None:
    """Summarise recent sales."""
    answer(as_json, core.sales_summary, days, category)


@main.command()
@json_option
def inventory(as_json: bool) -> None:
    """Summarise all stock."""
    answer(as_json, core.inventory_summary)


if __name__ == "__main__":
    main()

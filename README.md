# Shop Inventory Assistant

Lets an AI assistant answer questions about a small shop's stock and sales: what's running out, what sold this week, how many days of milk are left.

There are two ways in, and both use the same code underneath:

- **an MCP server**, for AI apps such as Claude Desktop and Claude Code
- **a command line tool with a skill file**, for AI agents that have a terminal. It follows the conventions of [CLI-Anything](https://github.com/HKUDS/CLI-Anything).

The shop, its products and its sales are made up.

## Setup

You need [uv](https://docs.astral.sh/uv/). It installs Python and everything else.

```
uv sync
uv run shop low-stock
```

The first command you run creates `shop.db`, with 30 products and 90 days of sales. To use a different database with the same tables, set `SHOP_DB` to its path.

## Use it with an AI

**Claude Code:** open this folder. It finds the server through `.mcp.json` and asks you to approve it.

**Claude Desktop:** add this to its config file, with your own path, then restart it:

```json
{
  "mcpServers": {
    "shop-inventory": {
      "command": "uv",
      "args": ["--directory", "C:/path/to/shop-inventory-mcp", "run", "shop-inventory-mcp"]
    }
  }
}
```

Then ask: *"What should I reorder first, and why?"*

## What it can do

| Question | MCP tool | Command |
|---|---|---|
| Do we sell green tea? | `search_products` | `shop search "green tea"` |
| How long will the milk last? | `get_product` | `shop product DAI-001` |
| What's running out? | `list_low_stock` | `shop low-stock` |
| How was this week? | `get_sales_summary` | `shop sales --days 7` |
| What's all our stock worth? | `get_inventory_summary` | `shop inventory` |

Add `--json` to any command for output a program can read.

Wrong input gets an answer the AI can act on. For example, asking for `GRO-02` returns "No product with SKU 'GRO-02'. Did you mean GRO-002, GRO-008, GRO-007?"

## MCP or CLI?

`uv run python measure.py` replays one job both ways: *for every low or out-of-stock product, how many days of stock are left?*

| | Calls | Tokens the AI handles |
|---|---|---|
| MCP | 8 | 1,612 |
| CLI | 1 | 380 |

Over MCP, the AI makes one call per product and reads every full reply. With a terminal, it writes one short script that prints only the four fields it needs.

Keep in mind:

- This is a replay of fixed steps, not a live AI. Token counts are estimates.
- The question suits the CLI. For a question that needs one call, most of the gap is the length of the instructions.
- A `days_of_stock_left` field in `list_low_stock` would bring MCP down to one call for this question.
- The CLI needs an AI that can run commands on your machine. That is far more access than five read-only tools.

So I'd use the CLI for a developer's own agent, and MCP for shop staff using a chat app.

## Decisions

- **One core, two thin front doors.** `core.py` holds every query. `server.py` and `cli.py` only pass requests to it, and a test checks that they give the same answers.
- **Read-only.** SQLite is opened in read-only mode, so a confused or tricked AI can't change stock or prices.
- **Parameterised queries.** Search text is always treated as text. The tests try SQL injection.
- **"Recent" means up to the last recorded sale,** not today's date, so the sample data keeps working.
- **SQLite,** because one shop's data fits in one file and needs no server.

## Limits

It can't record sales or change stock. It has no logins, so it should only run on the shop's own computer. `days_of_stock_left` assumes the last 30 days' sales rate continues.

## Tests

```
uv run pytest
```

They cover the sums, bad input, SQL injection, a real server process and the real command line.

## How AI was used

Claude Code wrote most of the code, tests and this README. The idea of building a CLI-Anything style version next to the MCP server, and comparing the two, was mine.

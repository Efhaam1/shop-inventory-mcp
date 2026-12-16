---
name: shop
description: Answer questions about the shop's products, stock levels, reorders and sales using the `shop` command.
---

Run these with `--json`. Everything is read-only and money is in PKR.

- `shop search "green tea" --json`: find products and their SKUs
- `shop product DAI-001 --json`: price, stock, recent sales, days of stock left
- `shop low-stock --json`: what needs reordering, most urgent first
- `shop sales --days 7 --json`: units, revenue, profit, top sellers
- `shop inventory --json`: totals and stock value for the whole shop

`search`, `low-stock` and `sales` also take `--category`: grocery, dairy, beverages, snacks, household, personal care.

Exit code 1 means the request failed. The message on stderr says how to fix it.

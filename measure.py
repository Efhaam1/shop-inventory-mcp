"""How much an AI has to read for the same job over MCP and over the CLI.

Needs no AI account. It replays the steps an agent would take for one question:
"For every low or out-of-stock product, how many days of stock are left?"
Token counts use OpenAI's o200k tokenizer, so treat them as estimates for other models.
"""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import tiktoken
from mcp import Client

from shop_inventory_mcp import sample_data
from shop_inventory_mcp.server import mcp

ROOT = Path(__file__).parent
encoder = tiktoken.get_encoding("o200k_base")


def tokens(value) -> int:
    text = value if isinstance(value, str) else json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    return len(encoder.encode(text))


# What an agent with a shell can do: one small script instead of one call per product.
SCRIPT = """import json, subprocess
def shop(*a): return json.loads(subprocess.run(["shop", *a, "--json"], capture_output=True, text=True).stdout)
for p in shop("low-stock")["products"]:
    d = shop("product", p["sku"])
    print(d["sku"], d["name"], d["stock"], d["days_of_stock_left"])
"""


async def over_mcp() -> dict:
    async with Client(mcp) as client:
        tools = (await client.list_tools()).tools
        setup = tokens([t.model_dump(by_alias=True, exclude_none=True, include={"name", "description", "input_schema"}) for t in tools])
        low = await client.call_tool("list_low_stock", {})
        written, read, calls = tokens({"name": "list_low_stock", "input": {}}), tokens(low.content[0].text), 1
        for product in low.structured_content["products"]:
            arguments = {"sku": product["sku"]}
            one = await client.call_tool("get_product", arguments)
            written += tokens({"name": "get_product", "input": arguments})
            read += tokens(one.content[0].text)
            calls += 1
    return {"setup": setup, "calls": calls, "written": written, "results": read}


def over_cli() -> dict:
    env = {**os.environ, "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"}
    run = subprocess.run([sys.executable, "-c", SCRIPT], capture_output=True, text=True, env=env, check=True)
    skill = (ROOT / "skills/shop/SKILL.md").read_text(encoding="utf-8")
    return {"setup": tokens(skill), "calls": 1, "written": tokens(SCRIPT), "results": tokens(run.stdout)}


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        os.environ["SHOP_DB"] = str(Path(folder) / "shop.db")
        sample_data.create(Path(os.environ["SHOP_DB"]))
        rows = {"MCP": asyncio.run(over_mcp()), "CLI": over_cli()}
    print(f"{'':<5}{'instructions':>14}{'calls':>7}{'AI writes':>11}{'AI reads back':>15}{'total':>8}")
    for name, r in rows.items():
        total = r["setup"] + r["written"] + r["results"]
        print(f"{name:<5}{r['setup']:>14}{r['calls']:>7}{r['written']:>11}{r['results']:>15}{total:>8}")


if __name__ == "__main__":
    main()

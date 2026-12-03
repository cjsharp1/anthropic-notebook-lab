"""shop_mcp_server.py — a tiny MCP server for notebook 12, run over stdio.

An MCP server offers three kinds of thing to a client:
  - tools: functions the model can ask to call (get_item, quote_order)
  - resources: data the application can read by URI (catalog://items)
  - prompts: reusable prompt templates (order_help)

Notebook 12 starts this file as a subprocess (stdio transport) with the
mcp client, lists what it offers, and hands its tools to Claude. It is the
same catalog as notebooks 06 and 14, so the three ways of giving a model a
tool can be compared directly.
"""

import json

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

CATALOG = {"widget": {"price": 4.5, "stock": 12}, "gadget": {"price": 12.0, "stock": 0}, "gizmo": {"price": 7.25, "stock": 3}}

server = MCPServer("shop")


@server.tool()
def get_item(name: str) -> str:
    """Look up one catalog item by name: unit price in USD and units in stock."""
    item = CATALOG.get(name.lower().removesuffix("s"))
    if item is None:
        # ToolError's message reaches the client as the error result; any other
        # exception is hidden behind a generic "Error executing tool" (mcp 2.x).
        raise ToolError(f"No item named {name!r}. Known items: {', '.join(CATALOG)}.")
    return json.dumps({"name": name, **item})


@server.tool()
def quote_order(lines: list[dict]) -> str:
    """Price an order given lines of {"name", "quantity"}; returns the total and items short of stock."""
    total, short = 0.0, []
    for line in lines:
        item = CATALOG.get(line["name"].lower().removesuffix("s"))
        if item is None:
            raise ToolError(f"No item named {line['name']!r}. Look items up with get_item first.")
        total += item["price"] * line["quantity"]
        if item["stock"] < line["quantity"]:
            short.append(line["name"])
    return json.dumps({"total_usd": round(total, 2), "short_of_stock": short})


@server.resource("catalog://items")
def catalog() -> str:
    """The whole catalog as JSON."""
    return json.dumps(CATALOG)


@server.prompt()
def order_help(customer_name: str) -> str:
    """A ready-made prompt for helping a customer build an order."""
    return f"Help {customer_name} put together an order from the shop catalog. Check stock before quoting."


if __name__ == "__main__":
    server.run("stdio")

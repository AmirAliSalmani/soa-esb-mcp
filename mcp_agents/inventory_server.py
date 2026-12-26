"""MCP server 1: warehouse inventory."""
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("inventory")
STOCK = {"laptop": {"on_hand": 3, "minimum": 10}, "mouse": {"on_hand": 50, "minimum": 20},
         "monitor": {"on_hand": 1, "minimum": 5}}

@mcp.tool()
def list_low_stock() -> list[dict]:
    """Items below their minimum level, with the quantity needed to restore it."""
    return [{"item": k, "quantity": v["minimum"] - v["on_hand"]}
            for k, v in STOCK.items() if v["on_hand"] < v["minimum"]]

@mcp.tool()
def get_stock(item: str) -> dict:
    """Stock level of one item."""
    return STOCK.get(item, {"error": "unknown item"})

if __name__ == "__main__":
    mcp.run()

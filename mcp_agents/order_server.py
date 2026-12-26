"""MCP server 2: purchasing. Orders go to the legacy supplier through our ESB."""
import json, urllib.request, urllib.error
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("orders")

@mcp.tool()
def create_order(item: str, quantity: int) -> dict:
    """Order a positive quantity (at most 100) of an item from the supplier."""
    if not 0 < quantity <= 100:
        return {"error": "quantity must be between 1 and 100"}
    req = urllib.request.Request(
        "http://127.0.0.1:8280/orders", json.dumps({"item": item, "quantity": quantity}).encode(),
        {"Content-Type": "application/json", "X-API-Key": "demo-key"})
    try:
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # local ESB
        with direct.open(req, timeout=10) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": e.read().decode()}
    except OSError as e:
        return {"error": f"ESB unreachable: {e}"}

if __name__ == "__main__":
    mcp.run()

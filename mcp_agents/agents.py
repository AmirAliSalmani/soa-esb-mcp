"""Two agents, each connected to its own MCP server. They interact by messages:
the inventory agent asks, the purchasing agent acts and answers.

LLM mode:     set LLM_API_KEY, LLM_MODEL, LLM_BASE_URL (OpenAI-compatible API).
Offline mode: no key; fixed rules replace the model, to test the plumbing.
"""
import asyncio, json, os, sys, urllib.error, urllib.request
from pathlib import Path
from mcp import StdioServerParameters, stdio_client
from mcp.client import Client

HERE = Path(__file__).parent

def server(name):
    return stdio_client(StdioServerParameters(command=sys.executable, args=[str(HERE / name)]))

def value(result):
    """Decode an MCP tool result."""
    data = result.structured_content
    if data is None:
        data = json.loads(result.content[0].text)
    return data["result"] if isinstance(data, dict) and set(data) == {"result"} else data

def llm(messages, tools):
    body = {"model": os.environ["LLM_MODEL"], "messages": messages, "tools": tools,
            "max_tokens": 1024, "chat_template_kwargs": {"enable_thinking": False}}  # no reasoning: faster
    req = urllib.request.Request(
        os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions", json.dumps(body).encode(),
        {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["LLM_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            reply = json.load(r)["choices"][0]["message"]
    except urllib.error.HTTPError as e:
        print(f"model API error {e.code} for {body['model']}: {e.read().decode()[:300]}", flush=True)
        os._exit(1)  # sys.exit inside the MCP task groups prints a long traceback
    # Send back only the standard fields in the next turn.
    return {k: reply[k] for k in ("role", "content", "tool_calls") if reply.get(k) is not None}

async def llm_agent(role, task, client, extra=None):
    """Loop: the model picks a tool, we run it, the model reads the result."""
    extra = extra or {}
    tools = [{"type": "function", "function": {"name": t.name, "description": t.description,
              "parameters": t.input_schema}} for t in (await client.list_tools()).tools]
    tools += [spec for spec, _ in extra.values()]
    messages = [{"role": "system", "content": role}, {"role": "user", "content": task}]
    for _ in range(10):                               # hard stop against endless loops
        reply = await asyncio.to_thread(llm, messages, tools)
        messages.append(reply)
        if not reply.get("tool_calls"):
            return reply.get("content") or ""
        for call in reply["tool_calls"]:
            name, args = call["function"]["name"], json.loads(call["function"]["arguments"] or "{}")
            print(f"  tool call: {name} {args}")
            if name in extra:
                out = await extra[name][1](**args)
            else:
                out = value(await client.call_tool(name, args))
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(out)})
    return "stopped: too many steps"

async def main():
    online = bool(os.environ.get("LLM_API_KEY"))
    print("mode:", "LLM" if online else "offline rules")
    async with Client(server("inventory_server.py")) as inv, Client(server("order_server.py")) as orders:

        async def ask_purchasing(item: str, quantity: int):
            print(f"Inventory agent -> Purchasing agent: need {quantity} x {item}")
            if online:
                answer = await llm_agent(
                    "You are the purchasing agent. Order exactly what is requested, once, then report.",
                    f"Please order {quantity} units of {item}.", orders)
            else:
                answer = value(await orders.call_tool("create_order", {"item": item, "quantity": quantity}))
            print(f"Purchasing agent -> Inventory agent: {answer}")
            return answer

        if online:
            spec = {"type": "function", "function": {
                "name": "ask_purchasing", "description": "Ask the purchasing agent to order an item.",
                "parameters": {"type": "object", "required": ["item", "quantity"], "properties": {
                    "item": {"type": "string"}, "quantity": {"type": "integer"}}}}}
            print(await llm_agent(
                "You are the inventory agent. Find low stock and ask the purchasing agent to restock it.",
                "Check the warehouse and restock what is needed.", inv,
                {"ask_purchasing": (spec, ask_purchasing)}))
        else:
            for need in value(await inv.call_tool("list_low_stock")):
                await ask_purchasing(**need)

if __name__ == "__main__":
    asyncio.run(main())

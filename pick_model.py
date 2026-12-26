"""Print the first Nemotron model that this API key can call with a tool."""
import json, os, sys, urllib.request

CANDIDATES = [
    "nvidia/nemotron-3.5-lightning-30b-a3b",
    "nvidia/nemotron-3.5-bolt-e4b",
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
    "nvidia/nemotron-3-ultra-550b-a55b",
]
TOOL = {"type": "function", "function": {"name": "ping", "description": "Ping.",
        "parameters": {"type": "object", "properties": {}}}}

for model in [os.environ["LLM_MODEL"]] if os.environ.get("LLM_MODEL") else CANDIDATES:
    body = {"model": model, "tools": [TOOL], "max_tokens": 200,
            "messages": [{"role": "user", "content": "Call the ping tool."}]}
    req = urllib.request.Request(
        os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions", json.dumps(body).encode(),
        {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["LLM_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            if json.load(r)["choices"][0]["message"].get("tool_calls"):
                print(model)
                sys.exit(0)
            print(f"{model}: answered without a tool call", file=sys.stderr)
    except Exception as e:  # HTTP error, timeout, unexpected reply
        print(f"{model}: {e}", file=sys.stderr)
sys.exit("no model worked")

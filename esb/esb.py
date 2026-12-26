"""A very small ESB modelled on the Apache Synapse architecture.
transport -> message builder -> QoS -> mediation (sequence) -> endpoint -> formatter
"""
import json, sys, time, urllib.request, urllib.error
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Fault(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status, self.reason = status, reason


@dataclass
class Message:                     # Synapse: MessageContext
    body: dict
    headers: dict
    content_type: str = "application/json"
    status: int = 200
    props: dict = field(default_factory=dict)


# Backends are local: ignore http_proxy settings, which would otherwise intercept them.
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


# --- message builders and formatters (flat documents only) ---
def build(raw: bytes, ctype: str) -> dict:
    try:
        if "json" in ctype:
            data = json.loads(raw or b"{}")
            if not isinstance(data, dict):
                raise ValueError("JSON object expected")
            return data
        if "xml" in ctype:
            return {c.tag: c.text or "" for c in ET.fromstring(raw)}
        return {"text": raw.decode()}
    except (ValueError, ET.ParseError) as e:
        raise Fault(400, f"cannot parse message: {e}")


def format_(body: dict, ctype: str) -> bytes:
    if "xml" in ctype:
        root = ET.Element("message")
        for k, v in body.items():
            ET.SubElement(root, k).text = str(v)
        return ET.tostring(root)
    if "json" in ctype:
        return json.dumps(body).encode()
    return str(body.get("text", body)).encode()


# --- mediators ---
def m_log(msg, cfg, esb):
    print(f"[{cfg.get('label', 'log')}] status={msg.status} body={msg.body}", file=sys.stderr)

def m_timestamp(msg, cfg, esb):   # stamp the body with the current UTC time
    msg.body["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

def m_filter(msg, cfg, esb):       # reject messages lacking required fields
    missing = [f for f in cfg["required"] if f not in msg.body]
    if missing:
        raise Fault(422, f"missing fields: {missing}")

def m_transform(msg, cfg, esb):    # rename fields and/or change the format
    msg.body = {cfg.get("rename", {}).get(k, k): v for k, v in msg.body.items()}
    msg.content_type = cfg.get("to", msg.content_type)

def m_send(msg, cfg, esb):
    ep = esb.registry["endpoints"][cfg["endpoint"]]
    req = urllib.request.Request(ep["url"], format_(msg.body, msg.content_type),
                                 {"Content-Type": msg.content_type}, method="POST")
    # No automatic retry: a repeated POST could create a duplicate order.
    try:
        with DIRECT.open(req, timeout=ep.get("timeout", 5)) as r:
            ctype = r.headers.get("Content-Type", "text/plain")
            msg.body, msg.content_type, msg.status = build(r.read(), ctype), ctype, r.status
    except urllib.error.HTTPError as e:
        raise Fault(502, f"endpoint answered {e.code}")
    except OSError as e:
        raise Fault(504, f"endpoint unreachable: {e}")

MEDIATORS = {"log": m_log, "timestamp": m_timestamp, "filter": m_filter,
             "transform": m_transform, "send": m_send}


class ESB:
    def __init__(self, registry: dict):
        self.registry = registry   # Synapse: Registry + configuration
        self.hits, self.cache = {}, {}

    def qos(self, proxy, msg, client):
        key = proxy.get("api_key")
        if key and msg.headers.get("x-api-key") != key:
            raise Fault(401, "bad API key")
        limit = proxy.get("throttle_per_minute")
        if limit:
            now = time.monotonic()
            recent = [t for t in self.hits.get(client, []) if now - t < 60]
            if len(recent) >= limit:
                raise Fault(429, "throttled")
            self.hits[client] = recent + [now]

    def handle(self, path, raw, headers, client):
        headers = {k.lower(): v for k, v in headers.items()}
        reply_type = headers.get("content-type", "application/json")
        try:
            proxy = self.registry["proxies"].get(path)        # proxy service
            if proxy is None:
                raise Fault(404, "no such proxy service")
            msg = Message(build(raw, reply_type), headers, reply_type)
            self.qos(proxy, msg, client)
            ckey = (path, raw)
            ttl = proxy.get("cache_seconds", 0)
            if ttl and ckey in self.cache and time.monotonic() - self.cache[ckey][0] < ttl:
                return self.cache[ckey][1]
            for step in self.registry["sequences"][proxy["in"]]:
                MEDIATORS[step["type"]](msg, step, self)
            for step in self.registry["sequences"].get(proxy.get("out"), []):
                MEDIATORS[step["type"]](msg, step, self)
            result = (msg.status, reply_type, format_(msg.body, reply_type))
            if ttl:
                self.cache[ckey] = (time.monotonic(), result)
            return result
        except Fault as f:                                    # fault sequence
            return f.status, "application/json", json.dumps({"error": f.reason}).encode()


def serve(esb, port):              # HTTP transport
    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            status, ctype, out = esb.handle(self.path, raw, dict(self.headers), self.client_address[0])
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
        def log_message(self, *a): pass
    return ThreadingHTTPServer(("127.0.0.1", port), H)


if __name__ == "__main__":
    cfg = json.loads((Path(__file__).parent / "registry.json").read_text())
    print("ESB listening on http://127.0.0.1:8280", file=sys.stderr)
    serve(ESB(cfg), 8280).serve_forever()

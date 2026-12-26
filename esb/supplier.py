"""Stand-in for a legacy backend that only understands XML."""
import itertools, sys, xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ids = itertools.count(1001)

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        doc = ET.fromstring(self.rfile.read(int(self.headers["Content-Length"])))
        print("supplier got", ET.tostring(doc).decode(), file=sys.stderr)
        out = f"<r><OrderId>{next(ids)}</OrderId><State>accepted</State></r>".encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/xml")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)
    def log_message(self, *a): pass

def serve(port=9000):
    return ThreadingHTTPServer(("127.0.0.1", port), H)

if __name__ == "__main__":
    serve().serve_forever()

import json, threading, unittest
import esb, supplier

REG = json.load(open(__file__.replace("test_esb.py", "registry.json")))
KEY = {"Content-Type": "application/json", "X-API-Key": "demo-key"}

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = supplier.serve(0)
        threading.Thread(target=cls.s.serve_forever, daemon=True).start()
        REG["endpoints"]["supplier"]["url"] = f"http://127.0.0.1:{cls.s.server_port}/orders"

    @classmethod
    def tearDownClass(cls):
        cls.s.shutdown(); cls.s.server_close()

    def call(self, body, headers=KEY, path="/orders", bus=None):
        st, _, out = (bus or esb.ESB(REG)).handle(path, body, headers, "c")
        return st, json.loads(out)

    def test_timestamp(self):
        msg = esb.Message({}, {})
        esb.m_timestamp(msg, {}, None)
        self.assertRegex(msg.body["timestamp"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_json_to_xml_and_back(self):
        st, b = self.call(b'{"item":"A1","quantity":5}')
        self.assertEqual((st, b["state"]), (200, "accepted"))
    def test_security(self):
        self.assertEqual(self.call(b"{}", {"Content-Type": "application/json"})[0], 401)
    def test_filter(self):
        self.assertEqual(self.call(b'{"item":"A1"}')[0], 422)
    def test_bad_input(self):
        self.assertEqual(self.call(b"{oops")[0], 400)
    def test_unknown_proxy(self):
        self.assertEqual(self.call(b"{}", path="/x")[0], 404)
    def test_throttle(self):
        bus = esb.ESB(REG)
        codes = [self.call(b'{"item":"A","quantity":1}', bus=bus)[0] for _ in range(31)]
        self.assertEqual((codes[29], codes[30]), (200, 429))
    def test_backend_down(self):
        reg = json.loads(json.dumps(REG))
        reg["endpoints"]["supplier"]["url"] = "http://127.0.0.1:1/"
        self.assertEqual(self.call(b'{"item":"A","quantity":1}', bus=esb.ESB(reg))[0], 504)

if __name__ == "__main__":
    unittest.main()

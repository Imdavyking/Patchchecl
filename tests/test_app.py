import datetime, io, json, os, sys, tempfile, threading, unittest, urllib.error, urllib.request
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import app

ROW = {"NAFDAC": "B4-0000", "product_name": "TESTMAL TABLETS", "status": "Active",
       "manufacturer": {"name": "Sample Pharma Ltd"}}

def verdict(name, nrn, maker="", row=ROW):
    return app.check(name, nrn, maker, lambda q: [row])[0]

class CheckTests(unittest.TestCase):
    def test_match(self):
        self.assertEqual(verdict("Testmal Tablets", "b4-0000", "Sample Pharma"), "NO MISMATCH FOUND")

    def test_warnings(self):
        self.assertEqual(verdict("Otherdrug", "B4-0000"), "WARNING")
        self.assertEqual(verdict("Testmal", "B4-9999"), "WARNING")
        self.assertEqual(verdict("Testmal", "B4-0000", "Zed Labs"), "WARNING")
        self.assertEqual(verdict("Testmal", "B4-0000", row={**ROW, "status": "Inactive"}), "WARNING")

    def test_renewal_is_noted_not_warned(self):
        row = {**ROW, "status": "Ongoing Renewal"}
        result, reasons = app.check("Testmal", "B4-0000", "", lambda q: [row])
        self.assertEqual(result, "NO MISMATCH FOUND")
        self.assertIn("under renewal", reasons[0])

    def test_missing_number(self):
        self.assertEqual(verdict("Testmal", ""), "CAN'T CHECK")

class AgentTests(unittest.TestCase):
    def test_searches_then_finishes(self):
        def call(n, args):
            return {"choices": [{"message": {"role": "assistant", "tool_calls": [
                {"id": n, "function": {"name": n, "arguments": json.dumps(args)}}]}}]}
        replies = iter([call("search_register", {"query": "testmal"}), call("finish", {"next_step": "check_number"})])
        out = app.investigate("Testmal", "B4-000O", "", lambda q: [ROW], lambda url, data: next(replies))
        self.assertEqual(len(out["steps"]), 1)
        self.assertIn("B4-0000", out["candidates"][0])
        self.assertEqual(out["next_step"], app.NEXT_STEPS["check_number"])

    def test_model_cannot_write_advice(self):
        reply = {"choices": [{"message": {"role": "assistant", "content": "It is genuine"}}]}
        out = app.investigate("x", "y", "", lambda q: [], lambda url, data: reply)
        self.assertEqual(out["next_step"], app.NEXT_STEPS["ask_pharmacist"])

class CabinetTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        app.cabinet.DB = os.path.join(folder.name, "t.db")

    def test_private_and_reviewed(self):
        mine, other = app.cabinet.create(), app.cabinet.create()
        app.cabinet.add(mine, {"name": "Testmal", "nrn": "B4-0000", "expiry": "2000-01"})
        ok = lambda n, r, m: ("NO MISMATCH FOUND", [""])
        item = app.cabinet.review(mine, ok)[0]
        self.assertEqual((item["expiry_state"], item["attention"]), ("expired", True))
        self.assertEqual(app.cabinet.review(other, ok), [])
        app.cabinet.remove(other, item["id"])
        self.assertEqual(len(app.cabinet.review(mine, ok)), 1)
        with self.assertRaises(PermissionError):
            app.cabinet.review("wrong", ok)

    def test_expiry_edges(self):
        day = datetime.date(2026, 12, 31)
        self.assertEqual(app.cabinet.expiry_note("2026-12", day)[0], "soon")
        self.assertEqual(app.cabinet.expiry_note("2026-11", day)[0], "expired")
        self.assertEqual(app.cabinet.expiry_note("2028-01", day)[0], "ok")

    def test_agent_cannot_write_advice(self):
        reply = {"choices": [{"message": {"role": "assistant", "content": "Take two"}}]}
        out = app.cabinet.ask("dose?", [], lambda q: [], lambda u, d: reply, "u", "m")
        self.assertEqual(out["answer"], app.cabinet.ANSWERS["ask_pharmacist"])

class BoxTests(unittest.TestCase):
    setUp = CabinetTests.setUp

    def test_new_version_when_name_is_taken(self):
        calls = []
        def post(path, body, kind):
            calls.append(path)
            if path in ("/2.0/folders", "/upload/files/content"):
                found = [{"id": "7"}] if path == "/2.0/folders" else {"id": "9"}
                data = io.BytesIO(json.dumps({"context_info": {"conflicts": found}}).encode())
                raise urllib.error.HTTPError(path, 409, "taken", {}, data)
            return {}
        with mock.patch.object(app.box, "post", post), mock.patch.object(app.box, "GATEWAY", "http://box"):
            self.assertEqual(app.box.save("a.txt", "hi"), "PackCheck/a.txt")
        self.assertEqual(calls[-1], "/upload/files/9/content")

    def test_only_sample_rows_are_sent(self):
        code, sent = app.cabinet.create(), []
        app.cabinet.add(code, {"name": "Private", "person": "Me"})
        with mock.patch.object(app, "check", lambda *a: ("WARNING", ["x"])), \
             mock.patch.object(app.box, "save", lambda n, t: sent.append(t) or n):
            with self.assertRaises(ValueError):
                app.cabinet_request("/cabinet/box", {"code": code})
            with self.assertRaises(ValueError):
                app.cabinet_request("/cabinet/add", {"code": code, "name": "y", "person": "A (sample)"})
            app.cabinet.add(code, {"name": "Testmal", "person": "Tobi (sample)"})
            app.cabinet_request("/cabinet/box", {"code": code})
        self.assertIn("Testmal", sent[0])
        self.assertNotIn("Private", sent[0])

class ServerTests(unittest.TestCase):
    def test_page_and_check(self):
        server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.App)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            self.assertIn(b"PackCheck", urllib.request.urlopen(base).read())
            body = json.dumps({"name": "x", "nrn": ""}).encode()
            reply = json.load(urllib.request.urlopen(base + "/check", body))
            self.assertEqual(reply["verdict"], "CAN'T CHECK")
        finally:
            server.shutdown()
            server.server_close()

if __name__ == "__main__":
    unittest.main()

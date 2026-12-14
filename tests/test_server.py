from http.client import HTTPConnection
import json
from pathlib import Path
import tempfile
import threading
import unittest

from unity_asset_doctor.server import create_server


class DashboardServerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="asset-doctor-server-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "Assets").mkdir()
        (self.root / "Assets/a.txt").write_text("asset")
        self.server = create_server(self.root, 0)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.addCleanup(self.stop)
        _, _, config = self.request("GET", "/api/config")
        self.token = json.loads(config)["token"]

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.worker.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def post(self, body, **headers):
        return self.request("POST", "/api/scan", json.dumps(body), {"X-Asset-Doctor-Token": self.token, **headers})

    def test_dashboard_and_assets(self):
        for path in ["/", "/app.js", "/style.css"]:
            code, headers, data = self.request("GET", path)
            self.assertEqual(code, 200)
            self.assertTrue(data)
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])

    def test_scan_is_scoped_to_launch_project(self):
        code, _, data = self.post({"project": "/etc", "maxTextureSize": 2048})
        self.assertEqual(code, 200)
        report = json.loads(data)
        self.assertEqual(report["files"], 1)
        self.assertEqual(report["findings"][0]["path"], "Assets/a.txt")

    def test_scan_requires_token(self):
        self.assertEqual(self.request("POST", "/api/scan", "{}")[0], 403)

    def test_cross_origin_and_rebinding_rejected(self):
        self.assertEqual(self.post({}, Origin="https://example.org")[0], 403)
        self.assertEqual(self.request("GET", "/api/config", headers={"Host": "example.org"})[0], 403)

    def test_invalid_options(self):
        for body in [[], {"maxTextureSize": 0}, {"maxTextureSize": True}, {"excludes": [1]}, {"excludes": "Assets"}]:
            with self.subTest(body=body):
                self.assertEqual(self.post(body)[0], 400)

    def test_no_arbitrary_file_serving(self):
        for path in ["/../LICENSE", "/api/files", "/Assets/a.txt", "/%2e%2e/LICENSE"]:
            self.assertEqual(self.request("GET", path)[0], 404)

    def test_exclusions_apply(self):
        code, _, data = self.post({"excludes": ["Assets/a.txt"]})
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)["findings"], [])

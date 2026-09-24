from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PACKAGE_ROOT))

from ops.controller import HttpEventPublisher, JsonLineStore, Monitor, Settings, Target  # noqa: E402


class OkHandler(BaseHTTPRequestHandler):
	received_events: list[dict[str, object]] = []

	def do_GET(self) -> None:
		body = b'{"status":"ok"}'
		self.send_response(200)
		self.send_header("Content-Type", "application/json")
		self.send_header("Content-Length", str(len(body)))
		self.end_headers()
		self.wfile.write(body)

	def do_POST(self) -> None:
		length = int(self.headers.get("Content-Length", "0"))
		self.received_events.append(json.loads(self.rfile.read(length)))
		self.send_response(204)
		self.end_headers()

	def log_message(self, _format: str, *_args: object) -> None:
		return


class ControllerTests(unittest.TestCase):
	def setUp(self) -> None:
		self.temp_dir = tempfile.TemporaryDirectory()
		OkHandler.received_events = []
		self.server = ThreadingHTTPServer(("127.0.0.1", 0), OkHandler)
		self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
		self.server_thread.start()

	def tearDown(self) -> None:
		self.server.shutdown()
		self.server.server_close()
		self.server_thread.join(timeout=5)
		self.temp_dir.cleanup()

	def settings(self, target: Target) -> Settings:
		return Settings(
			targets=(target,),
			interval_seconds=1,
			timeout_seconds=0.5,
			host="127.0.0.1",
			port=8090,
			data_dir=Path(self.temp_dir.name),
			tenant_id="test-tenant",
			eventbus_webhook_url=None,
			teams_webhook_url=None,
		)

	def test_healthy_probe_is_audited(self) -> None:
		target = Target("local", f"http://127.0.0.1:{self.server.server_port}/health")
		monitor = Monitor(self.settings(target))

		results = monitor.run_cycle()

		self.assertTrue(results[0].healthy)
		self.assertEqual(monitor.snapshot()["status"], "healthy")
		audit = json.loads((Path(self.temp_dir.name) / "audit.jsonl").read_text(encoding="utf-8"))
		self.assertEqual(audit["eventType"], "shadow.monitor.cycle.completed")
		self.assertTrue(audit["shadowMode"])
		self.assertIn("correlationId", audit)
		self.assertIn("causationId", audit)

	def test_unhealthy_probe_routes_both_alerts_to_durable_outbox(self) -> None:
		target = Target("missing", "http://127.0.0.1:1/health")
		monitor = Monitor(self.settings(target))

		results = monitor.run_cycle()

		self.assertFalse(results[0].healthy)
		entries = [
			json.loads(line)
			for line in (Path(self.temp_dir.name) / "outbox.jsonl").read_text(encoding="utf-8").splitlines()
		]
		self.assertEqual(
			{entry["destination"] for entry in entries},
			{"korenet-infrastructure-errors", "teams-operations-alert"},
		)
		self.assertTrue(all(entry["event"]["shadowMode"] for entry in entries))

	def test_query_parameters_are_redacted_from_audit(self) -> None:
		target = Target("local", f"http://127.0.0.1:{self.server.server_port}/health?token=secret")
		result = Monitor(self.settings(target)).run_cycle()[0]
		self.assertNotIn("token", result.url)
		self.assertNotIn("secret", result.url)

	def test_queued_event_is_replayed_and_removed(self) -> None:
		outbox_path = Path(self.temp_dir.name) / "outbox.jsonl"
		outbox = JsonLineStore(outbox_path)
		event = {
			"correlationId": "6af47053-4d55-4b19-bdb5-bfd5b42c7345",
			"causationId": "e33dd8ac-7738-430f-814e-8c2ac370d2ce",
			"timestampUtc": "2026-07-25T00:00:00Z",
			"eventType": "test.event",
		}
		unconfigured = HttpEventPublisher(None, "test-destination", outbox, 0.5)
		self.assertFalse(unconfigured.publish(event))
		configured = HttpEventPublisher(
			f"http://127.0.0.1:{self.server.server_port}/events",
			"test-destination",
			outbox,
			0.5,
		)

		self.assertEqual(configured.flush(), 1)
		self.assertEqual(OkHandler.received_events, [event])
		self.assertEqual(outbox_path.read_text(encoding="utf-8"), "")

	def test_live_mode_is_rejected(self) -> None:
		with patch.dict(os.environ, {"KORENET_SHADOW_MODE": "false"}, clear=True):
			with self.assertRaisesRegex(ValueError, "forbidden"):
				Settings.from_env()

	def test_invalid_target_configuration_is_rejected(self) -> None:
		environment = {
			"KORENET_SHADOW_MODE": "true",
			"KORENET_MONITOR_TARGETS_JSON": '[{"name":"bad","url":"file:///etc/passwd"}]',
		}
		with patch.dict(os.environ, environment, clear=True):
			with self.assertRaisesRegex(ValueError, "http or https"):
				Settings.from_env()


if __name__ == "__main__":
	unittest.main(verbosity=2)
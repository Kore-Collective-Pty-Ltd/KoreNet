from __future__ import annotations

import argparse
import json
import logging
import os
import signal
import sys
import threading
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


LOGGER = logging.getLogger("korenet.autonomous")
SERVICE_NAME = "korenet-autonomous-shadow-monitor"


def utc_now() -> str:
	return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_bool(value: str, name: str) -> bool:
	normalized = value.strip().lower()
	if normalized in {"1", "true", "yes"}:
		return True
	if normalized in {"0", "false", "no"}:
		return False
	raise ValueError(f"{name} must be true or false")


def redact_url(url: str) -> str:
	return url.split("?", 1)[0]


@dataclass(frozen=True)
class Target:
	name: str
	url: str
	expected_status: int = 200

	@classmethod
	def from_dict(cls, value: dict[str, Any]) -> "Target":
		if not isinstance(value, dict):
			raise ValueError("each monitor target must be a JSON object")
		name = value.get("name")
		url = value.get("url")
		expected_status = value.get("expectedStatus", 200)
		if not isinstance(name, str) or not name.strip():
			raise ValueError("target.name must be a non-empty string")
		if not isinstance(url, str) or not url.startswith(("http://", "https://")):
			raise ValueError(f"target {name!r} must use an http or https URL")
		if not isinstance(expected_status, int) or not 100 <= expected_status <= 599:
			raise ValueError(f"target {name!r} expectedStatus must be 100-599")
		return cls(name=name.strip(), url=url, expected_status=expected_status)


@dataclass(frozen=True)
class Settings:
	targets: tuple[Target, ...]
	interval_seconds: float
	timeout_seconds: float
	host: str
	port: int
	data_dir: Path
	tenant_id: str
	eventbus_webhook_url: str | None
	teams_webhook_url: str | None

	@classmethod
	def from_env(cls) -> "Settings":
		if not parse_bool(os.getenv("KORENET_SHADOW_MODE", "true"), "KORENET_SHADOW_MODE"):
			raise ValueError("KORENET_SHADOW_MODE=false is forbidden; this service is read-only")

		raw_targets = os.getenv("KORENET_MONITOR_TARGETS_JSON", "[]")
		try:
			target_values = json.loads(raw_targets)
		except json.JSONDecodeError as error:
			raise ValueError("KORENET_MONITOR_TARGETS_JSON must be valid JSON") from error
		if not isinstance(target_values, list):
			raise ValueError("KORENET_MONITOR_TARGETS_JSON must be a JSON array")
		targets = tuple(Target.from_dict(value) for value in target_values)
		names = [target.name for target in targets]
		if len(names) != len(set(names)):
			raise ValueError("monitor target names must be unique")

		interval_seconds = float(os.getenv("KORENET_MONITOR_INTERVAL_SECONDS", "30"))
		timeout_seconds = float(os.getenv("KORENET_MONITOR_TIMEOUT_SECONDS", "5"))
		port = int(os.getenv("KORENET_MONITOR_PORT", "8090"))
		if interval_seconds <= 0:
			raise ValueError("KORENET_MONITOR_INTERVAL_SECONDS must be positive")
		if timeout_seconds <= 0:
			raise ValueError("KORENET_MONITOR_TIMEOUT_SECONDS must be positive")
		if not 1 <= port <= 65535:
			raise ValueError("KORENET_MONITOR_PORT must be 1-65535")

		return cls(
			targets=targets,
			interval_seconds=interval_seconds,
			timeout_seconds=timeout_seconds,
			host=os.getenv("KORENET_MONITOR_HOST", "127.0.0.1"),
			port=port,
			data_dir=Path(os.getenv("KORENET_MONITOR_DATA_DIR", "data")),
			tenant_id=os.getenv("KORENET_TENANT_ID", "local-development"),
			eventbus_webhook_url=os.getenv("KORENET_EVENTBUS_WEBHOOK_URL") or None,
			teams_webhook_url=os.getenv("KORENET_TEAMS_WEBHOOK_URL") or None,
		)


@dataclass(frozen=True)
class ProbeResult:
	target: str
	url: str
	healthy: bool
	status_code: int | None
	latency_ms: int
	detail: str
	checked_at_utc: str


class JsonLineStore:
	def __init__(self, path: Path) -> None:
		self.path = path
		self._lock = threading.Lock()
		self.path.parent.mkdir(parents=True, exist_ok=True)

	def append(self, value: dict[str, Any]) -> None:
		encoded = json.dumps(value, separators=(",", ":"), sort_keys=True)
		with self._lock:
			with self.path.open("a", encoding="utf-8", newline="\n") as stream:
				stream.write(encoded + "\n")
				stream.flush()
				os.fsync(stream.fileno())

	def replay(
		self,
		destination: str,
		deliver: Callable[[dict[str, Any]], str | None],
	) -> int:
		with self._lock:
			if not self.path.exists():
				return 0
			records = [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line]
			remaining: list[dict[str, Any]] = []
			delivered = 0
			for record in records:
				if record.get("destination") != destination:
					remaining.append(record)
					continue
				reason = deliver(record["event"])
				if reason is None:
					delivered += 1
					continue
				record["attempts"] = int(record.get("attempts", 0)) + 1
				record["lastAttemptUtc"] = utc_now()
				record["reason"] = reason
				remaining.append(record)
			temporary_path = self.path.with_suffix(self.path.suffix + ".tmp")
			with temporary_path.open("w", encoding="utf-8", newline="\n") as stream:
				for record in remaining:
					stream.write(json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n")
				stream.flush()
				os.fsync(stream.fileno())
			os.replace(temporary_path, self.path)
			return delivered


class HttpEventPublisher:
	def __init__(self, url: str | None, destination: str, outbox: JsonLineStore, timeout: float) -> None:
		self.url = url
		self.destination = destination
		self.outbox = outbox
		self.timeout = timeout

	def _deliver(self, event: dict[str, Any]) -> str | None:
		if not self.url:
			return "not-configured"
		request = Request(
			self.url,
			data=json.dumps(event).encode("utf-8"),
			headers={"Content-Type": "application/json", "X-Correlation-ID": event["correlationId"]},
			method="POST",
		)
		try:
			with urlopen(request, timeout=self.timeout) as response:
				if 200 <= response.status < 300:
					return None
				return f"unexpected-status-{response.status}"
		except (HTTPError, URLError, TimeoutError, OSError) as error:
			return f"delivery-error:{type(error).__name__}"

	def publish(self, event: dict[str, Any]) -> bool:
		reason = self._deliver(event)
		if reason is None:
			return True
		self.outbox.append(
			{
				"destination": self.destination,
				"reason": reason,
				"attempts": 0,
				"queuedAtUtc": utc_now(),
				"event": event,
			}
		)
		return False

	def flush(self) -> int:
		if not self.url:
			return 0
		return self.outbox.replay(self.destination, self._deliver)


class Monitor:
	def __init__(self, settings: Settings) -> None:
		self.settings = settings
		self.audit = JsonLineStore(settings.data_dir / "audit.jsonl")
		self.outbox = JsonLineStore(settings.data_dir / "outbox.jsonl")
		self.eventbus = HttpEventPublisher(
			settings.eventbus_webhook_url, "korenet-infrastructure-errors", self.outbox, settings.timeout_seconds
		)
		self.teams = HttpEventPublisher(
			settings.teams_webhook_url, "teams-operations-alert", self.outbox, settings.timeout_seconds
		)
		self._state_lock = threading.Lock()
		self._last_results: list[ProbeResult] = []
		self._last_cycle_utc: str | None = None
		self._cycle_count = 0

	def _event(self, event_type: str, correlation_id: str, causation_id: str, **data: Any) -> dict[str, Any]:
		return {
			"correlationId": correlation_id,
			"causationId": causation_id,
			"tenantId": self.settings.tenant_id,
			"timestampUtc": utc_now(),
			"eventType": event_type,
			"source": SERVICE_NAME,
			"shadowMode": True,
			**data,
		}

	def probe(self, target: Target) -> ProbeResult:
		started = time.monotonic()
		request = Request(target.url, headers={"User-Agent": f"{SERVICE_NAME}/1.0"}, method="GET")
		status_code: int | None = None
		try:
			with urlopen(request, timeout=self.settings.timeout_seconds) as response:
				status_code = response.status
			healthy = status_code == target.expected_status
			detail = "status-matched" if healthy else f"expected-{target.expected_status}-got-{status_code}"
		except HTTPError as error:
			status_code = error.code
			healthy = False
			detail = f"http-error-{error.code}"
		except (URLError, TimeoutError, OSError) as error:
			healthy = False
			detail = f"connection-error:{type(error).__name__}"
		return ProbeResult(
			target=target.name,
			url=redact_url(target.url),
			healthy=healthy,
			status_code=status_code,
			latency_ms=round((time.monotonic() - started) * 1000),
			detail=detail,
			checked_at_utc=utc_now(),
		)

	def run_cycle(self) -> list[ProbeResult]:
		correlation_id = str(uuid.uuid4())
		causation_id = str(uuid.uuid4())
		replayed_delivery_count = self.eventbus.flush() + self.teams.flush()
		results = [self.probe(target) for target in self.settings.targets]
		cycle_event = self._event(
			"shadow.monitor.cycle.completed",
			correlation_id,
			causation_id,
			targetCount=len(results),
			healthyCount=sum(result.healthy for result in results),
			replayedDeliveryCount=replayed_delivery_count,
			results=[asdict(result) for result in results],
		)
		self.audit.append(cycle_event)
		LOGGER.info(json.dumps(cycle_event, separators=(",", ":")))

		for result in results:
			if result.healthy:
				continue
			error_event = self._event(
				"shadow.monitor.target.unhealthy",
				correlation_id,
				causation_id,
				severity="HIGH",
				topic="korenet-infrastructure-errors",
				error={"code": "TARGET_UNHEALTHY", "message": result.detail, "category": "infrastructure"},
				context=asdict(result),
			)
			self.audit.append(error_event)
			self.eventbus.publish(error_event)
			self.teams.publish(error_event)
			LOGGER.error(json.dumps(error_event, separators=(",", ":")))

		with self._state_lock:
			self._last_results = results
			self._last_cycle_utc = utc_now()
			self._cycle_count += 1
		return results

	def snapshot(self) -> dict[str, Any]:
		with self._state_lock:
			results = list(self._last_results)
			last_cycle_utc = self._last_cycle_utc
			cycle_count = self._cycle_count
		configured = bool(self.settings.targets)
		healthy = configured and cycle_count > 0 and all(result.healthy for result in results)
		return {
			"service": SERVICE_NAME,
			"shadowMode": True,
			"status": "healthy" if healthy else "degraded",
			"configured": configured,
			"cycleCount": cycle_count,
			"lastCycleUtc": last_cycle_utc,
			"results": [asdict(result) for result in results],
		}


def make_handler(monitor: Monitor) -> type[BaseHTTPRequestHandler]:
	class HealthHandler(BaseHTTPRequestHandler):
		def do_GET(self) -> None:
			if self.path not in {"/health", "/readyz"}:
				self.send_error(404)
				return
			snapshot = monitor.snapshot()
			ready = snapshot["status"] == "healthy"
			status = 200 if self.path == "/health" or ready else 503
			body = json.dumps(snapshot, separators=(",", ":")).encode("utf-8")
			self.send_response(status)
			self.send_header("Content-Type", "application/json")
			self.send_header("Content-Length", str(len(body)))
			self.end_headers()
			self.wfile.write(body)

		def log_message(self, format_string: str, *args: Any) -> None:
			LOGGER.info("health_request " + format_string, *args)

	return HealthHandler


def run_service(settings: Settings) -> int:
	monitor = Monitor(settings)
	stop_event = threading.Event()
	server = ThreadingHTTPServer((settings.host, settings.port), make_handler(monitor))

	def request_stop(signum: int, _frame: Any) -> None:
		LOGGER.info("shutdown_requested signal=%s", signum)
		stop_event.set()

	signal.signal(signal.SIGINT, request_stop)
	signal.signal(signal.SIGTERM, request_stop)
	server_thread = threading.Thread(target=server.serve_forever, name="health-server", daemon=True)
	server_thread.start()
	LOGGER.info("service_started host=%s port=%s shadowMode=true", settings.host, settings.port)
	try:
		while not stop_event.is_set():
			monitor.run_cycle()
			stop_event.wait(settings.interval_seconds)
	finally:
		server.shutdown()
		server.server_close()
		server_thread.join(timeout=5)
		LOGGER.info("service_stopped")
	return 0


def build_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(description="KoreNet read-only autonomous health monitor")
	parser.add_argument("--once", action="store_true", help="run exactly one monitoring cycle")
	return parser


def main(argv: list[str] | None = None) -> int:
	logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
	args = build_parser().parse_args(argv)
	try:
		settings = Settings.from_env()
		if args.once:
			monitor = Monitor(settings)
			results = monitor.run_cycle()
			print(json.dumps(monitor.snapshot(), indent=2))
			return 0 if results and all(result.healthy for result in results) else 2
		return run_service(settings)
	except (ValueError, OSError) as error:
		LOGGER.critical(
			json.dumps(
				{
					"correlationId": str(uuid.uuid4()),
					"causationId": str(uuid.uuid4()),
					"tenantId": os.getenv("KORENET_TENANT_ID", "unknown"),
					"timestampUtc": utc_now(),
					"eventType": "shadow.monitor.startup.failed",
					"source": SERVICE_NAME,
					"severity": "CRITICAL",
					"error": {"code": "INVALID_CONFIGURATION", "message": str(error)},
				},
				separators=(",", ":"),
			)
		)
		return 1


if __name__ == "__main__":
	sys.exit(main())
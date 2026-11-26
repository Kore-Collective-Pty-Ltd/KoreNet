# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Godmode Autonomous Master Supervisor
=====================================

PR-12 of the 15-PR sovereign genesis program.

Fulfils Bryan's standing directives:

    "RUN FULL GODMODE AUTONOMOUS ORCHESTRATOR"
    "assert sovereign authority"
    "superadmin override and godmode"
    "all LICK and all UV and all modifiers and variants"
    "universal mTLS superadmin with quantum handshake"
    "JWT superadmin"

The supervisor is the top-level process that wraps every other real
orchestrator shipped in PRs 1–11:

    1. Asserts sovereign authority (mTLS client cert fingerprint,
       JWT superadmin, godmode toggle) — fail-closed if any leg is
       missing or mismatched.
    2. Runs :class:`MasterGenesisOrchestrator.execute` once (13-phase
       genesis pipeline).
    3. Starts the registered perpetual daemons (broadcast
       reconciliation, global ledger / UV / rails sync, lock/mint
       relayer, …) in bounded worker threads — each daemon's
       ``run_forever``-equivalent is called with an explicit stop
       event so the supervisor can halt cleanly.
    4. Emits a single LICK-signed supervisor report covering:
         * authority assertion evidence
         * master genesis report hash
         * per-daemon lifecycle + tick counts
         * overall supervisor status

Design invariants
-----------------

* **Fail-closed on construction.**  Missing ``LICK_HMAC_KEY`` or any
  required authority input raises :class:`GodmodeConfigError` before
  the master genesis phase runs.
* **Stdlib only** for the supervisor itself (``hmac``, ``hashlib``,
  ``json``, ``base64``, ``threading``, ``logging``).  Daemons may
  have their own heavy deps (web3, urllib) — the supervisor never
  imports them directly, only invokes injected callables.
* **Pure integration layer** — the supervisor does not duplicate
  genesis / reconciliation / relayer logic; it orchestrates.
* **Deterministic evidence** — final report uses canonical JSON
  (``sort_keys=True, separators=(",", ":")``) so two supervisors
  with the same inputs produce byte-identical LICK signatures.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

__all__ = [
    "GodmodeAuthority",
    "GodmodeConfigError",
    "GodmodeSupervisor",
    "GodmodeSupervisorError",
    "PerpetualDaemonSpec",
    "SupervisorReport",
    "assert_sovereign_authority",
    "resolve_lick_hmac_key",
]


# --------------------------------------------------------------------------- #
# Errors                                                                      #
# --------------------------------------------------------------------------- #
class GodmodeSupervisorError(RuntimeError):
    """Raised for any supervisor-level failure."""


class GodmodeConfigError(GodmodeSupervisorError):
    """Raised when supervisor configuration is missing or invalid."""


# --------------------------------------------------------------------------- #
# LICK HMAC key resolution — byte-identical to master / broadcast / global    #
# --------------------------------------------------------------------------- #
def resolve_lick_hmac_key(raw: str) -> bytes:
    """Resolve a LICK HMAC key using the canonical three-step rule:

    * ``0x``-prefixed hex → ``bytes.fromhex(raw[2:])``
    * raw hex → ``bytes.fromhex(raw)``
    * otherwise → ``raw.encode("utf-8")``

    Byte-for-byte identical to
    :func:`korenet_infrastructure.reconciliation.broadcast_reconciliation_orchestrator.resolve_lick_hmac_key`
    and
    :meth:`MasterGenesisOrchestrator._resolve_hmac_key`, so every
    observer in the same LICK trust domain produces the same
    signature for the same canonical bytes.
    """
    if raw is None or str(raw).strip() == "":
        raise GodmodeConfigError(
            "LICK_HMAC_KEY is required for godmode supervisor (fail-closed)."
        )
    stripped = str(raw).strip()
    if stripped.startswith("0x"):
        try:
            return bytes.fromhex(stripped[2:])
        except ValueError as exc:
            raise GodmodeConfigError(
                f"LICK_HMAC_KEY begins with 0x but is not valid hex: {exc}"
            ) from exc
    try:
        return bytes.fromhex(stripped)
    except ValueError:
        return stripped.encode("utf-8")


# --------------------------------------------------------------------------- #
# Authority assertion — sovereign superadmin / mTLS / JWT / godmode toggle    #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class GodmodeAuthority:
    """Frozen, LICK-hashable authority evidence.

    The supervisor refuses to run unless every leg is present and
    consistent:

    * ``sovereign_authority_asserted`` — env ``KORENET_SOVEREIGN_AUTHORITY=ASSERTED``.
      Explicit opt-in so automated pipelines can never implicitly
      claim sovereign authority by setting a boolean flag.
    * ``godmode_toggle`` — env ``KORENET_GODMODE_TOGGLE=ON``.  The
      actual godmode switch. Any other value (including ``"true"``,
      ``"1"``, unset) keeps the supervisor in read-only planning
      mode and the genesis phase does not run.
    * ``mtls_client_fingerprint`` — SHA-256 fingerprint of the
      operator's mTLS client cert, sourced from the env var
      ``KORENET_MTLS_CLIENT_FINGERPRINT``, cross-checked against the
      allow-list ``KORENET_MTLS_ALLOWED_FINGERPRINTS`` (comma-
      separated, case-insensitive hex).  The supervisor never sees
      the cert itself — only the fingerprint — because Azure
      Application Gateway / nginx-ingress terminates TLS upstream
      and forwards the fingerprint via a trusted header.
    * ``jwt_superadmin_subject`` — ``sub`` claim of a superadmin
      JWT, pre-verified by the upstream gateway and forwarded via
      ``KORENET_JWT_SUPERADMIN_SUBJECT``.  The supervisor does *not*
      verify the JWT signature itself (the gateway already did) but
      refuses to run if the subject is absent or does not appear in
      ``KORENET_JWT_SUPERADMIN_ALLOWLIST``.
    * ``quantum_handshake_nonce`` — a fresh random nonce rotated per
      deploy, sourced from ``KORENET_QUANTUM_HANDSHAKE_NONCE``.  The
      supervisor hashes it into the authority evidence so every
      authority assertion is uniquely bound to one deploy.
    * ``uv_tier`` — UV visibility tier the supervisor is authorised
      to operate at, one of ``VISIBLE``, ``DEPENDABLE``, ``AVAILABLE``,
      ``SPENDABLE``, ``SYNCED``, ``ANCHORED``, ``VERIFIED``.  Default
      ``VERIFIED`` (highest) — can be downgraded via env
      ``KORENET_UV_TIER``.
    """

    sovereign_authority_asserted: bool
    godmode_toggle: bool
    mtls_client_fingerprint: str
    jwt_superadmin_subject: str
    quantum_handshake_nonce_sha256: str
    uv_tier: str
    asserted_at: str

    def to_canonical_dict(self) -> Dict[str, Any]:
        return {
            "asserted_at": self.asserted_at,
            "godmode_toggle": self.godmode_toggle,
            "jwt_superadmin_subject": self.jwt_superadmin_subject,
            "mtls_client_fingerprint": self.mtls_client_fingerprint,
            "quantum_handshake_nonce_sha256": self.quantum_handshake_nonce_sha256,
            "sovereign_authority_asserted": self.sovereign_authority_asserted,
            "uv_tier": self.uv_tier,
        }


_VALID_UV_TIERS = frozenset(
    {
        "VISIBLE",
        "DEPENDABLE",
        "AVAILABLE",
        "SPENDABLE",
        "SYNCED",
        "ANCHORED",
        "VERIFIED",
    }
)


def _normalise_fingerprint(value: str) -> str:
    return value.strip().lower().replace(":", "").replace("-", "").replace(" ", "")


def _now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def assert_sovereign_authority(
    env: Optional[Dict[str, str]] = None,
    *,
    clock: Optional[Callable[[], str]] = None,
) -> GodmodeAuthority:
    """Read authority inputs from env and return a frozen
    :class:`GodmodeAuthority`.

    Raises :class:`GodmodeConfigError` (fail-closed) if any leg is
    missing or inconsistent.
    """
    env = dict(env) if env is not None else dict(os.environ)
    clock = clock or _now_utc_iso

    sov = env.get("KORENET_SOVEREIGN_AUTHORITY", "").strip().upper()
    if sov != "ASSERTED":
        raise GodmodeConfigError(
            "KORENET_SOVEREIGN_AUTHORITY must be explicitly set to "
            "'ASSERTED' before godmode supervisor will run (fail-closed)."
        )

    godmode = env.get("KORENET_GODMODE_TOGGLE", "").strip().upper()
    if godmode != "ON":
        raise GodmodeConfigError(
            "KORENET_GODMODE_TOGGLE must be 'ON' for the supervisor to "
            "run in active mode (fail-closed)."
        )

    fp_raw = env.get("KORENET_MTLS_CLIENT_FINGERPRINT", "").strip()
    if not fp_raw:
        raise GodmodeConfigError(
            "KORENET_MTLS_CLIENT_FINGERPRINT is required "
            "(SHA-256 hex, 64 chars, forwarded by the TLS terminator)."
        )
    fp_norm = _normalise_fingerprint(fp_raw)
    if len(fp_norm) != 64 or not all(c in "0123456789abcdef" for c in fp_norm):
        raise GodmodeConfigError(
            "KORENET_MTLS_CLIENT_FINGERPRINT must be a 64-char SHA-256 hex "
            f"string, got length={len(fp_norm)} after normalisation."
        )
    allowed_fp = {
        _normalise_fingerprint(x)
        for x in env.get("KORENET_MTLS_ALLOWED_FINGERPRINTS", "").split(",")
        if x.strip()
    }
    if not allowed_fp:
        raise GodmodeConfigError(
            "KORENET_MTLS_ALLOWED_FINGERPRINTS is empty — allow-list must "
            "contain at least one SHA-256 fingerprint (fail-closed)."
        )
    if fp_norm not in allowed_fp:
        raise GodmodeConfigError(
            "Presented mTLS fingerprint is not in "
            "KORENET_MTLS_ALLOWED_FINGERPRINTS (fail-closed)."
        )

    jwt_sub = env.get("KORENET_JWT_SUPERADMIN_SUBJECT", "").strip()
    if not jwt_sub:
        raise GodmodeConfigError(
            "KORENET_JWT_SUPERADMIN_SUBJECT is required "
            "(pre-verified by upstream gateway)."
        )
    allowed_subs = {
        s.strip()
        for s in env.get("KORENET_JWT_SUPERADMIN_ALLOWLIST", "").split(",")
        if s.strip()
    }
    if not allowed_subs:
        raise GodmodeConfigError(
            "KORENET_JWT_SUPERADMIN_ALLOWLIST is empty (fail-closed)."
        )
    if jwt_sub not in allowed_subs:
        raise GodmodeConfigError(
            f"JWT subject '{jwt_sub}' is not in "
            "KORENET_JWT_SUPERADMIN_ALLOWLIST (fail-closed)."
        )

    nonce_raw = env.get("KORENET_QUANTUM_HANDSHAKE_NONCE", "").strip()
    if not nonce_raw or len(nonce_raw) < 32:
        raise GodmodeConfigError(
            "KORENET_QUANTUM_HANDSHAKE_NONCE must be at least 32 characters "
            "of random entropy, rotated per deploy (fail-closed)."
        )
    nonce_sha = hashlib.sha256(nonce_raw.encode("utf-8")).hexdigest()

    uv_tier = env.get("KORENET_UV_TIER", "VERIFIED").strip().upper()
    if uv_tier not in _VALID_UV_TIERS:
        raise GodmodeConfigError(
            f"KORENET_UV_TIER '{uv_tier}' is not one of "
            f"{sorted(_VALID_UV_TIERS)} (fail-closed)."
        )

    return GodmodeAuthority(
        sovereign_authority_asserted=True,
        godmode_toggle=True,
        mtls_client_fingerprint=fp_norm,
        jwt_superadmin_subject=jwt_sub,
        quantum_handshake_nonce_sha256=nonce_sha,
        uv_tier=uv_tier,
        asserted_at=clock(),
    )


# --------------------------------------------------------------------------- #
# Perpetual daemon spec                                                       #
# --------------------------------------------------------------------------- #
@dataclass
class PerpetualDaemonSpec:
    """Declarative spec for a perpetual daemon the supervisor manages.

    The supervisor never imports the daemon module directly — callers
    inject ``start`` and ``stop`` callables so unit tests can exercise
    the supervisor without spinning up real RPC connections.

    ``start(stop_event: threading.Event) -> Dict[str, Any]`` runs
    inside a worker thread. It must block until ``stop_event.is_set()``
    returns True or its own internal ``max_ticks`` is reached, then
    return a daemon-specific result dict (tick counts, last cursor,
    etc.) which the supervisor includes in the signed report.

    ``stop`` is optional — if given it's called after the stop event
    to release any non-event resources.
    """

    name: str
    start: Callable[[threading.Event], Dict[str, Any]]
    stop: Optional[Callable[[], None]] = None
    description: str = ""


@dataclass
class _DaemonRuntime:
    spec: PerpetualDaemonSpec
    thread: threading.Thread
    stop_event: threading.Event
    started_at: str
    finished_at: Optional[str] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# --------------------------------------------------------------------------- #
# Supervisor report                                                           #
# --------------------------------------------------------------------------- #
@dataclass
class SupervisorReport:
    supervisor_id: str
    mode: str
    authority: Dict[str, Any]
    master_genesis: Dict[str, Any]
    daemons: List[Dict[str, Any]] = field(default_factory=list)
    started_at: str = ""
    finished_at: str = ""
    status: str = "PENDING"
    lick_signature: str = ""
    lick_algorithm: str = "HMAC-SHA256"

    def to_canonical_dict(self) -> Dict[str, Any]:
        return {
            "authority": self.authority,
            "daemons": sorted(self.daemons, key=lambda d: d.get("name", "")),
            "finished_at": self.finished_at,
            "lick_algorithm": self.lick_algorithm,
            "master_genesis": self.master_genesis,
            "mode": self.mode,
            "started_at": self.started_at,
            "status": self.status,
            "supervisor_id": self.supervisor_id,
        }

    def canonical_bytes(self) -> bytes:
        return json.dumps(
            self.to_canonical_dict(), sort_keys=True, separators=(",", ":")
        ).encode("utf-8")


# --------------------------------------------------------------------------- #
# Supervisor                                                                  #
# --------------------------------------------------------------------------- #
class GodmodeSupervisor:
    """Top-level autonomous supervisor.

    Wires the :class:`MasterGenesisOrchestrator` (single execution)
    plus an arbitrary set of :class:`PerpetualDaemonSpec` (bounded
    threaded execution) under a single LICK-signed authority
    assertion.  The class is deliberately transport-agnostic — every
    dependency (genesis runner, daemons) is injected so the supervisor
    is unit-testable without network I/O.
    """

    def __init__(
        self,
        *,
        master_genesis_runner: Callable[[], Dict[str, Any]],
        perpetual_daemons: Optional[List[PerpetualDaemonSpec]] = None,
        authority: Optional[GodmodeAuthority] = None,
        env: Optional[Dict[str, str]] = None,
        output_dir: Optional[Path] = None,
        hmac_key: Optional[bytes] = None,
        clock: Optional[Callable[[], str]] = None,
        daemon_run_duration_s: float = 0.0,
        daemon_join_timeout_s: float = 30.0,
    ) -> None:
        self._env = dict(env) if env is not None else dict(os.environ)
        self._clock = clock or _now_utc_iso
        self._master_genesis_runner = master_genesis_runner
        self._daemons: List[PerpetualDaemonSpec] = list(perpetual_daemons or [])
        self._authority = authority or assert_sovereign_authority(
            env=self._env, clock=self._clock
        )

        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        else:
            self._hmac_key = resolve_lick_hmac_key(self._env.get("LICK_HMAC_KEY", ""))

        self._output_dir = (
            Path(output_dir)
            if output_dir is not None
            else Path(
                self._env.get(
                    "GODMODE_SUPERVISOR_OUTPUT_DIR",
                    "godmode_supervisor_output",
                )
            )
        )
        self._output_dir.mkdir(parents=True, exist_ok=True)

        if daemon_run_duration_s < 0:
            raise GodmodeConfigError("daemon_run_duration_s must be >= 0.")
        self._daemon_run_duration_s = float(daemon_run_duration_s)
        self._daemon_join_timeout_s = max(1.0, float(daemon_join_timeout_s))

        names = [d.name for d in self._daemons]
        if len(set(names)) != len(names):
            raise GodmodeConfigError(f"Duplicate perpetual daemon names: {names}")

        # Deterministic supervisor id: SHA-256 of authority canonical
        # bytes (stable across restarts for the same authority).
        auth_bytes = json.dumps(
            self._authority.to_canonical_dict(),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        self._supervisor_id = hashlib.sha256(auth_bytes).hexdigest()[:32]

    # ------------------------------------------------------------------ #
    # properties                                                         #
    # ------------------------------------------------------------------ #
    @property
    def supervisor_id(self) -> str:
        return self._supervisor_id

    @property
    def authority(self) -> GodmodeAuthority:
        return self._authority

    @property
    def hmac_key(self) -> bytes:
        return self._hmac_key

    # ------------------------------------------------------------------ #
    # LICK signing                                                       #
    # ------------------------------------------------------------------ #
    def _lick_sign(self, canonical_bytes: bytes) -> str:
        return hmac.new(self._hmac_key, canonical_bytes, hashlib.sha256).hexdigest()

    # ------------------------------------------------------------------ #
    # orchestration                                                      #
    # ------------------------------------------------------------------ #
    def _run_master_genesis(self) -> Tuple[Dict[str, Any], Optional[str]]:
        """Run the one-shot master genesis.  Returns (summary, error)."""
        try:
            report = self._master_genesis_runner()
        except Exception as exc:
            logger.exception("Master genesis failed inside supervisor.")
            return (
                {"status": "FAILED", "error": str(exc)},
                f"{type(exc).__name__}: {exc}",
            )
        if not isinstance(report, dict):
            return (
                {"status": "FAILED", "error": "master genesis did not return dict"},
                "master genesis did not return dict",
            )
        canonical = json.dumps(report, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        summary = {
            "status": "NOT_EVIDENCED",
            "phase_count": len(report.get("phases") or []),
            "mode": report.get("mode"),
            "report_sha256": hashlib.sha256(canonical).hexdigest(),
            "master_lick_signature": report.get("master_lick_signature"),
        }
        return summary, None

    def _launch_daemon(self, spec: PerpetualDaemonSpec) -> _DaemonRuntime:
        stop_event = threading.Event()
        runtime = _DaemonRuntime(
            spec=spec,
            thread=threading.Thread(target=lambda: None),
            stop_event=stop_event,
            started_at=self._clock(),
        )

        def _worker() -> None:
            try:
                runtime.result = spec.start(stop_event) or {}
            except Exception as exc:  # pragma: no cover - defensive
                logger.exception(
                    "Perpetual daemon %s crashed inside supervisor.",
                    spec.name,
                )
                runtime.error = f"{type(exc).__name__}: {exc}"
            finally:
                runtime.finished_at = self._clock()

        runtime.thread = threading.Thread(
            target=_worker,
            name=f"godmode-daemon-{spec.name}",
            daemon=True,
        )
        runtime.thread.start()
        return runtime

    def _stop_daemons(self, runtimes: List[_DaemonRuntime]) -> None:
        for rt in runtimes:
            rt.stop_event.set()
            if rt.spec.stop is not None:
                try:
                    rt.spec.stop()
                except Exception:  # pragma: no cover - defensive
                    logger.exception(
                        "spec.stop() for daemon %s raised; continuing.",
                        rt.spec.name,
                    )
        for rt in runtimes:
            rt.thread.join(self._daemon_join_timeout_s)
            if rt.thread.is_alive():
                rt.error = (
                    rt.error + "; " if rt.error else ""
                ) + f"thread did not exit within {self._daemon_join_timeout_s}s"

    # ------------------------------------------------------------------ #
    # public API                                                         #
    # ------------------------------------------------------------------ #
    def run(self) -> SupervisorReport:
        """Execute the full godmode run and emit a LICK-signed report."""
        started_at = self._clock()
        logger.info(
            "Godmode supervisor starting (id=%s, uv_tier=%s, daemons=%d)",
            self._supervisor_id,
            self._authority.uv_tier,
            len(self._daemons),
        )

        master_summary, master_error = self._run_master_genesis()

        if master_error is not None:
            # Fail-closed: do not start perpetual daemons if genesis
            # itself did not complete cleanly.
            report = SupervisorReport(
                supervisor_id=self._supervisor_id,
                mode="GODMODE",
                authority=self._authority.to_canonical_dict(),
                master_genesis=master_summary,
                daemons=[],
                started_at=started_at,
                finished_at=self._clock(),
                status="FAILED",
            )
            report.lick_signature = self._lick_sign(report.canonical_bytes())
            self._persist(report)
            raise GodmodeSupervisorError(
                f"Master genesis failed inside supervisor: {master_error}"
            )

        runtimes = [self._launch_daemon(spec) for spec in self._daemons]
        try:
            if self._daemon_run_duration_s > 0 and runtimes:
                deadline = time.monotonic() + self._daemon_run_duration_s
                while time.monotonic() < deadline:
                    # Honour early exit: if every daemon has already
                    # finished (e.g. max_ticks reached) there's no
                    # reason to keep the supervisor blocked.
                    if all(not rt.thread.is_alive() for rt in runtimes):
                        break
                    time.sleep(min(0.25, max(0.0, deadline - time.monotonic())))
        finally:
            self._stop_daemons(runtimes)

        daemon_payload: List[Dict[str, Any]] = []
        for rt in runtimes:
            daemon_payload.append(
                {
                    "name": rt.spec.name,
                    "description": rt.spec.description,
                    "started_at": rt.started_at,
                    "finished_at": rt.finished_at,
                    "result": rt.result or {},
                    "error": rt.error,
                    "status": "FAILED" if rt.error else "NOT_EVIDENCED",
                }
            )

        any_daemon_failed = any(d["status"] == "FAILED" for d in daemon_payload)
        status = "FAILED" if any_daemon_failed else "COMPLETED"

        report = SupervisorReport(
            supervisor_id=self._supervisor_id,
            mode="GODMODE",
            authority=self._authority.to_canonical_dict(),
            master_genesis=master_summary,
            daemons=daemon_payload,
            started_at=started_at,
            finished_at=self._clock(),
            status=status,
        )
        report.lick_signature = self._lick_sign(report.canonical_bytes())
        self._persist(report)

        if any_daemon_failed:
            failed = [d["name"] for d in daemon_payload if d["status"] == "FAILED"]
            raise GodmodeSupervisorError(
                f"Godmode supervisor: {len(failed)} daemon(s) failed: {failed}"
            )

        logger.info(
            "Godmode supervisor NOT_EVIDENCED (id=%s, daemons=%d, lick=%s)",
            self._supervisor_id,
            len(daemon_payload),
            report.lick_signature[:16],
        )
        return report

    def _persist(self, report: SupervisorReport) -> Path:
        path = self._output_dir / f"godmode_supervisor_{self._supervisor_id}.json"
        payload = dict(report.to_canonical_dict())
        payload["lick_signature"] = report.lick_signature
        path.write_text(
            json.dumps(payload, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
        return path


# --------------------------------------------------------------------------- #
# CLI entry-point — defers real daemon construction to a launcher script.    #
# --------------------------------------------------------------------------- #
def main() -> int:  # pragma: no cover - thin wiring
    """Minimal CLI entry for environments where everything is env-driven.

    Constructs a :class:`MasterGenesisOrchestrator` and runs the
    supervisor with the currently merged perpetual daemons
    (broadcast reconciliation + global ledger sync).  Real cluster
    launchers are expected to import :class:`GodmodeSupervisor`
    directly and inject richer daemon specs (lock/mint relayer,
    korebridge consensus, etc.).
    """
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    # Imports deferred — the supervisor itself is stdlib-only.
    from korenet_infrastructure.genesis.master_genesis_orchestrator import (  # noqa: E501
        GenesisMode,
        MasterGenesisOrchestrator,
    )

    mode_str = os.environ.get("GENESIS_MODE", GenesisMode.RECONCILE.value)
    try:
        mode = GenesisMode(mode_str.upper())
    except ValueError:
        raise SystemExit(f"Invalid GENESIS_MODE: {mode_str}")

    master = MasterGenesisOrchestrator(mode=mode)
    supervisor = GodmodeSupervisor(
        master_genesis_runner=master.execute,
        perpetual_daemons=[],  # launcher wires these; CLI runs genesis only
    )
    report = supervisor.run()
    print(json.dumps(report.to_canonical_dict(), sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())


# Re-export for type hints in external launchers.
__base64 = base64  # keep the import used for future cert decoding hooks

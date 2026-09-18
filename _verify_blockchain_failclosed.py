"""Fail-closed verification for the remediated blockchain modules.

Chain client libraries (bitcoinlib / tronpy) are stubbed so the remediated
control flow can be exercised without a node or network. No chain data is
produced or asserted by these stubs.
"""
from __future__ import annotations

import asyncio
import importlib.util
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parent
ENHANCED = ROOT / "layer-3-blockchain" / "enhanced"

RESULTS: list[tuple[str, bool, str]] = []


def _stub(name: str, **attrs) -> None:
    if name in sys.modules:
        return
    mod = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(mod, key, value)
    sys.modules[name] = mod


def install_stubs() -> None:
    try:
        import bitcoinlib  # noqa: F401
    except ModuleNotFoundError:
        _stub("bitcoinlib")
        _stub("bitcoinlib.wallets", Wallet=object)
        _stub("bitcoinlib.transactions", Transaction=object)
        sys.modules["bitcoinlib"].wallets = sys.modules["bitcoinlib.wallets"]
        sys.modules["bitcoinlib"].transactions = sys.modules["bitcoinlib.transactions"]
    try:
        import tronpy  # noqa: F401
    except ModuleNotFoundError:

        class _Tron:
            def __init__(self, *a, **k):
                pass

        _stub("tronpy", Tron=_Tron)
        _stub("tronpy.keys", PrivateKey=object)
        _stub("tronpy.providers", HTTPProvider=object)
        sys.modules["tronpy"].keys = sys.modules["tronpy.keys"]
        sys.modules["tronpy"].providers = sys.modules["tronpy.providers"]


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, ENHANCED / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def check(label: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((label, ok, detail))


async def verify_quantum() -> None:
    qcs = load("quantum_crypto_service")
    svc = qcs.QuantumCryptographyService()

    for algo in (
        qcs.PostQuantumAlgorithm.DILITHIUM_3,
        qcs.PostQuantumAlgorithm.KYBER_768,
        qcs.PostQuantumAlgorithm.SPHINCS_SHA256_256F,
    ):
        try:
            await svc._generate_pq_key_pair(algo, qcs.SecurityLevel.LEVEL_3)
            check(f"pq_keygen_fails_closed[{algo.value}]", False, "returned fabricated keys")
        except NotImplementedError:
            check(f"pq_keygen_fails_closed[{algo.value}]", True)

    try:
        await svc._create_pq_signature(b"\x00" * 32, types.SimpleNamespace(algorithm="X"))
        check("pq_sign_fails_closed", False, "emitted an HMAC as a PQ signature")
    except NotImplementedError:
        check("pq_sign_fails_closed", True)

    verified = await svc._verify_pq_signature(
        b"DILITHIUM_3:" + b"\x01" * 32,
        b"\x00" * 32,
        b"\x01" * 32,
        qcs.PostQuantumAlgorithm.DILITHIUM_3,
    )
    check("pq_verify_returns_false", verified is False, f"returned {verified!r}")

    pub, priv = await svc._generate_classical_key_pair(
        qcs.ClassicalAlgorithm.RSA_2048, qcs.SecurityLevel.LEVEL_3
    )
    check(
        "rsa_keygen_works",
        pub.startswith(b"-----BEGIN PUBLIC KEY")
        and priv.startswith(b"-----BEGIN PRIVATE KEY"),
        f"pub={pub[:32]!r}",
    )

    digest = b"\x11" * 32
    key = types.SimpleNamespace(
        algorithm=qcs.ClassicalAlgorithm.RSA_2048,
        private_key_encrypted=await svc._encrypt_private_key(priv),
    )
    sig = await svc._create_classical_signature(digest, key)
    good = await svc._verify_classical_signature(
        sig, digest, pub, qcs.ClassicalAlgorithm.RSA_2048
    )
    bad = await svc._verify_classical_signature(
        sig, b"\x22" * 32, pub, qcs.ClassicalAlgorithm.RSA_2048
    )
    check("rsa_verify_accepts_valid", good is True, f"returned {good!r}")
    check("rsa_verify_rejects_tampered", bad is False, f"returned {bad!r}")


async def verify_fabric() -> None:
    hfn = load("hyperledger_fabric_network")
    mgr = hfn.HyperledgerFabricNetworkManager()

    for name, fn in (
        ("_build_crypto_config", lambda: mgr._build_crypto_config(None)),
        ("_build_configtx", lambda: mgr._build_configtx(None)),
        (
            "_generate_bitcoin_htlc_script",
            lambda: mgr._generate_bitcoin_htlc_script("a", "b"),
        ),
    ):
        try:
            fn()
            check(f"{name}_fails_closed", False, "returned an empty/placeholder value")
        except NotImplementedError:
            check(f"{name}_fails_closed", True)

    try:
        await mgr._generate_relay_proof("tx", "hash")
        check("_generate_relay_proof_fails_closed", False, "returned a fabricated proof")
    except NotImplementedError:
        check("_generate_relay_proof_fails_closed", True)

    lock = await mgr._lock_asset_on_fabric("ASSET-1", 10.0, "deadbeef")
    check(
        "lock_asset_no_fabricated_txid",
        lock.get("success") is False and "tx_id" not in lock,
        f"returned {lock!r}",
    )

    stored = await mgr._store_bridge_record({"bridge_id": "X"})
    check("store_bridge_record_reports_false", stored is False, f"returned {stored!r}")

    for network, fn in (
        ("Ethereum", mgr.bridge_to_ethereum),
        ("Bitcoin", mgr.bridge_to_bitcoin),
        ("TRON", mgr.bridge_to_tron),
        ("HyperledgerFabric", mgr.bridge_to_hyperledger),
    ):
        out = await fn("ASSET-1", 10.0, "recipient")
        check(
            f"bridge_to[{network}]_fails_closed",
            out.get("status") == "failed" and not out.get("lock_tx_id"),
            f"returned {out!r}",
        )

    healthy = await mgr._check_container_health("korenet-nonexistent-container-xyz")
    check("container_health_unknown_is_false", healthy is False, f"returned {healthy!r}")

    env = mgr._get_peer_environment(
        None,
        hfn.OrganizationConfig(
            org_name="Org1",
            org_id="org1",
            msp_id="Org1MSP",
            domain="org1.example.com",
            peer_count=1,
        ),
        0,
    )
    check(
        "peer_env_populated",
        env.get("CORE_PEER_LOCALMSPID") == "Org1MSP" and "CORE_PEER_ADDRESS" in env,
        f"returned {env!r}",
    )

    failed_cmd = await mgr._execute_peer_command(
        None, ["korenet-no-such-binary-xyz", "--version"]
    )
    check(
        "peer_command_failure_not_success",
        failed_cmd.get("success") is False and failed_cmd.get("transaction_id") is None,
        f"returned {failed_cmd!r}",
    )


async def verify_multichain() -> None:
    mcc = load("multi_chain_connector")
    conn = mcc.MultiChainConnector()

    btc = await conn._get_bitcoin_transaction_status("0" * 64)
    check(
        "btc_status_not_fabricated",
        btc.get("status") != mcc.TransactionStatus.CONFIRMED.value
        and btc.get("confirmations") in (None, 0),
        f"returned {btc!r}",
    )

    tx = mcc.CrossChainTransaction(
        tx_id="BR-1",
        source_chain=mcc.ChainType.ETHEREUM,
        destination_chain=mcc.ChainType.TRON,
        source_tx_hash=None,
        destination_tx_hash=None,
        asset_id="USDT",
        amount=mcc.Decimal("1"),
        sender_address="0x1",
        receiver_address="T1",
        bridge_status=mcc.BridgeStatus.INITIATED,
        created_at="",
        updated_at="",
    )
    conn.cross_chain_transactions["BR-1"] = tx
    await conn._execute_bridge_operation("BR-1")
    check(
        "bridge_execution_fails_closed",
        tx.bridge_status == mcc.BridgeStatus.FAILED and bool(tx.error_message),
        f"status={tx.bridge_status!r}",
    )


async def main() -> int:
    install_stubs()
    for stage in (verify_quantum, verify_fabric, verify_multichain):
        try:
            await stage()
        except Exception as exc:  # record the failure instead of aborting the run
            check(f"{stage.__name__}_completed", False, f"{type(exc).__name__}: {exc}")

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    lines = [
        f"{'PASS' if ok else 'FAIL'}  {label}" + (f"  <- {detail}" if not ok else "")
        for label, ok, detail in RESULTS
    ]
    lines.append("")
    lines.append(f"passed={passed} failed={len(RESULTS) - passed} total={len(RESULTS)}")
    report = "\n".join(lines)
    print(report)
    (ROOT / "_verify_blockchain_failclosed.report.txt").write_text(
        report + "\n", encoding="utf-8"
    )
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

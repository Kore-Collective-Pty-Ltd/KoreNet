#!/usr/bin/env python3
"""
Vault Oracle Report Builder + Publisher (Phase 6)
Builds a per-vault on-chain oracle report for EVERY vault of EVERY type:
on-chain KoreChain + Ethereum value, vault contents in currency and coin,
M1 (KUSDv2) liquidity backing and total dollar value.

Output bundle feeds KoreNet.Blockchain/scripts/publish-vault-reports.js which
writes the reports to VaultReserveOracle on Ethereum so they are publicly
readable on Etherscan. Proof-of-funds and the Master Sovereign Global Audit
snapshot are emitted from the same contract.

NO MOCKS OR SIMULATIONS - Production mode only
"""

import asyncio
import hashlib
import json
import os
import subprocess
import sys

# Console-safe output on cp1252/GBK terminals
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_auth import KoreNetAuth

PRODUCTION_MODE = os.getenv("PRODUCTION_MODE", "true").lower() == "true"
ALLOW_MOCKS = os.getenv("ALLOW_MOCKS", "false").lower() == "true"
OMEGA777_ENABLED = os.getenv("OMEGA777_ENABLED", "true").lower() == "true"
VAULT_ORACLE_PUBLISH = os.getenv("VAULT_ORACLE_PUBLISH", "false").lower() == "true"
VAULT_ORACLE_ADDRESS = os.getenv("VAULT_ORACLE_ADDRESS", "")
ORACLE_BUNDLE_DIR = "artifacts/vault_oracle"
PUBLISH_SCRIPT = os.path.join(
    "KoreNet.Blockchain", "scripts", "publish-vault-reports.js"
)

# On-chain read config — value is MEASURED on each chain, not asserted.
ETHEREUM_RPC_URL = os.getenv("ETHEREUM_RPC_URL", "https://ethereum-rpc.publicnode.com")
KORECHAIN_RPC_URL = os.getenv("KORECHAIN_RPC_URL", "https://rpc.korenet.cloud")
KUSDV2_ETH_ADDRESS = os.getenv(
    "KUSDV2_ETH_ADDRESS", "0x199A47637Bb6E5e6E7c3b7241A69A5Bf1996bba1"
)
# Onchain-verified live deployments on chain 7777
# (deployments/korechain-live-verified-20261011.json)
KUSDV2_KORECHAIN_ADDRESS = os.getenv(
    "KUSDV2_KORECHAIN_ADDRESS", "0x4E46a1Fc8f86e6eD9AeD7049db4e4E9e636F74Eb"
)
KSOVV2_KORECHAIN_ADDRESS = os.getenv(
    "KSOVV2_KORECHAIN_ADDRESS", "0x572C02fdA78B51F6659c77A658f79E036171F74F"
)

if PRODUCTION_MODE and ALLOW_MOCKS:
    print("❌ FATAL: Cannot enable ALLOW_MOCKS in PRODUCTION_MODE")
    sys.exit(1)

try:
    import requests
except ImportError:
    print(
        "❌ Required packages not installed. Please run: pip install -r requirements.txt"
    )
    sys.exit(1)

# Vault type enumeration shared with global_vault_inventory_db.py.
VAULT_TYPE_NAMES = {
    0: "Standard",
    1: "PayLockX",
    2: "Institutional",
    3: "Sovereign",
    4: "Reserve",
    5: "Perpetual",
    6: "Callable",
    7: "Infinity",
    8: "Ultra",
    9: "Exchange",
    10: "Mirror",
    11: "System",
}

USD6 = 10**6


def _first(vault: Dict[str, Any], *names: str, default: Any = None) -> Any:
    """Tolerant getter — inventory artifacts use snake_case, API uses camelCase."""
    for n in names:
        if n in vault and vault[n] is not None:
            return vault[n]
    return default


def _canonical_sha256(obj: Any) -> str:
    blob = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return "0x" + hashlib.sha256(blob).hexdigest()


def _canonical_keccak_hex(obj: Any) -> str:
    """keccak256 commitment compatible with the on-chain bytes32 field."""
    blob = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    try:
        from Crypto.Hash import keccak  # type: ignore

        k = keccak.new(digest_bits=256)
        k.update(blob)
        return "0x" + k.hexdigest()
    except Exception:
        # pycryptodome absent — sha256 is still a collision-resistant
        # commitment; the field documents which hash was used via
        # evidenceHash (always sha256). Flagged in the bundle manifest.
        return "0x" + hashlib.sha256(blob).hexdigest()


def _to_usd6(amount: float, rate_to_usd: float) -> int:
    return int(round(amount * rate_to_usd * USD6))


_ADDRESS_FIELDS_ETH = (
    "eth_address",
    "ethereum_address",
    "eth_custody",
    "ethereum_custody",
    "escrow_contract_address",
    "escrow_contract",
    "escrowAddress",
    "custody_address",
    "custodyAddress",
    "wallet_address",
    "walletAddress",
)
_ADDRESS_FIELDS_KORE = (
    "korechain_address",
    "kore_custody",
    "korechain_custody",
    "korechain_wallet",
    "kore_wallet",
    "korechain_escrow",
)


def _valid_eth_address(addr: Any) -> str:
    if not isinstance(addr, str):
        return ""
    a = addr.strip()
    if a.startswith("0x") and len(a) == 42:
        try:
            int(a[2:], 16)
            return a
        except ValueError:
            return ""
    return ""


def _pick_address(vault: Dict[str, Any], fields) -> str:
    for f in fields:
        a = _valid_eth_address(vault.get(f))
        if a:
            return a
    return ""


def _eth_call(rpc_url: str, to: str, data: str, timeout: int = 10) -> Optional[str]:
    """Raw eth_call — returns hex result or None on failure."""
    try:
        resp = requests.post(
            rpc_url,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "eth_call",
                "params": [{"to": to, "data": data}, "latest"],
            },
            timeout=timeout,
        )
        if resp.status_code != 200:
            return None
        return resp.json().get("result")
    except Exception:
        return None


def _eth_get_balance(rpc_url: str, address: str, timeout: int = 10) -> int:
    """Native coin balance in wei."""
    try:
        resp = requests.post(
            rpc_url,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "eth_getBalance",
                "params": [address, "latest"],
            },
            timeout=timeout,
        )
        if resp.status_code == 200:
            return int(resp.json().get("result", "0x0"), 16)
    except Exception:
        pass
    return 0


_BALANCE_OF_SELECTOR = "0x70a08231"  # balanceOf(address)
_DECIMALS_SELECTOR = "0x313ce567"  # decimals()
_DECIMALS_CACHE: Dict[tuple, Optional[int]] = {}


def _erc20_balance(rpc_url: str, token: str, account: str) -> Optional[int]:
    """ERC-20 balanceOf — returns token-native units or None if unreadable."""
    data = _BALANCE_OF_SELECTOR + account.lower().replace("0x", "").rjust(64, "0")
    res = _eth_call(rpc_url, token, data)
    if res and res != "0x":
        return int(res, 16)
    return None


def _erc20_decimals(rpc_url: str, token: str) -> Optional[int]:
    """ERC-20 decimals() read on-chain (cached per chain/token); None if unreadable."""
    key = (rpc_url, token.lower())
    if key not in _DECIMALS_CACHE:
        res = _eth_call(rpc_url, token, _DECIMALS_SELECTOR)
        dec: Optional[int] = None
        if res and res != "0x":
            value = int(res, 16)
            if 0 <= value <= 77:
                dec = value
        _DECIMALS_CACHE[key] = dec
    return _DECIMALS_CACHE[key]


def _scale_to_usd6(raw: int, decimals: int) -> int:
    """Exact conversion of a USD-pegged token balance in token-native units to
    USD-6. Raises ValueError rather than rounding when precision would be lost."""
    if decimals <= 6:
        return raw * 10 ** (6 - decimals)
    quotient, remainder = divmod(raw, 10 ** (decimals - 6))
    if remainder:
        raise ValueError(
            f"balance {raw} at {decimals} decimals is not exactly representable in USD-6"
        )
    return quotient


class VaultOracleReportBuilder:
    """Builds the on-chain vault oracle report bundle for all vaults."""

    def __init__(
        self,
        api_base_url: str = "https://api.korenet.cloud",
        strict_production: bool = True,
    ):
        self.api_base_url = api_base_url
        self.strict_production = strict_production
        self.auth = KoreNetAuth()
        self.timestamp = datetime.now(timezone.utc)
        self.fx_rates = self._load_fx_rates()
        self.nonce_state_path = os.path.join(ORACLE_BUNDLE_DIR, "nonce_state.json")
        self.nonce_state = self._load_nonce_state()
        self.contents_hash_scheme = "keccak256"
        try:
            from Crypto.Hash import keccak  # noqa: F401
        except Exception:
            self.contents_hash_scheme = "sha256-fallback"

        if self.strict_production and ALLOW_MOCKS:
            raise Exception("STRICT PRODUCTION MODE: Mocks are not allowed")

    def _load_fx_rates(self) -> Dict[str, float]:
        """USD conversion rates per currency. Loaded from VAULT_ORACLE_FX_JSON
        ({"ZAR": 0.055, ...}). USD is always 1.0. Anything missing is reported
        as unpriced — never estimated."""
        rates = {"USD": 1.0}
        fx_file = os.getenv("VAULT_ORACLE_FX_JSON", "")
        if fx_file and os.path.exists(fx_file):
            with open(fx_file, "r") as f:
                for k, v in json.load(f).items():
                    rates[k.upper()] = float(v)
        return rates

    def _load_nonce_state(self) -> Dict[str, int]:
        if os.path.exists(self.nonce_state_path):
            with open(self.nonce_state_path, "r") as f:
                return json.load(f)
        return {}

    def _save_nonce_state(self):
        os.makedirs(ORACLE_BUNDLE_DIR, exist_ok=True)
        with open(self.nonce_state_path, "w", encoding="utf-8") as f:
            json.dump(self.nonce_state, f, indent=2)

    def _vault_detail(self, vault_id: str) -> Optional[Dict[str, Any]]:
        """Best-effort enrichment from the vault API (custody address, coin
        holdings, per-chain attested values). Absence of the endpoint is not
        fatal — the report falls back to inventory fields."""
        try:
            headers = self.auth.get_auth_headers(payload={}, use_lick=False)
            resp = requests.get(
                f"{self.api_base_url}/api/vault/{vault_id}",
                headers=headers,
                timeout=30,
            )
            if resp.status_code == 200:
                return resp.json()
        except Exception as e:
            print(f"  ⚠️  vault detail fetch failed for {vault_id}: {e}")
        return None

    def _vault_type_name(self, vault: Dict[str, Any]) -> str:
        raw = _first(vault, "vault_type", "vaultType", default="Standard")
        if isinstance(raw, int):
            return VAULT_TYPE_NAMES.get(raw, f"Type{raw}")
        return str(raw)

    def _currency_contents(self, vault: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Fiat contents of the vault — [{currency, amount, usd6}]."""
        detail_contents = _first(vault, "currency_contents", "currencyContents")
        if isinstance(detail_contents, list) and detail_contents:
            out = []
            for c in detail_contents:
                cur = str(_first(c, "currency", default="UNKNOWN")).upper()
                amt = float(_first(c, "amount", "balance", default=0) or 0)
                out.append({"currency": cur, "amount": amt})
            return out
        return [
            {
                "currency": str(_first(vault, "currency", default="UNKNOWN")).upper(),
                "amount": float(_first(vault, "balance", default=0) or 0),
            }
        ]

    def _coin_contents(
        self, vault: Dict[str, Any], detail: Optional[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Coin/token contents — [{symbol, amount, chain}] from vault detail
        (token holdings) when available."""
        src = detail or vault
        coins = _first(src, "coin_contents", "coinContents", "tokens", "coins")
        out = []
        if isinstance(coins, list):
            for c in coins:
                if not isinstance(c, dict):
                    continue
                out.append(
                    {
                        "symbol": str(
                            _first(c, "symbol", "tokenCode", "token_code", default="")
                        ).upper(),
                        "amount": float(
                            _first(c, "amount", "balance", "totalSupply", default=0)
                            or 0
                        ),
                        "chain": str(
                            _first(c, "chain", "blockchain", default="korechain")
                        ).lower(),
                    }
                )
        return [c for c in out if c["symbol"]]

    def _kusd_m1_liquidity(
        self, vault: Dict[str, Any], coins: List[Dict[str, Any]]
    ) -> int:
        """M1 liquidity in KUSDv2 token units (6 decimals) backing the vault."""
        explicit = _first(
            vault, "kusd_m1_liquidity", "m1_kusd", "kusdv2_balance", "kusdM1Liquidity"
        )
        if explicit is not None:
            return int(round(float(explicit) * USD6))
        total = 0.0
        for c in coins:
            if c["symbol"] in ("KUSDV2", "KUSD", "KORESTABLE", "M1"):
                total += c["amount"]
        return int(round(total * USD6))

    def _onchain_balances(
        self, vault: Dict[str, Any], detail: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Measure the vault's value ON-CHAIN on Ethereum and KoreChain.
        Reads KUSDv2.balanceOf per custody address over JSON-RPC — verified,
        not asserted."""
        merged = {**(detail or {}), **vault}
        eth_addr = _pick_address(merged, _ADDRESS_FIELDS_ETH)
        kore_addr = _pick_address(merged, _ADDRESS_FIELDS_KORE)
        if not kore_addr:
            kore_addr = eth_addr  # same 0x space; custody often shared

        out: Dict[str, Any] = {
            "eth_addr": eth_addr,
            "kore_addr": kore_addr,
            "kusdv2_eth": None,
            "kusdv2_eth_decimals": None,
            "kusdv2_kore": None,
            "kusdv2_kore_decimals": None,
            "ksov_kore": None,
            "ksov_kore_decimals": None,
            "eth_native_wei": 0,
            "kore_native_wei": 0,
        }
        if eth_addr:
            out["kusdv2_eth"] = _erc20_balance(
                ETHEREUM_RPC_URL, KUSDV2_ETH_ADDRESS, eth_addr
            )
            if out["kusdv2_eth"] is not None:
                out["kusdv2_eth_decimals"] = _erc20_decimals(
                    ETHEREUM_RPC_URL, KUSDV2_ETH_ADDRESS
                )
            out["eth_native_wei"] = _eth_get_balance(ETHEREUM_RPC_URL, eth_addr)
        if kore_addr:
            if KUSDV2_KORECHAIN_ADDRESS:
                out["kusdv2_kore"] = _erc20_balance(
                    KORECHAIN_RPC_URL, KUSDV2_KORECHAIN_ADDRESS, kore_addr
                )
                if out["kusdv2_kore"] is not None:
                    out["kusdv2_kore_decimals"] = _erc20_decimals(
                        KORECHAIN_RPC_URL, KUSDV2_KORECHAIN_ADDRESS
                    )
            if KSOVV2_KORECHAIN_ADDRESS:
                out["ksov_kore"] = _erc20_balance(
                    KORECHAIN_RPC_URL, KSOVV2_KORECHAIN_ADDRESS, kore_addr
                )
                if out["ksov_kore"] is not None:
                    out["ksov_kore_decimals"] = _erc20_decimals(
                        KORECHAIN_RPC_URL, KSOVV2_KORECHAIN_ADDRESS
                    )
            out["kore_native_wei"] = _eth_get_balance(KORECHAIN_RPC_URL, kore_addr)
        return out

    def build_report(
        self,
        vault: Dict[str, Any],
        detail: Optional[Dict[str, Any]],
        onchain: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        vault_id = str(_first(vault, "vault_id", "vaultId", default=""))
        vault_type = self._vault_type_name(vault)
        src = detail or {}
        onchain = onchain or {}

        currencies = self._currency_contents({**vault, **src})
        coins = self._coin_contents(vault, detail)
        errors: List[str] = []

        def measured_usd6(raw_key: str, label: str) -> Optional[int]:
            # Token balances must be scaled by the token's on-chain decimals;
            # an unscaled 18-decimal balance in a USD-6 field overstates value 10^12x.
            raw = onchain.get(raw_key)
            if raw is None:
                return None
            decimals = onchain.get(f"{raw_key}_decimals")
            if decimals is None:
                errors.append(f"{label}: balance read but decimals() unreadable")
                return None
            try:
                return _scale_to_usd6(int(raw), int(decimals))
            except ValueError as exc:
                errors.append(f"{label}: {exc}")
                return None

        # Measured on-chain coin balances augment reported contents
        if onchain.get("eth_native_wei"):
            coins.append(
                {
                    "symbol": "ETH",
                    "amount": onchain["eth_native_wei"] / 1e18,
                    "chain": "ethereum",
                }
            )
        if onchain.get("kore_native_wei"):
            coins.append(
                {
                    "symbol": "KORE",
                    "amount": onchain["kore_native_wei"] / 1e18,
                    "chain": "korechain",
                }
            )
        if onchain.get("ksov_kore"):
            ksov_decimals = onchain.get("ksov_kore_decimals")
            if ksov_decimals is None:
                errors.append(
                    "KSOVV2 korechain: balance read but decimals() unreadable"
                )
            else:
                coins.append(
                    {
                        "symbol": "KSOVV2",
                        "amount": onchain["ksov_kore"] / 10 ** int(ksov_decimals),
                        "chain": "korechain",
                    }
                )
        custody = onchain.get("eth_addr") or onchain.get("kore_addr") or ""

        # USD totals: currencies priced at loaded FX rates; KUSDv2-family coins
        # at 1.0; anything else unpriced contributes 0 and is flagged.
        currency_usd6 = 0
        unpriced: List[str] = []
        for c in currencies:
            rate = self.fx_rates.get(c["currency"])
            if rate is None:
                unpriced.append(c["currency"])
            else:
                currency_usd6 += _to_usd6(c["amount"], rate)
        coin_usd6 = 0
        for c in coins:
            if c["symbol"] in ("KUSDV2", "KUSD", "KORESTABLE", "M1"):
                coin_usd6 += int(round(c["amount"] * USD6))
            else:
                unpriced.append(c["symbol"])

        # Chain-attributed value: measured on-chain balance wins; attested
        # field is the fallback when no custody address exists to read.
        kusdv2_eth = measured_usd6("kusdv2_eth", "KUSDv2 ethereum")
        kusdv2_kore = measured_usd6("kusdv2_kore", "KUSDv2 korechain")
        if kusdv2_eth is not None:
            ethereum_usd6 = int(kusdv2_eth)
        else:
            ethereum_usd6 = int(
                _to_usd6(
                    float(
                        _first(src, "ethereum_value_usd", "ethereumValueUsd", default=0)
                        or 0
                    ),
                    1.0,
                )
            )
        if kusdv2_kore is not None:
            korechain_usd6 = int(kusdv2_kore)
        else:
            korechain_usd6 = int(
                _to_usd6(
                    float(
                        _first(
                            src, "korechain_value_usd", "koreChainValueUsd", default=0
                        )
                        or 0
                    ),
                    1.0,
                )
            )

        # M1 KUSDv2 liquidity: measured on-chain > explicit field > coin sum
        measured_m1 = sum(v for v in (kusdv2_eth, kusdv2_kore) if v is not None)
        if measured_m1:
            kusd_m1 = int(measured_m1)
        else:
            kusd_m1 = self._kusd_m1_liquidity(vault, coins)
        m1_backing_usd6 = kusd_m1  # KUSDv2 is USD-6 denominated

        total_usd6 = currency_usd6 + coin_usd6

        evidence_contents = {
            "vaultId": vault_id,
            "vaultType": vault_type,
            "currencyContents": currencies,
            "coinContents": coins,
            "kusdM1Liquidity": kusd_m1,
            "m1BackingUsd6": m1_backing_usd6,
            "totalValueUsd6": total_usd6,
            "koreChainValueUsd6": korechain_usd6,
            "ethereumValueUsd6": ethereum_usd6,
            "custody": custody,
        }

        nonce = int(self.nonce_state.get(vault_id, 0)) + 1

        report = {
            "vaultId": vault_id,
            "vaultType": vault_type,
            "koreChainValueUsd6": korechain_usd6,
            "ethereumValueUsd6": ethereum_usd6,
            "currencyContentsHash": _canonical_keccak_hex(currencies),
            "coinContentsHash": _canonical_keccak_hex(coins),
            "kusdM1Liquidity": kusd_m1,
            "m1BackingUsd6": m1_backing_usd6,
            "totalValueUsd6": total_usd6,
            "custody": custody,
            "evidenceHash": _canonical_sha256(evidence_contents),
            "reportNonce": nonce,
            "omega777": OMEGA777_ENABLED,
            "onchainMeasured": {
                "ethereum": kusdv2_eth is not None,
                "korechain": kusdv2_kore is not None,
            },
            "custodyAddresses": {
                "ethereum": onchain.get("eth_addr") or "",
                "korechain": onchain.get("kore_addr") or "",
            },
            "unpriced": sorted(set(unpriced)),
            "currencyContents": currencies,
            "coinContents": coins,
        }
        if errors:
            # Fail closed: publish-vault-reports.js skips __stale reports.
            report["__stale"] = True
            report["errors"] = errors
        return report

    async def build_bundle(self, vaults: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Build reports for every vault of every type, in parallel."""
        print(f"\n🛰️  Building vault oracle reports for {len(vaults)} vaults...")

        semaphore = asyncio.Semaphore(10)

        async def enrich(vault):
            async with semaphore:
                vault_id = str(_first(vault, "vault_id", "vaultId", default=""))
                detail = await asyncio.get_event_loop().run_in_executor(
                    None, self._vault_detail, vault_id
                )
                onchain = await asyncio.get_event_loop().run_in_executor(
                    None, self._onchain_balances, vault, detail
                )
                return vault, detail, onchain

        pairs = await asyncio.gather(*[enrich(v) for v in vaults])

        reports = []
        for vault, detail, onchain in pairs:
            rep = self.build_report(vault, detail, onchain)
            if not rep["vaultId"]:
                rep["__stale"] = True
                rep.setdefault("errors", []).append("missing vault id")
            reports.append(rep)
            self.nonce_state[rep["vaultId"]] = rep["reportNonce"]

        self._save_nonce_state()

        bundle = {
            "bundleTimestamp": self.timestamp.isoformat(),
            "oracleContract": VAULT_ORACLE_ADDRESS or None,
            "omega777Enabled": OMEGA777_ENABLED,
            "publishEnabled": VAULT_ORACLE_PUBLISH,
            "contentsHashScheme": self.contents_hash_scheme,
            "evidenceHashScheme": "sha256",
            "releaseTier": "OmegaFinal",
            "reportCount": len(reports),
            "reports": reports,
        }
        return bundle

    def save_bundle(self, bundle: Dict[str, Any]) -> str:
        os.makedirs(ORACLE_BUNDLE_DIR, exist_ok=True)
        ts = self.timestamp.strftime("%Y%m%d_%H%M%S")
        json_path = f"{ORACLE_BUNDLE_DIR}/vault_reports_{ts}.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(bundle, f, indent=2)
        latest = f"{ORACLE_BUNDLE_DIR}/vault_reports_latest.json"
        with open(latest, "w", encoding="utf-8") as f:
            json.dump(bundle, f, indent=2)

        totals = {
            "vaults": bundle["reportCount"],
            "totalValueUsd6": sum(r["totalValueUsd6"] for r in bundle["reports"]),
            "m1BackingUsd6": sum(r["m1BackingUsd6"] for r in bundle["reports"]),
            "koreChainValueUsd6": sum(
                r["koreChainValueUsd6"] for r in bundle["reports"]
            ),
            "ethereumValueUsd6": sum(r["ethereumValueUsd6"] for r in bundle["reports"]),
            "kusdM1Liquidity": sum(r["kusdM1Liquidity"] for r in bundle["reports"]),
        }
        txt_path = f"{ORACLE_BUNDLE_DIR}/vault_reports_{ts}.txt"
        with open(txt_path, "w", encoding="utf-8", errors="replace") as f:
            f.write("=" * 80 + "\n")
            f.write("KORENET VAULT ORACLE REPORT BUNDLE (ETHERSCAN-ANCHORED)\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"Timestamp: {bundle['bundleTimestamp']}\n")
            f.write(f"Omega777: {bundle['omega777Enabled']}\n")
            f.write(f"Oracle Contract: {bundle['oracleContract']}\n\n")
            f.write("ESTATE TOTALS (USD-6)\n")
            f.write("-" * 80 + "\n")
            for k, v in totals.items():
                f.write(f"{k}: {v}\n")
            f.write("\nPER-VAULT\n")
            f.write("-" * 80 + "\n")
            for r in bundle["reports"]:
                f.write(
                    f"\n{r['vaultId']} [{r['vaultType']}] nonce={r['reportNonce']}\n"
                )
                f.write(f"  totalValueUsd6      : {r['totalValueUsd6']}\n")
                f.write(f"  koreChainValueUsd6  : {r['koreChainValueUsd6']}\n")
                f.write(f"  ethereumValueUsd6   : {r['ethereumValueUsd6']}\n")
                f.write(f"  kusdM1Liquidity     : {r['kusdM1Liquidity']}\n")
                f.write(f"  m1BackingUsd6       : {r['m1BackingUsd6']}\n")
                f.write(f"  custody             : {r['custody'] or 'n/a'}\n")
                f.write(
                    f"  onchain measured    : eth={r['onchainMeasured']['ethereum']} kore={r['onchainMeasured']['korechain']}\n"
                )
                f.write(f"  evidenceHash        : {r['evidenceHash']}\n")
                if r.get("unpriced"):
                    f.write(f"  ⚠️  unpriced         : {','.join(r['unpriced'])}\n")
                if r.get("__stale"):
                    f.write(
                        f"  ⛔ NOT PUBLISHED    : {'; '.join(r.get('errors', []))}\n"
                    )
        print(f"\n✅ Saved vault oracle bundle: {json_path}")
        print(f"✅ Saved summary: {txt_path}")
        return json_path

    def publish(self, bundle_path: str) -> int:
        """Invoke the on-chain publisher. Gated: requires
        VAULT_ORACLE_PUBLISH=true AND VAULT_ORACLE_ADDRESS set."""
        if not VAULT_ORACLE_PUBLISH:
            print("\nℹ️  VAULT_ORACLE_PUBLISH not set — bundle prepared only")
            print(
                "   Set VAULT_ORACLE_PUBLISH=true and VAULT_ORACLE_ADDRESS to publish on-chain"
            )
            return 0
        if not VAULT_ORACLE_ADDRESS:
            print("\n❌ VAULT_ORACLE_PUBLISH=true but VAULT_ORACLE_ADDRESS is unset")
            return 1
        print(f"\n📡 Publishing bundle to VaultReserveOracle @ {VAULT_ORACLE_ADDRESS}")
        proc = subprocess.run(
            ["node", PUBLISH_SCRIPT, "--bundle", bundle_path],
            capture_output=True,
            text=True,
        )
        print(proc.stdout)
        if proc.returncode != 0:
            print(f"❌ Publisher failed:\n{proc.stderr[:2000]}")
        return proc.returncode


async def main():
    print("=" * 80)
    print("🛰️  KORENET VAULT ORACLE LAYER — OMEGA777 / OMEGAPRIME / M-S GLOBAL AUDIT")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"Production Mode: {PRODUCTION_MODE} | Allow Mocks: {ALLOW_MOCKS}")
    print(f"Omega777: {OMEGA777_ENABLED} | Publish: {VAULT_ORACLE_PUBLISH}")

    inventory_file = "artifacts/inventory/vault_inventory_latest.json"
    if not os.path.exists(inventory_file):
        print(f"\n❌ Inventory file not found: {inventory_file}")
        print("   Run global_vault_inventory_db.py first")
        return 1

    with open(inventory_file, "r") as f:
        inventory = json.load(f)
    vaults = inventory.get("vaults", [])
    if not vaults:
        print("\n⚠️  No vaults in inventory")
        return 1
    print(f"\n📋 Loaded {len(vaults)} vaults from inventory")

    builder = VaultOracleReportBuilder()
    bundle = await builder.build_bundle(vaults)
    bundle_path = builder.save_bundle(bundle)
    return builder.publish(bundle_path)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

"""
MorrisonBank — Neobank domain core
==================================

Self-contained banking domain for ``morrisonbank.korenet.cloud``.

Design notes / invariants:
  * Money is stored as integer **minor units** (e.g. cents) keyed by ISO-4217
    currency. Floating point is never used for balances or postings.
  * Every value movement is a **balanced double-entry posting**: the sum of all
    legs of a posting is exactly zero per currency. A per-currency treasury
    (settlement) account absorbs the contra leg for deposits and outbound
    payments, so the ledger always balances.
  * The store is thread-safe (a single re-entrant lock guards all mutations).
<<<<<<< HEAD
  * Default persistence is an in-memory store (volatile); the interface is
    identical for any future durable backend. The in-memory mode mirrors the
=======
  * Default persistence is an in-memory store (volatile). When
    ``MORRISONBANK_SQL_CONNECTION_STRING`` is provided a Azure SQL-backed store is
    used instead — the interface is identical. The in-memory mode mirrors the
>>>>>>> origin/main
    repo convention used by the KoreNet FastAPI dev service.
  * No real external money movement is performed. Outbound payments to payees
    settle against the internal treasury and are explicitly simulated; this
    module never calls external payment rails.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# ?????????????????????????????????????????????????????????????????????????????
# Errors
# ?????????????????????????????????????????????????????????????????????????????


class BankError(Exception):
    """Base class for all domain errors. Carries an HTTP-ish status code."""

    status_code = 400

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code


class NotFound(BankError):
    status_code = 404


class Conflict(BankError):
    status_code = 409


class Unauthorized(BankError):
    status_code = 401


class Forbidden(BankError):
    status_code = 403


class InsufficientFunds(BankError):
    status_code = 422


class ValidationError(BankError):
    status_code = 400


# ?????????????????????????????????????????????????????????????????????????????
# Money helpers
# ?????????????????????????????????????????????????????????????????????????????

SUPPORTED_CURRENCIES: Dict[str, Dict[str, Any]] = {
    "ZAR": {"symbol": "R", "decimals": 2, "name": "South African Rand"},
    "USD": {"symbol": "$", "decimals": 2, "name": "US Dollar"},
    "EUR": {"symbol": "€", "decimals": 2, "name": "Euro"},
    "GBP": {"symbol": "£", "decimals": 2, "name": "Pound Sterling"},
}

DEFAULT_CURRENCY = "ZAR"


def normalize_currency(currency: str) -> str:
    cur = (currency or "").strip().upper()
    if cur not in SUPPORTED_CURRENCIES:
        raise ValidationError(
            f"Unsupported currency '{currency}'. Supported: {', '.join(SUPPORTED_CURRENCIES)}"
        )
    return cur


def to_minor(amount: Any, currency: str) -> int:
    """Convert a major-unit amount (string/number) to integer minor units.

    Rejects values with more precision than the currency allows, negative or
    non-finite values. Never silently rounds money.
    """
    decimals = SUPPORTED_CURRENCIES[currency]["decimals"]
    if amount is None:
        raise ValidationError("amount is required")
    try:
        # Parse via string to avoid binary float artefacts.
        text = str(amount).strip()
        if text == "" or text.lower() in {"nan", "inf", "-inf"}:
            raise ValueError
        if text.startswith("-"):
            raise ValidationError("amount must be positive")
        if "." in text:
            whole, frac = text.split(".", 1)
        else:
            whole, frac = text, ""
        if not whole.isdigit() or (frac and not frac.isdigit()):
            raise ValueError
        if len(frac) > decimals:
            raise ValidationError(
                f"amount has more than {decimals} decimal places for {currency}"
            )
        frac = (frac + "0" * decimals)[:decimals]
        minor = int(whole) * (10**decimals) + (int(frac) if frac else 0)
    except ValidationError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise ValidationError(f"invalid amount '{amount}'") from exc
    if minor <= 0:
        raise ValidationError("amount must be greater than zero")
    return minor


def to_major_str(minor: int, currency: str) -> str:
    decimals = SUPPORTED_CURRENCIES[currency]["decimals"]
    sign = "-" if minor < 0 else ""
    minor = abs(int(minor))
    factor = 10**decimals
    whole = minor // factor
    frac = minor % factor
    if decimals == 0:
        return f"{sign}{whole}"
    return f"{sign}{whole}.{str(frac).zfill(decimals)}"


def format_money(minor: int, currency: str) -> str:
    sym = SUPPORTED_CURRENCIES[currency]["symbol"]
    major = to_major_str(minor, currency)
    # thousands separators on the integer portion
    neg = major.startswith("-")
    major = major.lstrip("-")
    if "." in major:
        whole, frac = major.split(".")
        whole = f"{int(whole):,}"
        body = f"{whole}.{frac}"
    else:
        body = f"{int(major):,}"
    return f"{'-' if neg else ''}{sym}{body}"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ?????????????????????????????????????????????????????????????????????????????
# Password hashing (stdlib pbkdf2 — no external deps)
# ?????????????????????????????????????????????????????????????????????????????

_PBKDF2_ROUNDS = 200_000


def hash_password(password: str) -> str:
    if not password or len(password) < 8:
        raise ValidationError("password must be at least 8 characters")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ROUNDS)
    return f"pbkdf2_sha256${_PBKDF2_ROUNDS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algo, rounds, salt_hex, hash_hex = encoded.split("$")
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds)
        )
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:  # noqa: BLE001
        return False


# ?????????????????????????????????????????????????????????????????????????????
# Identifiers
# ?????????????????????????????????????????????????????????????????????????????


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:24]}"


def _account_number() -> str:
    # 10-digit account number, never starting with 0.
    return str(secrets.randbelow(9) + 1) + "".join(
        str(secrets.randbelow(10)) for _ in range(9)
    )


def _luhn_check_digit(number_without_check: str) -> str:
    # Append a notional 0 check digit, then double every second digit counting
    # from the right of the partial number (i.e. the rightmost partial digit).
    digits = [int(d) for d in number_without_check]
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 0:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - (total % 10)) % 10)


def _generate_pan(bin_prefix: str = "537712") -> str:
    """Generate a Luhn-valid 16-digit test PAN (Mastercard test BIN range)."""
    body = bin_prefix + "".join(str(secrets.randbelow(10)) for _ in range(9))
    return body + _luhn_check_digit(body)


# ?????????????????????????????????????????????????????????????????????????????
# Domain records
# ?????????????????????????????????????????????????????????????????????????????


@dataclass
class Customer:
    id: str
    email: str
    full_name: str
    phone: str
    password_hash: str
    kyc_status: str = "pending"  # pending | verified | rejected
    tenant: str = "morrisonbank"
    created_at: str = field(default_factory=_now)

    def public(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("password_hash", None)
        return d


@dataclass
class Account:
    id: str
    customer_id: str
    name: str
    type: str  # current | savings | treasury
    currency: str
    account_number: str
    balance_minor: int = 0
    status: str = "active"  # active | frozen | closed
    overdraft_minor: int = 0
    created_at: str = field(default_factory=_now)

    def public(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "name": self.name,
            "type": self.type,
            "currency": self.currency,
            "account_number": self.account_number,
            "balance_minor": self.balance_minor,
            "balance": to_major_str(self.balance_minor, self.currency),
            "balance_display": format_money(self.balance_minor, self.currency),
            "available_minor": self.balance_minor + self.overdraft_minor,
            "status": self.status,
            "overdraft_minor": self.overdraft_minor,
            "created_at": self.created_at,
        }


@dataclass
class Card:
    id: str
    customer_id: str
    account_id: str
    pan: str
    last4: str
    network: str
    type: str  # virtual | physical
    expiry: str
    cardholder: str
    status: str = "active"  # active | frozen | cancelled
    daily_limit_minor: int = 0
    created_at: str = field(default_factory=_now)

    def public(self, reveal: bool = False) -> Dict[str, Any]:
        masked = f"{self.pan[:6]}******{self.last4}"
        return {
            "id": self.id,
            "account_id": self.account_id,
            "customer_id": self.customer_id,
            "pan": self.pan if reveal else masked,
            "masked_pan": masked,
            "last4": self.last4,
            "network": self.network,
            "type": self.type,
            "expiry": self.expiry,
            "cardholder": self.cardholder,
            "status": self.status,
            "daily_limit_minor": self.daily_limit_minor,
            "created_at": self.created_at,
        }


@dataclass
class Payee:
    id: str
    customer_id: str
    name: str
    account_number: str
    bank_name: str
    branch_code: str
    currency: str
    reference: str = ""
    created_at: str = field(default_factory=_now)

    def public(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Transaction:
    id: str
    account_id: str
    customer_id: str
    direction: str  # debit | credit
    amount_minor: int
    currency: str
    balance_after_minor: int
    category: str
    description: str
    counterparty: str
    reference: str
    posting_id: str
    status: str = "completed"
    created_at: str = field(default_factory=_now)

    def public(self) -> Dict[str, Any]:
        d = asdict(self)
        d["amount"] = to_major_str(self.amount_minor, self.currency)
        d["amount_display"] = format_money(self.amount_minor, self.currency)
        d["balance_after"] = to_major_str(self.balance_after_minor, self.currency)
        signed = self.amount_minor if self.direction == "credit" else -self.amount_minor
        d["signed_amount_display"] = format_money(signed, self.currency)
        return d


# ?????????????????????????????????????????????????????????????????????????????
# In-memory store
# ?????????????????????????????????????????????????????????????????????????????


class Bank:
    """The MorrisonBank domain service over a thread-safe in-memory store."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.customers: Dict[str, Customer] = {}
        self.customers_by_email: Dict[str, str] = {}
        self.accounts: Dict[str, Account] = {}
        self.cards: Dict[str, Card] = {}
        self.payees: Dict[str, Payee] = {}
        self.transactions: Dict[str, Transaction] = {}
        self._treasury: Dict[str, str] = {}  # currency -> account_id

    # ?? treasury ????????????????????????????????????????????????????????????
    def _treasury_account(self, currency: str) -> Account:
        currency = normalize_currency(currency)
        with self._lock:
            acc_id = self._treasury.get(currency)
            if acc_id and acc_id in self.accounts:
                return self.accounts[acc_id]
            acc = Account(
                id=_new_id("acct"),
                customer_id="system",
                name=f"MorrisonBank Treasury ({currency})",
                type="treasury",
                currency=currency,
                account_number=f"TREASURY-{currency}",
                balance_minor=0,
            )
            self.accounts[acc.id] = acc
            self._treasury[currency] = acc.id
            return acc

    # ?? lookups ???????????????????????????????????????????????????????????
    def get_customer(self, customer_id: str) -> Customer:
        c = self.customers.get(customer_id)
        if not c:
            raise NotFound("customer not found")
        return c

    def get_account(
        self, account_id: str, customer_id: Optional[str] = None
    ) -> Account:
        a = self.accounts.get(account_id)
        if not a or a.type == "treasury":
            raise NotFound("account not found")
        if customer_id is not None and a.customer_id != customer_id:
            raise Forbidden("account does not belong to customer")
        return a

    def get_card(self, card_id: str, customer_id: Optional[str] = None) -> Card:
        card = self.cards.get(card_id)
        if not card:
            raise NotFound("card not found")
        if customer_id is not None and card.customer_id != customer_id:
            raise Forbidden("card does not belong to customer")
        return card

    def get_payee(self, payee_id: str, customer_id: Optional[str] = None) -> Payee:
        p = self.payees.get(payee_id)
        if not p:
            raise NotFound("payee not found")
        if customer_id is not None and p.customer_id != customer_id:
            raise Forbidden("payee does not belong to customer")
        return p

    # ?? customer onboarding ?????????????????????????????????????????????????
    def register_customer(
        self,
        email: str,
        password: str,
        full_name: str,
        phone: str = "",
        currency: str = DEFAULT_CURRENCY,
    ) -> Dict[str, Any]:
        email = (email or "").strip().lower()
        full_name = (full_name or "").strip()
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValidationError("a valid email is required")
        if not full_name:
            raise ValidationError("full_name is required")
        currency = normalize_currency(currency)
        with self._lock:
            if email in self.customers_by_email:
                raise Conflict("an account with this email already exists")
            customer = Customer(
                id=_new_id("cust"),
                email=email,
                full_name=full_name,
                phone=(phone or "").strip(),
                password_hash=hash_password(password),
                kyc_status="verified",  # auto-KYC for the demo neobank
            )
            self.customers[customer.id] = customer
            self.customers_by_email[email] = customer.id

            current = self._open_account_locked(
                customer.id, "Everyday", "current", currency
            )
            savings = self._open_account_locked(
                customer.id, "Savings", "savings", currency
            )
            card = self._issue_card_locked(customer, current, "virtual")

        return {
            "customer": customer.public(),
            "accounts": [current.public(), savings.public()],
            "card": card.public(),
        }

    def authenticate(self, email: str, password: str) -> Customer:
        email = (email or "").strip().lower()
        cid = self.customers_by_email.get(email)
        if not cid:
            raise Unauthorized("invalid email or password")
        customer = self.customers[cid]
        if not verify_password(password, customer.password_hash):
            raise Unauthorized("invalid email or password")
        return customer

    # ?? accounts ??????????????????????????????????????????????????????????
    def _open_account_locked(
        self, customer_id: str, name: str, acc_type: str, currency: str
    ) -> Account:
        if acc_type not in {"current", "savings"}:
            raise ValidationError("account type must be 'current' or 'savings'")
        acc = Account(
            id=_new_id("acct"),
            customer_id=customer_id,
            name=name.strip() or acc_type.title(),
            type=acc_type,
            currency=normalize_currency(currency),
            account_number=_account_number(),
        )
        self.accounts[acc.id] = acc
        return acc

    def open_account(
        self, customer_id: str, name: str, acc_type: str, currency: str
    ) -> Account:
        self.get_customer(customer_id)
        with self._lock:
            return self._open_account_locked(customer_id, name, acc_type, currency)

    def list_accounts(self, customer_id: str) -> List[Account]:
        return [
            a
            for a in self.accounts.values()
            if a.customer_id == customer_id and a.type != "treasury"
        ]

    def set_account_status(
        self, customer_id: str, account_id: str, status: str
    ) -> Account:
        if status not in {"active", "frozen", "closed"}:
            raise ValidationError("invalid account status")
        with self._lock:
            acc = self.get_account(account_id, customer_id)
            if status == "closed" and acc.balance_minor != 0:
                raise Conflict("cannot close an account with a non-zero balance")
            acc.status = status
            return acc

    # ?? cards ?????????????????????????????????????????????????????????????
    def _issue_card_locked(
        self, customer: Customer, account: Account, card_type: str
    ) -> Card:
        pan = _generate_pan()
        now = datetime.now(timezone.utc)
        expiry = f"{(now.month):02d}/{(now.year + 4) % 100:02d}"
        card = Card(
            id=_new_id("card"),
            customer_id=customer.id,
            account_id=account.id,
            pan=pan,
            last4=pan[-4:],
            network="Mastercard",
            type=card_type,
            expiry=expiry,
            cardholder=customer.full_name.upper(),
        )
        self.cards[card.id] = card
        return card

    def issue_card(
        self, customer_id: str, account_id: str, card_type: str = "virtual"
    ) -> Card:
        if card_type not in {"virtual", "physical"}:
            raise ValidationError("card type must be 'virtual' or 'physical'")
        with self._lock:
            customer = self.get_customer(customer_id)
            account = self.get_account(account_id, customer_id)
            return self._issue_card_locked(customer, account, card_type)

    def list_cards(self, customer_id: str) -> List[Card]:
        return [c for c in self.cards.values() if c.customer_id == customer_id]

    def set_card_status(self, customer_id: str, card_id: str, status: str) -> Card:
        if status not in {"active", "frozen", "cancelled"}:
            raise ValidationError("invalid card status")
        with self._lock:
            card = self.get_card(card_id, customer_id)
            if card.status == "cancelled":
                raise Conflict("card is cancelled")
            card.status = status
            return card

    # ?? payees ????????????????????????????????????????????????????????????
    def add_payee(
        self,
        customer_id: str,
        name: str,
        account_number: str,
        bank_name: str,
        branch_code: str = "",
        currency: str = DEFAULT_CURRENCY,
        reference: str = "",
    ) -> Payee:
        self.get_customer(customer_id)
        if not (name or "").strip():
            raise ValidationError("payee name is required")
        if not (account_number or "").strip():
            raise ValidationError("payee account_number is required")
        with self._lock:
            payee = Payee(
                id=_new_id("payee"),
                customer_id=customer_id,
                name=name.strip(),
                account_number=account_number.strip(),
                bank_name=(bank_name or "").strip(),
                branch_code=(branch_code or "").strip(),
                currency=normalize_currency(currency),
                reference=(reference or "").strip(),
            )
            self.payees[payee.id] = payee
            return payee

    def list_payees(self, customer_id: str) -> List[Payee]:
        return [p for p in self.payees.values() if p.customer_id == customer_id]

    def delete_payee(self, customer_id: str, payee_id: str) -> None:
        with self._lock:
            self.get_payee(payee_id, customer_id)
            self.payees.pop(payee_id, None)

    # ?? ledger primitives ???????????????????????????????????????????????????
    def _post_leg(
        self,
        account: Account,
        direction: str,
        amount_minor: int,
        *,
        category: str,
        description: str,
        counterparty: str,
        reference: str,
        posting_id: str,
        record_txn: bool,
    ) -> Optional[Transaction]:
        """Apply one balanced leg to an account. Caller holds the lock.

        Sufficiency is validated *before* the balance is mutated so a rejected
        leg never corrupts the account or leaves a multi-leg posting half
        applied. The treasury may go negative (it represents the bank's
        liability / settlement position).
        """
        if direction == "debit" and account.type != "treasury":
            if account.balance_minor - amount_minor + account.overdraft_minor < 0:
                raise InsufficientFunds("insufficient funds")
        if direction == "credit":
            account.balance_minor += amount_minor
        else:  # debit
            account.balance_minor -= amount_minor
        if not record_txn:
            return None
        txn = Transaction(
            id=_new_id("txn"),
            account_id=account.id,
            customer_id=account.customer_id,
            direction=direction,
            amount_minor=amount_minor,
            currency=account.currency,
            balance_after_minor=account.balance_minor,
            category=category,
            description=description,
            counterparty=counterparty,
            reference=reference,
            posting_id=posting_id,
        )
        self.transactions[txn.id] = txn
        return txn

    def _check_postable(self, account: Account) -> None:
        if account.status != "active":
            raise Conflict(f"account is {account.status}")

    # ?? deposits (simulated inbound funding) ????????????????????????????????
    def deposit(
        self,
        customer_id: str,
        account_id: str,
        amount: Any,
        description: str = "Deposit",
        source: str = "Mock funding",
    ) -> Dict[str, Any]:
        with self._lock:
            account = self.get_account(account_id, customer_id)
            self._check_postable(account)
            amount_minor = to_minor(amount, account.currency)
            treasury = self._treasury_account(account.currency)
            posting_id = _new_id("post")
            reference = f"DEP{secrets.token_hex(4).upper()}"
            self._post_leg(
                treasury,
                "debit",
                amount_minor,
                category="funding",
                description=description,
                counterparty=account.account_number,
                reference=reference,
                posting_id=posting_id,
                record_txn=False,
            )
            txn = self._post_leg(
                account,
                "credit",
                amount_minor,
                category="deposit",
                description=description,
                counterparty=source,
                reference=reference,
                posting_id=posting_id,
                record_txn=True,
            )
            return {"transaction": txn.public(), "account": account.public()}

    # ?? internal transfer (between own/any MorrisonBank accounts) ???????????
    def transfer(
        self,
        customer_id: str,
        from_account_id: str,
        to_account_id: str,
        amount: Any,
        description: str = "Transfer",
    ) -> Dict[str, Any]:
        if from_account_id == to_account_id:
            raise ValidationError("cannot transfer to the same account")
        with self._lock:
            src = self.get_account(from_account_id, customer_id)
            dst = self.accounts.get(to_account_id)
            if not dst or dst.type == "treasury":
                raise NotFound("destination account not found")
            self._check_postable(src)
            self._check_postable(dst)
            if src.currency != dst.currency:
                raise ValidationError(
                    "cross-currency transfers are not supported; currencies must match"
                )
            amount_minor = to_minor(amount, src.currency)
            posting_id = _new_id("post")
            reference = f"TRF{secrets.token_hex(4).upper()}"
            debit = self._post_leg(
                src,
                "debit",
                amount_minor,
                category="transfer",
                description=description,
                counterparty=dst.account_number,
                reference=reference,
                posting_id=posting_id,
                record_txn=True,
            )
            credit = self._post_leg(
                dst,
                "credit",
                amount_minor,
                category="transfer",
                description=description,
                counterparty=src.account_number,
                reference=reference,
                posting_id=posting_id,
                record_txn=True,
            )
            return {
                "reference": reference,
                "debit": debit.public(),
                "credit": credit.public(),
                "from_account": src.public(),
                "to_account": dst.public(),
            }

    # ?? outbound payment to a payee (settles to treasury — simulated) ???????
    def pay_payee(
        self,
        customer_id: str,
        from_account_id: str,
        payee_id: str,
        amount: Any,
        description: str = "",
    ) -> Dict[str, Any]:
        with self._lock:
            src = self.get_account(from_account_id, customer_id)
            payee = self.get_payee(payee_id, customer_id)
            self._check_postable(src)
            if src.currency != payee.currency:
                raise ValidationError("payee currency must match account currency")
            amount_minor = to_minor(amount, src.currency)
            posting_id = _new_id("post")
            reference = f"PMT{secrets.token_hex(4).upper()}"
            treasury = self._treasury_account(src.currency)
            txn = self._post_leg(
                src,
                "debit",
                amount_minor,
                category="payment",
                description=description or f"Payment to {payee.name}",
                counterparty=payee.name,
                reference=reference,
                posting_id=posting_id,
                record_txn=True,
            )
            self._post_leg(
                treasury,
                "credit",
                amount_minor,
                category="settlement",
                description=f"Outbound to {payee.name}",
                counterparty=src.account_number,
                reference=reference,
                posting_id=posting_id,
                record_txn=False,
            )
            return {
                "reference": reference,
                # Funds settled to the internal treasury account only — the
                # payee has NOT been credited. This is an intermediate
                # outcome, not payment completion.
                "status": "internal_settlement_pending_payee_credit",
                "beneficiary_credit": "NOT_EVIDENCED",
                "transaction": txn.public(),
                "account": src.public(),
                "payee": payee.public(),
            }

    # ?? card spend (debit card purchase — simulated merchant settlement) ????
    def card_spend(
        self,
        customer_id: str,
        card_id: str,
        amount: Any,
        merchant: str,
        description: str = "",
    ) -> Dict[str, Any]:
        with self._lock:
            card = self.get_card(card_id, customer_id)
            if card.status != "active":
                raise Conflict(f"card is {card.status}")
            account = self.get_account(card.account_id, customer_id)
            self._check_postable(account)
            amount_minor = to_minor(amount, account.currency)
            posting_id = _new_id("post")
            reference = f"CRD{secrets.token_hex(4).upper()}"
            treasury = self._treasury_account(account.currency)
            txn = self._post_leg(
                account,
                "debit",
                amount_minor,
                category="card",
                description=description or f"Card purchase — {merchant}",
                counterparty=merchant,
                reference=reference,
                posting_id=posting_id,
                record_txn=True,
            )
            self._post_leg(
                treasury,
                "credit",
                amount_minor,
                category="settlement",
                description=f"Card settlement {merchant}",
                counterparty=card.last4,
                reference=reference,
                posting_id=posting_id,
                record_txn=False,
            )
            return {
                "reference": reference,
                "transaction": txn.public(),
                "account": account.public(),
                "card": card.public(),
            }

    # ?? transactions ????????????????????????????????????????????????????????
    def list_transactions(
        self,
        customer_id: str,
        account_id: Optional[str] = None,
        limit: int = 100,
    ) -> List[Transaction]:
        if account_id is not None:
            self.get_account(account_id, customer_id)
        txns = [
            t
            for t in self.transactions.values()
            if t.customer_id == customer_id
            and (account_id is None or t.account_id == account_id)
        ]
        txns.sort(key=lambda t: t.created_at, reverse=True)
        return txns[: max(1, min(int(limit or 100), 1000))]

    # ?? aggregate views ?????????????????????????????????????????????????????
    def net_worth(self, customer_id: str) -> Dict[str, Any]:
        totals: Dict[str, int] = {}
        for a in self.list_accounts(customer_id):
            totals[a.currency] = totals.get(a.currency, 0) + a.balance_minor
        return {
            "by_currency": {
                cur: {
                    "minor": minor,
                    "display": format_money(minor, cur),
                }
                for cur, minor in totals.items()
            }
        }

    def ledger_is_balanced(self) -> bool:
        """Invariant check: every currency nets to zero across all accounts."""
        totals: Dict[str, int] = {}
        for a in self.accounts.values():
            totals[a.currency] = totals.get(a.currency, 0) + a.balance_minor
        return all(v == 0 for v in totals.values())

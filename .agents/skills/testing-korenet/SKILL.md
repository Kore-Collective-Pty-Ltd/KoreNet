# Testing KoreNet Infrastructure

## Running Tests

```bash
cd ~/repos/KoreNet && source .venv/bin/activate && python -m pytest tests/test_korenet_infrastructure.py -v
```

All tests are in `tests/test_korenet_infrastructure.py`. Currently 147 tests covering all 16 core modules + banking rail integration.

## Key Test Classes

- `TestPaymentStateMachine` — 32-state lifecycle + exception states
- `TestKorePaymentInterceptor` — Full payment pipeline (no rail dispatcher)
- `TestBankingRailTypes` — Rail type enums and payment request/response dataclasses
- `TestSARailConnector` — SA rail connector (EFT, PayShap, RTGS, pacs.008)
- `TestRailDispatcher` — Central dispatcher routing, credential isolation, dispatch history
- `TestInterceptorWithBankingRail` — Full pipeline WITH rail dispatcher integration

## End-to-End Integration Test

To verify the full payment pipeline with banking rail dispatch:

```python
from korenet_infrastructure.banking_rails import RailDispatcher, BankingRailType
from korenet_infrastructure.services.interceptor import KorePaymentInterceptor

# Initialize dispatcher with 6 SA bank connectors
dispatcher = RailDispatcher()
dispatcher.initialize(
    credentials={'client_id': 'test', 'client_secret': 'test'},
    lick_variants=['LICK-OMNIVISION'],
    uv_variants=['UV-CORE'],
)

# Process payment through full pipeline
interceptor = KorePaymentInterceptor(paypack_output_dir='/tmp', rail_dispatcher=dispatcher)
txn = interceptor.process_payment(
    amount=10.00, currency='ZAR',
    sender_name='Standard Bank Treasury', sender_bic='SBZAZAJJ',
    sender_account='001234567', sender_branch='051001',
    beneficiary_name='Test Beneficiary', beneficiary_account='1051305969',
    beneficiary_country='ZA', receiver_bic='[REDACTED SECRET]',
    beneficiary_branch='[REDACTED SECRET]', beneficiary_bank='Capitec Bank',
    payment_type='RTGS', urgency='urgent',
    banking_rail=BankingRailType.SAMOS_RTGS,
)
assert txn.state.value == 'FINAL_SETTLED'
```

## Key Verification Points

1. `txn.state` — Should be `PaymentState.FINAL_SETTLED`
2. `txn.bank_slip` — Should not be None, `slip_type` = `RTGS_CONFIRMATION`
3. `txn.kore_id` — Starts with `KID-TXN-`
4. `txn.uetr` — UUID v4 format (36 chars)
5. `txn.metadata['rail_dispatch']` — Contains `status`, `rail_type`, `sarb_reference`
6. `txn.metadata['rail_slip']` — Contains `slip_type`, `capture_method`
7. `txn.ledger_records` — At least 2 entries (debit + credit)
8. `txn.visibility_broadcast` — Not None
9. `txn.escrow['status']` — Should be `RELEASED`
10. PayPack JSON file written to `paypack_output_dir`

## Transaction Object Attributes

- `txn.state` — Current PaymentState
- `txn.state_machine.history` — List of StateTransitionRecord objects (use `.to_dict()` to serialize)
- `txn.bank_slip` — BankSlip object (has `slip_type`, NOT `capture_method`)
- `txn.ledger_records` — List of ledger entries (NOT `ledger_entries`)
- `txn.visibility_broadcast` — Dict with broadcast data
- `txn.escrow` — Dict with escrow data
- `txn.metadata` — Dict with rail_dispatch, rail_slip, etc.

## SA Bank BICs for Testing

- `SBZAZAJJ` — Standard Bank (sovereign treasury)
- `[REDACTED SECRET]` — Capitec Bank
- `FIRNZAJJ` — FirstRand / FNB
- `ABSAZAJJ` — Absa Bank
- `NEDSZAJJ` — Nedbank
- `IVESZAJJ` — Investec Bank

## No UI

This is a pure Python library — no web UI or frontend. All testing is via pytest and Python scripts.

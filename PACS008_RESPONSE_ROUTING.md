# pacs.008 and response routing: inspected contracts

## Actual inspected USETTL delivery

`KoreNet.API/Workers/Rails/UniversalSettlementRailProvider.cs:PublishInstructionAsync` publishes a JSON instruction envelope to the existing `rail-events` topic. It contains `messageType=PAYMENT_INSTRUCTION`, `eventType=INSTRUCTION_DISPATCHED`, bank/node scope, instruction/end-to-end/transfer/UETR/KoreID identities, explicit economics and debtor/creditor data. The broker application property carries the bank ID for the per-bank subscription filter.

This inspected method is not an XML pacs.008 transport. Its `endToEndId` is set to `instructionId`; the remaining generator/caller audit must establish whether a separately assigned original end-to-end identity is available upstream. This report does not infer XML fields or transmission from a UETR or legacy label.

The source documents the response path as `/api/settlement/callback/rtn`. The callback uses its separately configured institutional verification contract. No unsupported XML callback field was introduced and no existing payment was rerouted.

## Validation coverage versus schema validation

`KoreNet.API/Services/ISO20022ValidationService.cs` validates payment-request fields, including BIC/currency/country/UETR formats and identifier requirements/lengths. This is not proof of validation against the complete `pacs.008.001.08` XSD or a member implementation guideline.

Separate bank-specific controllers/orchestration and acknowledgment stores exist under `KoreNet.API`. Their presence is not evidence that the four historical owner transactions traversed them. Full pacs.008 generation, header/envelope/provider-registration mapping and all identifier propagation remain NOT VERIFIED.

## HTTP and asynchronous response findings

- Gateway HTTP 200 needs a complete posting receipt; empty/incomplete bodies do not become posting completion.
- Gateway HTTP 202 remains pending. Synthetic gateway tests cover both cases.
- The backend sync client also now keeps HTTP 202 pending and refuses null sync receipts; its direct HTTP transport test remains outstanding.
- RTN posting acceptance is nonterminal; only appropriately verified evidence can advance the corresponding fact.

## Required remaining evidence

1. Complete the actual XML generator/caller inventory for the configured member integration.
2. Locate the versioned applicable XSD and member implementation guidelines; validate controlled synthetic documents without transmitting them.
3. Trace MsgId, InstrId, EndToEndId, TxId and UETR through instruction persistence, envelope generation, delivery and response correlation.
4. Identify the member's documented callback/polling registration and status contract. Do not invent a status URL, require an unsupported response message or embed custom response fields in pacs.008.

No schema-validation pass, actual XML submission or provider acknowledgment is claimed by this report. USETTL + Universal Settlement remains the owner-selected execution model.

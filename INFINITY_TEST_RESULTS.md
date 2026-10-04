# INFINITY TEST RESULTS

**Suite:** `src/KoreNet.Qgm.Tests` — `dotnet test` — **21/21 passing** (2026-10-01, .NET 10).

| Spec §80 case | Test | Result |
|---|---|---|
| KoreID — multiple external IDs resolve to one KoreID | `KoreId_multiple_external_identifiers_resolve_to_one_koreid` | PASS |
| Facets never fork identity | `Facet_value_cannot_be_bound_to_two_koreids` | PASS |
| KorePassport — different observers, different facets | `KorePassport_different_observers_receive_different_facets` | PASS |
| Sovereignty — cross-boundary access blocked | `Passport_denies_without_mandate_and_on_jurisdiction_mismatch` | PASS |
| Privacy — edge gets proof, not PII | `Pii_firewall_blocks_customer_pii_but_passes_proof_tuples` | PASS |
| Privacy — scoped aliasing | `Privacy_alias_resolves_only_inside_its_scope` | PASS |
| Entanglement — relationship KoreID | `Entanglement_creates_first_class_relationship_koreid` | PASS |
| Observation → ObservationKoreID + Genesis | `Observation_creates_observation_and_genesis_records` | PASS |
| Presence — appearance/disappearance transitions | `Presence_transitions_on_node_appearance_and_loss` | PASS |
| Awareness — scope-bounded, no permission expansion | `Awareness_is_scope_bounded_to_authorised_facets` | PASS |
| Unification — coherent unified state | `Unification_produces_coherent_state_without_copying_sources` | PASS |
| Convergence — independent evidence agrees → CONVERGED | `Convergence_independent_evidence_agrees_converged` | PASS |
| Divergence — hub vs core ledger → DIVERGENT | `Divergence_partial_chain_is_partial_or_divergent_not_converged` | PASS |
| Contradiction — statement contradicts posting → CONTRADICTED | `Contradiction_statement_contradicts_posting` | PASS |
| Temporal — impossible sequence flagged | `Temporal_impossible_sequence_flagged_contradicted` | PASS |
| Re-attestation — cert revocation propagates | `Reattestation_certificate_revocation_propagates` | PASS |
| AI — missing beneficiary credit detected | `Evidence_gap_detector_finds_missing_beneficiary_credit` | PASS |
| Truth boundary — prediction never AUTHORITATIVE | `Cognitive_output_can_never_be_authoritative` | PASS |
| Cognitive — anomaly flags new jurisdiction/path | `Entanglement_anomaly_flags_new_jurisdiction_path` | PASS |
| Cognitive — policy recommendations governance-gated | `Policy_recommendation_is_advisory_and_governance_gated` | PASS |
| Divergence (posted vs not-posted pair) | `Divergence_payment_hub_and_core_ledger_disagree` | PASS |

**Build:** `src/KoreNet.Qgm` — 0 warnings, 0 errors.
**Coverage notes:** in-memory reference stores; durable-store, host and UI layers are
covered by contract, not yet by integration tests (see INFINITY_DEPLOYMENT_STATUS.md).

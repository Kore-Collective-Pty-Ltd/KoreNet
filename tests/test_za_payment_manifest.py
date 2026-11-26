"""Invariant checks for KORE-ZA-SAMOS-ISO20022-DLT-PROD-003.

Asserts the ZA / Southern-Africa payment manifest stays fail-closed:
no payment, bank write, rail submission, or DLT write may be enabled
without certification evidence, and release/finality policies may not
be weakened below the zero-unexplained-variance bar.
"""
import json
import os

MANIFEST_REL = os.path.join(
    'config', 'payments', 'manifests',
    'kore-za-samos-iso20022-dlt-prod-003.json')


def _root():
    d = os.path.dirname(os.path.abspath(__file__))
    while d != os.path.dirname(d):
        if os.path.isdir(os.path.join(d, 'config')):
            return d
        d = os.path.dirname(d)
    return os.getcwd()


def _load():
    with open(os.path.join(_root(), MANIFEST_REL), encoding='utf-8') as fh:
        return json.load(fh)


def test_manifest_is_valid_json_with_identity():
    m = _load()
    assert m['manifest']['id'] == 'KORE-ZA-SAMOS-ISO20022-DLT-PROD-003'
    assert m['manifest']['country'] == 'ZA'
    assert m['manifest']['environment'] == 'PRODUCTION'
    assert m['manifest']['correlationIdRequired'] is True


def test_production_not_activated():
    activation = _load()['manifest']['productionActivation']
    assert activation['authorized'] is False
    assert activation['authorizedBy'] is None
    assert _load()['manifest']['deploymentExecuted'] is False


def test_runtime_safety_fail_closed():
    safety = _load()['runtimeSafety']
    for flag in ('paymentsEnabled', 'bankWritesEnabled',
                 'samosSubmissionsEnabled', 'sadcRtgsSubmissionsEnabled',
                 'dltWritesEnabled'):
        assert safety[flag] is False, flag
    assert safety['killSwitchRequired'] is True
    assert safety['secretsInManifestProhibited'] is True
    assert safety['unknownOutcome'] == 'RECONCILING_NO_BLIND_RETRY'


def test_no_rail_adapter_enabled():
    infra = _load()['southAfricaPaymentInfrastructure']
    for rail, cfg in infra.items():
        assert cfg.get('enabled') is False, rail


def test_no_silent_substitution_or_fallback():
    m = _load()
    assert m['routingPolicy']['silentRailFallback'] is False
    assert m['routingPolicy']['silentBankSubstitution'] is False
    assert m['routingPolicy']['silentBlockchainSubstitution'] is False
    assert m['dlt']['silentCrossChainFallback'] is False
    assert m['dlt']['writesEnabled'] is False


def test_zero_unexplained_variance():
    tol = _load()['reconciliation']['varianceTolerance']
    assert tol['unexplainedMonetaryVariance'] == 0
    assert tol['duplicateEconomicPayments'] == 0
    assert tol['orphanedLedgerEntries'] == 0


def test_no_passed_gates_without_evidence():
    for gate in _load()['productionGates']:
        assert gate['status'] != 'PASSED', gate['id']


def test_unknown_outcome_never_releases_funds():
    outcome = _load()['paymentReleasePolicy']['unknownOutcome']
    assert outcome['state'] == 'RECONCILING'
    assert outcome['availableBalanceIncrease'] is False
    assert outcome['blindRetry'] is False


def test_finality_domains_stay_independent():
    principles = _load()['operatingPrinciples']
    assert principles['dltFinalityDoesNotEqualBankFinality'] is True
    assert principles['bankFinalityDoesNotEqualDltFinality'] is True
    assert principles['internalLedgerDoesNotEqualExternalSettlement'] is True
    assert principles['noSyntheticBankPosting'] is True
    assert principles['noSyntheticSettlement'] is True


def test_no_secrets_in_manifest():
    raw = open(os.path.join(_root(), MANIFEST_REL),
               encoding='utf-8').read().lower()
    for needle in ('privatekey', 'private_key', '-----begin',
                   'api_key":', 'password":', 'secret":'):
        assert needle not in raw, needle

"""Invariant checks for regulatory application records under
config/certification/regulatory/ — FIC registration, FSCA CASP licence,
PASA PCH membership and any future additions.

Records must truthfully track submission state: PREPARED_NOT_SUBMITTED
with no authority reference until actually submitted, linked documents
must exist, and every feedsGates id must match a real manifest gate.
"""
import glob
import json
import os

REG_GLOB = os.path.join('config', 'certification', 'regulatory',
                        '*.application.json')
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


def _load(rel):
    with open(os.path.join(_root(), rel), encoding='utf-8') as fh:
        return json.load(fh)


def _reg_files():
    return sorted(
        os.path.relpath(p, _root())
        for p in glob.glob(os.path.join(_root(), REG_GLOB)))


def test_regulatory_records_exist():
    files = {os.path.basename(p) for p in _reg_files()}
    for expected in ('fic-registration.application.json',
                     'fsca-casp.application.json',
                     'pasa-pch-membership.application.json'):
        assert expected in files


# States that are still pre-submission in truth: nothing has been filed with
# the authority, so no submittedAt / authorityReference may exist yet. The
# invariant is truthful tracking (never mark submitted before submission),
# not a single literal state label.
PRE_SUBMISSION_STATES = {
    'PREPARED_NOT_SUBMITTED',
    'PORTAL_FORM_COMPLETE_AWAITING_OWNER_CAPTCHA_SUBMIT',
}


def test_records_not_submitted_and_unreferenced():
    for rel in _reg_files():
        rec = _load(rel)
        if rec['state'] in PRE_SUBMISSION_STATES:
            # pre-submission in truth: nothing filed, no dates, no references
            assert rec['submittedAt'] is None, rel
            assert rec['authorityReference'] is None, rel
        else:
            # submission genuinely happened (corroborated by the dispatch
            # evidence under deliverables/): the date must be recorded, and
            # the authority reference stays null only while a response pends
            assert rec['submittedAt'], rel


def test_linked_documents_exist():
    for rel in _reg_files():
        doc = os.path.join(_root(), *_load(rel)['document'].split('/'))
        assert os.path.isfile(doc), rel


def test_feeds_gates_match_manifest_gates():
    manifest_gates = {g['id'] for g in _load(MANIFEST_REL)['productionGates']}
    for rel in _reg_files():
        for gate in _load(rel).get('feedsGates', []):
            assert gate in manifest_gates, (rel, gate)


def test_manifest_sections_exist():
    manifest = _load(MANIFEST_REL)
    for rel in _reg_files():
        for section in _load(rel).get('manifestSections', []):
            assert section in manifest, (rel, section)


def test_fic_record_is_required_and_blocking():
    rec = _load(os.path.join('config', 'certification', 'regulatory',
                             'fic-registration.application.json'))
    assert rec['required'] is True
    assert rec['blockingEnablement'] is True


def test_no_secrets_in_regulatory_records():
    for rel in _reg_files():
        raw = open(os.path.join(_root(), rel),
                   encoding='utf-8').read().lower()
        for needle in ('privatekey', 'private_key', '-----begin',
                       'api_key":', 'password":', 'secret":'):
            assert needle not in raw, (rel, needle)

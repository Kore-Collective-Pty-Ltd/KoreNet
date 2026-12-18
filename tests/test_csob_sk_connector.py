"""Guards for the ČSOB Slovakia MultiCash H2H connector.

These assert the fail-closed posture: no transmission from the connector, no
unpinned host key, no fabricated bank status, exact EUR arithmetic.
"""

import pytest

from korenet_infrastructure.banking_rails.base import BankingRailType, PaymentRequest
from korenet_infrastructure.banking_rails.csob_sk_connector import (
    CSOB_SK_BIC,
    CSOB_SK_SUBMIT_RUNBOOK_ID,
    CsobSkChannel,
    CsobSkConfigurationError,
    CsobSkConnector,
    CsobSkEbicsConfig,
    CsobSkFtpsConfig,
    CsobSkH2HConfig,
    CsobSkTransmissionBlocked,
    CsobSkUetrReuseError,
    NoInboundStatement,
    _split_sftp_target,
    iban_is_valid,
)

ORIGINATOR_IBAN = "SK3112000000198742637541"
BENEFICIARY_IBAN = "SK8975000000000012345671"
HOST_KEY_PIN = "SHA256:" + "A" * 43


def _config(**overrides) -> CsobSkH2HConfig:
    base = dict(
        sftp_host="h2h.example-bank-issued.invalid",
        sftp_port=22,
        sftp_username="korenet-svc",
        host_key_sha256=HOST_KEY_PIN,
        outbound_dir="/Out",
        inbound_dir="/In",
        ack_dir="/In",
        originator_iban=ORIGINATOR_IBAN,
        originator_name="Kore Collective Pty Ltd",
        private_key_present=True,
        enabled=True,
    )
    base.update(overrides)
    return CsobSkH2HConfig(**base)


def _request(**overrides) -> PaymentRequest:
    base = dict(
        kore_id="KORE-TXN-CSOBSK-0001",
        uetr="0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0",
        beneficiary_name="Beneficiary s.r.o.",
        beneficiary_account=BENEFICIARY_IBAN,
        beneficiary_bic="TATRSKBX",
        amount=1500.25,
        currency="EUR",
        payment_reference="INV-2026-0042",
        rail_type=BankingRailType.SEPA_SCT,
    )
    base.update(overrides)
    return PaymentRequest(**base)


def test_bic_is_the_slovak_entity_not_the_czech_one():
    assert CSOB_SK_BIC == "CEKOSKBX"


def test_host_accepts_both_a_bare_name_and_a_full_sftp_uri():
    assert _split_sftp_target("sftp://devil@212.89.250.135:50000") == (
        "212.89.250.135",
        50000,
        "devil",
    )
    assert _split_sftp_target("sftp.example.sk") == ("sftp.example.sk", None, "")
    with pytest.raises(CsobSkConfigurationError, match="not an SFTP target"):
        _split_sftp_target("https://example.sk/upload")


def test_iban_checksum_rejects_tampered_digit():
    assert iban_is_valid(ORIGINATOR_IBAN)
    assert not iban_is_valid(ORIGINATOR_IBAN[:-1] + "2")


def test_missing_bank_config_fails_closed_and_reports_names_only():
    cfg = _config(sftp_host="", private_key_present=False)
    missing = cfg.missing_fields()
    assert missing == [
        "CSOB_SK_SFTP_HOST",
        "CSOB_SK_SFTP_PRIVATE_KEY|CSOB_SK_SFTP_PASSWORD",
    ]
    with pytest.raises(CsobSkConfigurationError):
        cfg.validate()


def test_sftp_accepts_password_when_server_offers_no_publickey():
    # The measured endpoint advertises authMethods=['password'] only.
    cfg = _config(private_key_present=False, password_present=True)
    assert cfg.missing_fields() == []
    cfg.validate()


def test_sftp_with_neither_credential_is_refused():
    cfg = _config(private_key_present=False, password_present=False)
    assert "CSOB_SK_SFTP_PRIVATE_KEY|CSOB_SK_SFTP_PASSWORD" in cfg.missing_fields()


def test_absent_host_key_pin_is_refused():
    with pytest.raises(CsobSkConfigurationError, match="HOST_KEY_SHA256"):
        _config(host_key_sha256="").validate()
    with pytest.raises(CsobSkConfigurationError, match="HOST_KEY_SHA256"):
        _config(host_key_sha256="not-a-fingerprint").validate()


def test_enable_flag_gates_transmission_only_not_collection():
    connector = CsobSkConnector(config=_config(enabled=False))
    # Inbound collection is read-only, so the channel is usable...
    assert connector.connect({}) is True
    assert (
        connector.connectivity_status == "CONFIGURATION_VERIFIED_TRANSMISSION_DISABLED"
    )
    # ...but outbound transmission is not.
    assert connector.transmission_enabled is False


def test_enabled_and_complete_config_verifies():
    connector = CsobSkConnector(config=_config())
    assert connector.connect({}) is True
    assert connector.connectivity_status == "CONFIGURATION_VERIFIED"
    assert connector.transmission_enabled is True


def test_connector_refuses_to_transmit():
    connector = CsobSkConnector(config=_config())
    with pytest.raises(CsobSkTransmissionBlocked, match=CSOB_SK_SUBMIT_RUNBOOK_ID):
        connector.initiate_payment(_request())


def test_payment_file_is_deterministic_for_one_uetr():
    connector = CsobSkConnector(config=_config())
    first = connector.build_payment_file(_request())
    second = connector.build_payment_file(_request())
    assert first.content_sha256 == second.content_sha256
    assert first.file_name == second.file_name
    assert first.remote_path == "/Out/" + first.file_name


def test_reusing_a_uetr_for_a_different_amount_is_refused():
    connector = CsobSkConnector(config=_config())
    connector.build_payment_file(_request())
    with pytest.raises(CsobSkUetrReuseError, match="new UETR"):
        connector.build_payment_file(_request(amount=9999.00))


def test_reusing_a_uetr_for_a_different_beneficiary_is_refused():
    connector = CsobSkConnector(config=_config())
    connector.build_payment_file(_request())
    with pytest.raises(CsobSkUetrReuseError):
        connector.build_payment_file(
            _request(beneficiary_account="SK3112000000198742637541")
        )


def test_payment_file_carries_the_real_debtor_agent_and_amount():
    prepared = CsobSkConnector(config=_config()).build_payment_file(_request())
    assert f"<BICFI>{CSOB_SK_BIC}</BICFI>" in prepared.content
    assert '<InstdAmt Ccy="EUR">1500.25</InstdAmt>' in prepared.content
    assert ORIGINATOR_IBAN in prepared.content
    assert BENEFICIARY_IBAN in prepared.content


def test_sepa_instant_uses_inst_local_instrument():
    prepared = CsobSkConnector(
        rail_type=BankingRailType.SEPA_INST, config=_config()
    ).build_payment_file(_request(rail_type=BankingRailType.SEPA_INST))
    assert "<Cd>INST</Cd>" in prepared.content


def test_non_eur_is_rejected():
    connector = CsobSkConnector(config=_config())
    with pytest.raises(CsobSkConfigurationError, match="EUR"):
        connector.build_payment_file(_request(currency="USD"))


def test_unsupported_rail_is_rejected():
    with pytest.raises(CsobSkConfigurationError):
        CsobSkConnector(rail_type=BankingRailType.PAYSHAP, config=_config())


def test_sub_cent_amount_is_refused_rather_than_silently_rounded():
    connector = CsobSkConnector(config=_config())
    with pytest.raises(CsobSkConfigurationError, match="precision"):
        connector.build_payment_file(_request(amount="10.005"))
    for bad in (0, -1):
        with pytest.raises(CsobSkConfigurationError, match="greater than zero"):
            connector.build_payment_file(_request(amount=bad))


def test_invalid_beneficiary_iban_blocks_file_build():
    connector = CsobSkConnector(config=_config())
    with pytest.raises(CsobSkConfigurationError, match="Beneficiary"):
        connector.build_payment_file(
            _request(beneficiary_account="SK0000000000000000000000")
        )


def test_status_is_unknown_without_a_bank_status_report():
    connector = CsobSkConnector(config=_config())
    prepared = connector.build_payment_file(_request())
    status = connector.get_payment_status(prepared.message_id)
    assert status.rail_status == "NO_BANK_STATUS_REPORT"
    assert status.uetr == prepared.uetr


def test_redacted_config_leaks_no_credential_material():
    redacted = _config().redacted()
    serialised = repr(redacted)
    assert HOST_KEY_PIN not in serialised
    assert ORIGINATOR_IBAN not in serialised
    assert redacted["hostKeyPinned"] is True
    assert redacted["privateKeyPresent"] is True
    assert redacted["originatorIbanSuffix"] == ORIGINATOR_IBAN[-4:]


def test_empty_inbound_directory_is_a_skip_not_an_empty_statement(monkeypatch):
    # "The bank published nothing" must never be reported as "a statement with
    # no transactions" — the ledger would then reconcile against a fiction.
    import korenet_infrastructure.banking_rails.csob_sk_collector as collector_mod

    class _EmptySftp:
        def listdir(self, path):
            return []

        def close(self):
            pass

    class _Transport:
        def close(self):
            pass

    monkeypatch.setattr(
        collector_mod,
        "open_pinned_sftp",
        lambda cfg, **kw: (_EmptySftp(), _Transport()),
    )
    connector = CsobSkConnector(config=_config())
    with pytest.raises(NoInboundStatement, match="no camt.053 statement"):
        connector.fetch_statement(ORIGINATOR_IBAN)


def test_collected_statement_is_parsed_and_balanced(monkeypatch):
    import korenet_infrastructure.banking_rails.csob_sk_collector as collector_mod

    ns = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"
    xml = f"""<?xml version="1.0"?><Document xmlns="{ns}"><BkToCstmrStmt><Stmt>
      <Id>STMT-1</Id>
      <Acct><Id><IBAN>{ORIGINATOR_IBAN}</IBAN></Id><Ccy>EUR</Ccy></Acct>
      <Bal><Tp><CdOrPrtry><Cd>OPBD</Cd></CdOrPrtry></Tp><Amt Ccy="EUR">100.00</Amt>
        <CdtDbtInd>CRDT</CdtDbtInd></Bal>
      <Bal><Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp><Amt Ccy="EUR">150.00</Amt>
        <CdtDbtInd>CRDT</CdtDbtInd></Bal>
      <Ntry><Amt Ccy="EUR">50.00</Amt><CdtDbtInd>CRDT</CdtDbtInd>
        <ValDt><Dt>2026-09-19</Dt></ValDt><AcctSvcrRef>R1</AcctSvcrRef></Ntry>
    </Stmt></BkToCstmrStmt></Document>""".encode()

    class _Handle:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return xml

    class _Stat:
        st_size = len(xml)

    class _Sftp:
        def listdir(self, path):
            return ["camt053_20260919.xml"]

        def stat(self, path):
            return _Stat()

        def open(self, path, mode="r"):
            return _Handle()

        def close(self):
            pass

    class _Transport:
        def close(self):
            pass

    monkeypatch.setattr(
        collector_mod, "open_pinned_sftp", lambda cfg, **kw: (_Sftp(), _Transport())
    )
    statement = CsobSkConnector(config=_config()).fetch_statement(ORIGINATOR_IBAN)
    assert statement.statement_id == "STMT-1"
    assert statement.is_balanced()
    assert len(statement.entries) == 1


# ---------------------------------------------------------------- FTPS rail

CERT_PIN = "a" * 64


def _ftps(**overrides) -> CsobSkFtpsConfig:
    base = dict(
        host="ftps.example-bank-issued.invalid",
        port=21,
        username="korenet-svc",
        password_present=True,
        tls_mode="explicit",
        cert_sha256=CERT_PIN,
        outbound_dir="/Out",
        inbound_dir="/In",
        ack_dir="/In",
        originator_iban=ORIGINATOR_IBAN,
        originator_name="Kore Collective Pty Ltd",
        enabled=True,
    )
    base.update(overrides)
    return CsobSkFtpsConfig(**base)


def test_ftps_requires_explicit_tls():
    _ftps().validate()
    for mode in ("implicit", "none", "plain"):
        with pytest.raises(CsobSkConfigurationError, match="explicit"):
            _ftps(tls_mode=mode).validate()


def test_ftps_requires_a_pinned_server_certificate():
    with pytest.raises(CsobSkConfigurationError):
        _ftps(cert_sha256="").validate()
    with pytest.raises(CsobSkConfigurationError, match="CERT_SHA256"):
        _ftps(cert_sha256="not-a-fingerprint").validate()


def test_ftps_builds_the_same_pain001_and_still_refuses_to_send():
    connector = CsobSkConnector(config=_ftps())
    assert connector.channel is CsobSkChannel.MULTICASH_FTPS
    prepared = connector.build_payment_file(_request())
    assert prepared.channel == "MULTICASH_FTPS"
    assert prepared.remote_path == "/Out/" + prepared.file_name
    with pytest.raises(CsobSkTransmissionBlocked):
        connector.initiate_payment(_request())


# --------------------------------------------------------------- EBICS rail


def _ebics(**overrides) -> CsobSkEbicsConfig:
    base = dict(
        url="https://ebics.example-bank-issued.invalid/ebics",
        host_id="CSOBSK",
        partner_id="PARTNER1",
        user_id="USER1",
        ebics_version="H005",
        keystore_present=True,
        keystore_passphrase_present=True,
        bank_key_hash=CERT_PIN,
        upload_order_type="BTU",
        download_order_type="BTD",
        originator_iban=ORIGINATOR_IBAN,
        originator_name="Kore Collective Pty Ltd",
        enabled=True,
    )
    base.update(overrides)
    return CsobSkEbicsConfig(**base)


def test_ebics_requires_https():
    _ebics().validate()
    with pytest.raises(CsobSkConfigurationError, match="HTTPS"):
        _ebics(url="http://ebics.example-bank-issued.invalid/ebics").validate()


def test_ebics_requires_the_subscriber_triple_and_keystore():
    for field, env in (
        ("host_id", "CSOB_SK_EBICS_HOST_ID"),
        ("partner_id", "CSOB_SK_EBICS_PARTNER_ID"),
        ("user_id", "CSOB_SK_EBICS_USER_ID"),
    ):
        assert env in _ebics(**{field: ""}).missing_fields()
    assert (
        "CSOB_SK_EBICS_KEYSTORE_P12" in _ebics(keystore_present=False).missing_fields()
    )
    assert (
        "CSOB_SK_EBICS_KEYSTORE_PASSWORD"
        in _ebics(keystore_passphrase_present=False).missing_fields()
    )


def test_ebics_without_bank_key_hash_is_refused():
    # Unverified HPB bank keys mean an unauthenticated counterparty.
    assert "CSOB_SK_EBICS_BANK_KEY_HASH" in _ebics(bank_key_hash="").missing_fields()
    with pytest.raises(CsobSkConfigurationError, match="BANK_KEY_HASH"):
        _ebics(bank_key_hash="nonsense").validate()


def test_ebics_rejects_unknown_protocol_version():
    with pytest.raises(CsobSkConfigurationError, match="H004"):
        _ebics(ebics_version="H003").validate()


def test_ebics_destination_is_an_order_type_not_a_path():
    connector = CsobSkConnector(config=_ebics())
    assert connector.channel is CsobSkChannel.MULTICASH_EBICS
    prepared = connector.build_payment_file(_request())
    assert prepared.remote_path == "ebics:BTU"
    assert prepared.channel == "MULTICASH_EBICS"


def test_all_three_channels_produce_identical_payment_content():
    # The instruction is the same; only the transport differs.
    request = _request()
    digests = {
        CsobSkConnector(config=cfg).build_payment_file(request).content_sha256
        for cfg in (_config(), _ftps(), _ebics())
    }
    assert len(digests) == 1


def test_ebics_statement_collection_names_the_order_type():
    connector = CsobSkConnector(config=_ebics())
    with pytest.raises(NotImplementedError, match="BTD"):
        connector.fetch_statement(ORIGINATOR_IBAN)

"""Tests for the Equitas BIC authorisation wiring in ``Scripts/kore_notice_lib.py``.

Two things are being pinned down here.

First, authorisation EQCNY/2026/786/US clause 4 requires that any communication
sent in reliance on the BIC names the holder (Equitas Capital LLC) and the
originating party (Kore Collective Pty Ltd) as distinct legal people. A
narrative that shows the BIC bare reads as though Kore holds it, which is the
thing the clause forbids.

Second, SWIFT classifies ECCLUS32 as Non-Financial: it is ISO-registered for
identification and is not connected to the network. Identification is what the
authorisation grants; transmission is not. So the transmit path has to refuse
even though the BIC is entirely genuine -- the failure mode being guarded
against is a real BIC used on a rail it is not on.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Scripts"
    ),
)

import kore_notice_lib as knl  # noqa: E402


class TestBicIdentity:
    def test_default_bic_is_the_authorised_equitas_bic(self) -> None:
        assert knl.KORE_SENDER_BIC == "ECCLUS32XXX"

    def test_fabricated_placeholder_is_gone(self) -> None:
        # KORENETVXXX was never registered to anyone.
        assert knl.KORE_SENDER_BIC != "KORENETVXXX"

    def test_holder_lei_is_the_gleif_issued_equitas_lei(self) -> None:
        assert knl.BIC_HOLDER_LEI == "984500E43BD9E6899812"

    def test_holder_is_not_conflated_with_the_originating_party(self) -> None:
        assert knl.BIC_HOLDER_NAME != knl.KORE_SENDER_NAME


class TestClause4Attribution:
    """The attribution line must name both parties, separately."""

    def test_attribution_names_the_holder(self) -> None:
        assert "Equitas Capital LLC" in knl.bic_attribution()

    def test_attribution_carries_the_authorisation_reference(self) -> None:
        assert "EQCNY/2026/786/US" in knl.bic_attribution()

    def test_attribution_carries_the_lei(self) -> None:
        assert "984500E43BD9E6899812" in knl.bic_attribution()

    def test_attribution_does_not_present_kore_as_the_holder(self) -> None:
        # "held by" must attach to Equitas, never to Kore.
        attribution = knl.bic_attribution()
        held_by = attribution.split("held by", 1)[1]
        assert held_by.startswith(" Equitas Capital LLC")
        assert knl.KORE_SENDER_NAME not in attribution


class TestFinConnectivityGate:
    """A genuine BIC is still refused for FIN if it is not connected."""

    def test_the_equitas_bic_is_refused_for_fin(self) -> None:
        assert knl.bic_may_originate_fin("ECCLUS32XXX") is False

    def test_the_eight_char_form_is_also_refused(self) -> None:
        # Branch-less form of the same institution.
        assert knl.bic_may_originate_fin("ECCLUS32") is False

    def test_refusal_is_case_and_whitespace_insensitive(self) -> None:
        assert knl.bic_may_originate_fin("  ecclus32xxx  ") is False

    def test_the_configured_default_is_refused_when_no_argument_given(self) -> None:
        assert knl.bic_may_originate_fin() is False

    @pytest.mark.parametrize("empty", ["", "   ", None])
    def test_absent_bic_is_refused_rather_than_invented(self, empty) -> None:
        # Matches the payment-confirmation-reconciler policy: never invent a
        # sender BIC, fail closed instead.
        assert knl.bic_may_originate_fin(empty) is False

    def test_a_genuinely_connected_bic_is_permitted(self) -> None:
        # Euroclear's real, connected BIC - the gate must not block everything.
        assert knl.bic_may_originate_fin("MGTCBEBEECL") is True

    def test_gate_does_not_depend_on_the_advisory_constant(self) -> None:
        # BIC_IS_FIN_CONNECTED documents the classification; the gate must
        # enforce it independently rather than trusting a mutable flag.
        original = knl.BIC_IS_FIN_CONNECTED
        try:
            knl.BIC_IS_FIN_CONNECTED = True
            assert knl.bic_may_originate_fin("ECCLUS32XXX") is False
        finally:
            knl.BIC_IS_FIN_CONNECTED = original

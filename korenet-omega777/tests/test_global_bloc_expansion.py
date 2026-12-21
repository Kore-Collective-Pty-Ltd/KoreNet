"""Tests for Omega777 Global Bloc Expansion."""

from decimal import Decimal

import pytest

from services.global_bloc_expansion import (
    BlocMember,
    BlocStatus,
    GlobalBlocExpansion,
)


def test_seed_bloc():
    gbe = GlobalBlocExpansion()
    gbe.seed_bloc("bloc-1", Decimal("25_000_000"))

    status = gbe.get_expansion_status()
    assert status["blocs"]["bloc-1"]["status"] == BlocStatus.SEEDING


def test_activate_bloc():
    gbe = GlobalBlocExpansion()
    gbe.seed_bloc("bloc-2", Decimal("10_000_000"))
    gbe.activate_bloc("bloc-2")

    status = gbe.get_expansion_status()
    assert status["blocs"]["bloc-2"]["status"] == BlocStatus.ACTIVE


def test_cross_bloc_trade():
    gbe = GlobalBlocExpansion()
    gbe.activate_bloc("bloc-1")
    gbe.activate_bloc("bloc-2")
    gbe.record_cross_bloc_trade("bloc-1", "bloc-2", Decimal("5_000_000"))

    status = gbe.get_expansion_status()
    assert Decimal(status["blocs"]["bloc-1"]["total_volume_usd"]) >= Decimal("5_000_000")


def test_unconnected_blocs_raise():
    gbe = GlobalBlocExpansion()
    with pytest.raises(ValueError, match="not connected"):
        gbe.record_cross_bloc_trade("bloc-1", "bloc-3", Decimal("100"))

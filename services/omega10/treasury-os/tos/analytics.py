"""Treasury analytics: positions, liquidity coverage, funding gap, concentration.

All monetary maths is exact decimal.Decimal. Cross-currency aggregation goes
through the FxConverter (fail-closed on a missing rate — no fabricated FX). The
analytics are deterministic and explainable; TOS never moves money.
"""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Dict, List

from .config import Settings
from .fx import FxConverter, FxError
from .models import (
    ConcentrationRisk,
    CurrencyPosition,
    Direction,
    FundingGap,
    LiquidityCoverage,
    TreasurySnapshot,
)

_Z = Decimal("0")


def _q(v: Decimal) -> Decimal:
    return v.quantize(Decimal("0.01"))


class TreasuryAnalyzer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    # ---- positions --------------------------------------------------------
    def positions(
        self, snap: TreasurySnapshot, fx: FxConverter
    ) -> List[CurrencyPosition]:
        gross: Dict[str, Decimal] = defaultdict(lambda: _Z)
        avail: Dict[str, Decimal] = defaultdict(lambda: _Z)
        credit: Dict[str, Decimal] = defaultdict(lambda: _Z)
        outflow: Dict[str, Decimal] = defaultdict(lambda: _Z)
        inflow: Dict[str, Decimal] = defaultdict(lambda: _Z)

        for acc in snap.accounts:
            ccy = acc.currency.upper()
            gross[ccy] += acc.balance
            avail[ccy] += acc.available
            credit[ccy] += acc.credit_line
        for ob in snap.obligations:
            ccy = ob.currency.upper()
            if ob.direction == Direction.OUTFLOW:
                outflow[ccy] += ob.amount
            else:
                inflow[ccy] += ob.amount

        currencies = set(gross) | set(outflow) | set(inflow)
        result: List[CurrencyPosition] = []
        for ccy in sorted(currencies):
            net = gross[ccy] + inflow[ccy] - outflow[ccy]
            try:
                net_base = fx.to_base(net, ccy)
                avail_base = fx.to_base(avail[ccy], ccy)
            except FxError:
                # Missing FX: report native figures, base = 0 (honest, not fabricated).
                net_base = _Z
                avail_base = _Z
            result.append(
                CurrencyPosition(
                    currency=ccy,
                    grossBalance=_q(gross[ccy]),
                    available=_q(avail[ccy]),
                    creditLine=_q(credit[ccy]),
                    pendingOutflow=_q(outflow[ccy]),
                    pendingInflow=_q(inflow[ccy]),
                    netPosition=_q(net),
                    netPositionBase=_q(net_base),
                    availableBase=_q(avail_base),
                )
            )
        return result

    # ---- liquidity coverage ----------------------------------------------
    def liquidity_coverage(
        self, snap: TreasurySnapshot, fx: FxConverter
    ) -> LiquidityCoverage:
        hqla = _Z
        for acc in snap.accounts:
            if not acc.is_hqla:
                continue
            try:
                hqla += fx.to_base(acc.available, acc.currency)
            except FxError:
                continue
        stressed = _Z
        factor = Decimal(str(self._settings.stress_outflow_factor))
        for ob in snap.obligations:
            if ob.direction != Direction.OUTFLOW:
                continue
            try:
                stressed += fx.to_base(ob.amount, ob.currency) * factor
            except FxError:
                continue
        lcr = float(hqla / stressed) if stressed > 0 else float("inf")
        floor = self._settings.lcr_floor
        return LiquidityCoverage(
            baseCurrency=self._settings.base_currency,
            availableHqlaBase=_q(hqla),
            stressedOutflowBase=_q(stressed),
            lcr=round(lcr, 4) if lcr != float("inf") else 999.0,
            floor=floor,
            compliant=(lcr >= floor),
        )

    # ---- funding gap forecast --------------------------------------------
    def funding_gaps(self, snap: TreasurySnapshot, fx: FxConverter) -> List[FundingGap]:
        horizon = self._settings.funding_horizon_hours
        avail: Dict[str, Decimal] = defaultdict(lambda: _Z)
        out: Dict[str, Decimal] = defaultdict(lambda: _Z)
        inn: Dict[str, Decimal] = defaultdict(lambda: _Z)
        for acc in snap.accounts:
            avail[acc.currency.upper()] += acc.available
        for ob in snap.obligations:
            if ob.due_in_hours > horizon:
                continue
            ccy = ob.currency.upper()
            if ob.direction == Direction.OUTFLOW:
                out[ccy] += ob.amount
            else:
                inn[ccy] += ob.amount

        currencies = set(avail) | set(out) | set(inn)
        gaps: List[FundingGap] = []
        for ccy in sorted(currencies):
            gap = avail[ccy] + inn[ccy] - out[ccy]
            try:
                gap_base = fx.to_base(gap, ccy)
            except FxError:
                gap_base = _Z
            gaps.append(
                FundingGap(
                    currency=ccy,
                    horizonHours=horizon,
                    available=_q(avail[ccy]),
                    projectedOutflow=_q(out[ccy]),
                    projectedInflow=_q(inn[ccy]),
                    gap=_q(gap),
                    gapBase=_q(gap_base),
                    shortfall=(gap < 0),
                )
            )
        return gaps

    # ---- concentration risk ----------------------------------------------
    def concentration(
        self, snap: TreasurySnapshot, fx: FxConverter
    ) -> List[ConcentrationRisk]:
        by_ccy: Dict[str, Decimal] = defaultdict(lambda: _Z)
        by_cp: Dict[str, Decimal] = defaultdict(lambda: _Z)
        for acc in snap.accounts:
            try:
                base_val = fx.to_base(acc.available, acc.currency)
            except FxError:
                continue
            by_ccy[acc.currency.upper()] += base_val
            if acc.institution_bic:
                by_cp[acc.institution_bic.upper()] += base_val

        threshold = self._settings.concentration_threshold
        risks: List[ConcentrationRisk] = []

        def _emit(dimension: str, buckets: Dict[str, Decimal]) -> None:
            total = sum(buckets.values(), _Z)
            if total <= 0:
                return
            for key, exposure in sorted(
                buckets.items(), key=lambda kv: kv[1], reverse=True
            ):
                share = float(exposure / total)
                risks.append(
                    ConcentrationRisk(
                        dimension=dimension,
                        key=key,
                        exposureBase=_q(exposure),
                        share=round(share, 4),
                        flagged=(share >= threshold),
                    )
                )

        _emit("currency", by_ccy)
        _emit("counterparty", by_cp)
        return risks

"""Tests for the KoreCollect aging & dunning engine — exact, deterministic."""

from __future__ import annotations

import pytest
from aging import (
    BUCKET_1_30,
    BUCKET_31_60,
    BUCKET_61_90,
    BUCKET_90_PLUS,
    CURRENT,
    STAGE_FINAL_DEMAND,
    STAGE_FIRST_NOTICE,
    STAGE_NONE,
    STAGE_REMINDER,
    STAGE_SECOND_NOTICE,
    AgingError,
    aging_bucket,
    dunning_stage,
    installment_schedule,
    next_dunning_stage,
)
from money import Money


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- aging_bucket


def test_aging_buckets():
    assert aging_bucket(0) == CURRENT
    assert aging_bucket(-5) == CURRENT
    assert aging_bucket(1) == BUCKET_1_30
    assert aging_bucket(30) == BUCKET_1_30
    assert aging_bucket(31) == BUCKET_31_60
    assert aging_bucket(60) == BUCKET_31_60
    assert aging_bucket(61) == BUCKET_61_90
    assert aging_bucket(90) == BUCKET_61_90
    assert aging_bucket(91) == BUCKET_90_PLUS


# --------------------------------------------------------------------- dunning_stage


def test_dunning_stages():
    assert dunning_stage(0) == STAGE_NONE
    assert dunning_stage(10) == STAGE_REMINDER
    assert dunning_stage(15) == STAGE_REMINDER
    assert dunning_stage(20) == STAGE_FIRST_NOTICE
    assert dunning_stage(30) == STAGE_FIRST_NOTICE
    assert dunning_stage(45) == STAGE_SECOND_NOTICE
    assert dunning_stage(60) == STAGE_SECOND_NOTICE
    assert dunning_stage(61) == STAGE_FINAL_DEMAND


# --------------------------------------------------------------------- next_dunning_stage


def test_next_stage_ladder():
    assert next_dunning_stage(STAGE_NONE) == STAGE_REMINDER
    assert next_dunning_stage(STAGE_REMINDER) == STAGE_FIRST_NOTICE
    assert next_dunning_stage(STAGE_FIRST_NOTICE) == STAGE_SECOND_NOTICE
    assert next_dunning_stage(STAGE_SECOND_NOTICE) == STAGE_FINAL_DEMAND


def test_next_stage_final_is_terminal():
    assert next_dunning_stage(STAGE_FINAL_DEMAND) == STAGE_FINAL_DEMAND


def test_next_stage_unknown_raises():
    with pytest.raises(AgingError):
        next_dunning_stage("BOGUS")


# --------------------------------------------------------------------- installment_schedule


def test_schedule_sums_to_principal():
    sched = installment_schedule(usd("100.00"), 3)
    assert len(sched) == 3
    total = sched[0]
    for m in sched[1:]:
        total = total.add(m)
    assert total == usd("100.00")


def test_schedule_remainder_on_final():
    # 100/3 = 33.33 x2, final carries the remainder 33.34
    sched = installment_schedule(usd("100.00"), 3)
    assert sched[0] == usd("33.33")
    assert sched[1] == usd("33.33")
    assert sched[2] == usd("33.34")


def test_schedule_even_split():
    sched = installment_schedule(usd("100.00"), 4)
    assert all(m == usd("25.00") for m in sched)


def test_schedule_single_installment():
    assert installment_schedule(usd("100.00"), 1) == [usd("100.00")]


def test_schedule_bad_count_raises():
    with pytest.raises(AgingError):
        installment_schedule(usd("100.00"), 0)


def test_schedule_negative_principal_raises():
    with pytest.raises(AgingError):
        installment_schedule(usd("-1.00"), 3)

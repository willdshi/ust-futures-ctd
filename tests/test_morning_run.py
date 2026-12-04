"""Which earlier dates the morning run fills (operations.md §1, step 4)."""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from morning_run import dates_to_fill  # noqa: E402


def test_fills_the_dates_with_no_result_oldest_first():
    done = {date(2026, 11, 30)}
    assert dates_to_fill(date(2026, 12, 4), lambda d: d in done) == [
        date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)]


def test_nothing_when_every_earlier_date_has_a_result():
    assert dates_to_fill(date(2026, 12, 4), lambda d: True) == []


def test_reaches_back_five_cme_business_days_across_thanksgiving():
    # 2026-11-26 (Thanksgiving) is a cme holiday: the five days ending 12-01 are 11-24, 25, 27, 30, 12-01
    assert dates_to_fill(date(2026, 12, 1), lambda d: False) == [
        date(2026, 11, 24), date(2026, 11, 25), date(2026, 11, 27), date(2026, 11, 30)]


def test_skips_a_bond_market_holiday():
    # Veterans Day 2026-11-11: cme open, sifma closed, so no TreasuryDirect prices and nothing to run
    assert date(2026, 11, 11) not in dates_to_fill(date(2026, 11, 13), lambda d: False)

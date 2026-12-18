"""Unit tests for trend computation helpers."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from app.services.trends import (
    _build_week_summary,
    _compute_wow_delta,
    _compute_wow_delta_from_timeline,
    _latest_complete_week_start,
    _normalize_to_utc,
    normalize_trend_window,
)


class TestWoWDelta:
    def test_large_positive_change_is_improving(self):
        assert _compute_wow_delta(current=60.0, previous=40.0) == "improving"

    def test_large_negative_change_is_declining(self):
        assert _compute_wow_delta(current=35.0, previous=60.0) == "declining"

    def test_small_positive_change_is_stable(self):
        assert _compute_wow_delta(current=52.0, previous=50.0) == "stable"

    def test_small_negative_change_is_stable(self):
        assert _compute_wow_delta(current=48.0, previous=50.0) == "stable"

    def test_exact_threshold_positive_is_improving(self):
        assert _compute_wow_delta(current=55.0, previous=50.0) == "improving"

    def test_exact_threshold_negative_is_declining(self):
        assert _compute_wow_delta(current=45.0, previous=50.0) == "declining"


class TestTrendTimelineMath:
    def test_wow_delta_requires_two_weeks(self):
        result = _compute_wow_delta_from_timeline(
            [{"week": "2026-01-05T00:00:00+00:00", "positive_pct": 75.0}],
            as_of=datetime(2026, 1, 21, tzinfo=UTC),
        )
        assert result["trend"] == "insufficient_data"
        assert result["positive_pct_change"] is None

    def test_wow_delta_requires_consecutive_complete_weeks(self):
        timeline = [
            {"week": "2026-01-05T00:00:00+00:00", "positive_pct": 45.0},
            # Missing 2026-01-12 week
            {"week": "2026-01-19T00:00:00+00:00", "positive_pct": 55.0},
        ]
        result = _compute_wow_delta_from_timeline(
            timeline,
            as_of=datetime(2026, 1, 27, tzinfo=UTC),
        )
        assert result["trend"] == "insufficient_data"
        assert result["positive_pct_change"] is None

    def test_wow_delta_uses_last_two_complete_calendar_weeks(self):
        timeline = [
            {"week": "2026-01-12T00:00:00+00:00", "positive_pct": 40.0},
            {"week": "2026-01-19T00:00:00+00:00", "positive_pct": 60.0},
            # Older week should not affect the selected comparison.
            {"week": "2026-01-05T00:00:00+00:00", "positive_pct": 10.0},
        ]
        result = _compute_wow_delta_from_timeline(
            timeline,
            as_of=datetime(2026, 1, 27, 12, 0, tzinfo=UTC),
        )
        assert result["trend"] == "improving"
        assert result["positive_pct_change"] == 20.0
        assert result["previous_positive_pct"] == 40.0
        assert result["current_positive_pct"] == 60.0

    def test_build_week_summary_adds_totals_and_percentages(self):
        summary = _build_week_summary(
            "2026-01-01T00:00:00+00:00",
            {"positive": 6, "mixed": 3, "negative": 1, "total": 10},
        )
        assert summary["total"] == 10
        assert summary["positive_pct"] == 60.0
        assert summary["mixed_pct"] == 30.0
        assert summary["negative_pct"] == 10.0

    def test_normalize_to_utc_handles_naive_and_aware(self):
        naive = datetime(2026, 1, 1, 12, 30)
        aware_offset = datetime(2026, 1, 1, 4, 30, tzinfo=timezone(timedelta(hours=-8)))

        assert _normalize_to_utc(naive) == datetime(2026, 1, 1, 12, 30, tzinfo=UTC)
        assert _normalize_to_utc(aware_offset) == datetime(2026, 1, 1, 12, 30, tzinfo=UTC)

    def test_latest_complete_week_start(self):
        as_of = datetime(2026, 1, 21, 15, 0, tzinfo=UTC)
        assert _latest_complete_week_start(as_of) == datetime(2026, 1, 12, 0, 0, tzinfo=UTC)

    def test_normalize_trend_window_rejects_reversed_range_after_utc_normalization(self):
        from_date = datetime(2026, 1, 2, 1, 0, tzinfo=timezone(timedelta(hours=2)))  # 23:00Z
        to_date = datetime(2026, 1, 1, 22, 30, tzinfo=UTC)  # 22:30Z

        with pytest.raises(ValueError, match="from_date must be earlier than to_date"):
            normalize_trend_window(from_date, to_date)

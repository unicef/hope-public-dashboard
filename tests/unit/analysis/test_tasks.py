from unittest.mock import MagicMock, patch

import pytest
import requests
from constance.test.pytest import override_config

from hope_dashboard.analysis.models import FinancialAggregate, SyncDailyAggregatesJob

pytestmark = pytest.mark.django_db


def _mock_response(payload: object) -> MagicMock:
    response = MagicMock()
    response.json.return_value = payload
    return response


@override_config(HOPE_COUNTRY_REPORT_API_TOKEN="")
def test_sync_requires_report_token() -> None:
    from hope_dashboard.analysis.tasks import sync_daily_aggregates

    with pytest.raises(ValueError, match="HOPE_COUNTRY_REPORT_API_TOKEN"):
        sync_daily_aggregates.apply().get()


@override_config(HOPE_COUNTRY_REPORT_API_TOKEN="test-token")
def test_sync_skips_when_another_run_holds_the_lock() -> None:
    from django.core.cache import cache

    from hope_dashboard.analysis.tasks import SYNC_LOCK_KEY, sync_daily_aggregates

    cache.add(SYNC_LOCK_KEY, "1", timeout=60)
    try:
        result = sync_daily_aggregates.apply().get()
    finally:
        cache.delete(SYNC_LOCK_KEY)

    assert result == "Skipped: a previous aggregate synchronization is still running."


@override_config(
    HOPE_COUNTRY_REPORT_API_URL="https://reporting.example/api/offices/global/",
    HOPE_COUNTRY_REPORT_API_TOKEN="test-token",
    HOPE_FINANCIAL_REPORT_QUERY_ID=101,
    HOPE_DEMOGRAPHIC_REPORT_QUERY_ID=0,
)
def test_sync_fails_and_records_error_when_dataset_data_fails() -> None:
    from hope_dashboard.analysis.tasks import sync_daily_aggregates

    job = SyncDailyAggregatesJob.objects.create(description="Test failure")
    datasets_resp = _mock_response([{"id": 500, "arguments": {"year": 2026}}])
    http_error = requests.HTTPError("404 Client Error: Not Found for url: .../dataset/500/data/")

    with (
        patch(
            "hope_dashboard.analysis.tasks._fetch_url_with_retry",
            side_effect=[datasets_resp, http_error],
        ),
        patch("hope_dashboard.analysis.tasks._invalidate_aggregates_cache") as invalidate_mock,
        pytest.raises(RuntimeError, match="404 Client Error"),
    ):
        sync_daily_aggregates.apply(args=[job.pk, job.version]).get()

    job.refresh_from_db()
    assert "FinancialAggregate Year 2026" in job.error_message
    assert "404 Client Error" in job.error_message
    invalidate_mock.assert_not_called()
    assert FinancialAggregate.objects.count() == 0


@override_config(
    HOPE_COUNTRY_REPORT_API_URL="https://reporting.example/api/offices/global/",
    HOPE_COUNTRY_REPORT_API_TOKEN="test-token",
    HOPE_FINANCIAL_REPORT_QUERY_ID=101,
    HOPE_DEMOGRAPHIC_REPORT_QUERY_ID=0,
)
def test_sync_fails_without_saving_partial_pages() -> None:
    from hope_dashboard.analysis.tasks import sync_daily_aggregates

    job = SyncDailyAggregatesJob.objects.create(description="Test partial failure")
    datasets_resp = _mock_response([{"id": 500, "arguments": {"year": 2026}}])
    page1_resp = _mock_response(
        {
            "results": [
                {
                    "date": "2026-12-03",
                    "country_slug": "kenya",
                    "dimension_type": "sector",
                    "dimension_value": "education",
                    "total_usd": 100,
                    "total_qty": 10,
                    "payment_count": 1,
                }
            ],
            "next": "https://reporting.example/api/offices/global/queries/101/dataset/500/data/?page=2",
        }
    )
    page2_error = requests.HTTPError("500 Server Error")

    with (
        patch(
            "hope_dashboard.analysis.tasks._fetch_url_with_retry",
            side_effect=[datasets_resp, page1_resp, page2_error],
        ),
        patch("hope_dashboard.analysis.tasks._invalidate_aggregates_cache") as invalidate_mock,
        pytest.raises(RuntimeError, match="500 Server Error"),
    ):
        sync_daily_aggregates.apply(args=[job.pk, job.version]).get()

    job.refresh_from_db()
    assert "500 Server Error" in job.error_message
    invalidate_mock.assert_not_called()
    assert FinancialAggregate.objects.count() == 0


@override_config(
    HOPE_COUNTRY_REPORT_API_URL="https://reporting.example/api/offices/global/",
    HOPE_COUNTRY_REPORT_API_TOKEN="test-token",
    HOPE_FINANCIAL_REPORT_QUERY_ID=101,
    HOPE_DEMOGRAPHIC_REPORT_QUERY_ID=0,
)
def test_sync_fails_when_dataset_listing_fails() -> None:
    from hope_dashboard.analysis.tasks import sync_daily_aggregates

    job = SyncDailyAggregatesJob.objects.create(description="Test listing failure")

    with (
        patch(
            "hope_dashboard.analysis.tasks._fetch_url_with_retry",
            side_effect=requests.HTTPError("403 Client Error: Forbidden"),
        ),
        patch("hope_dashboard.analysis.tasks._invalidate_aggregates_cache") as invalidate_mock,
        pytest.raises(RuntimeError, match="403 Client Error"),
    ):
        sync_daily_aggregates.apply(args=[job.pk, job.version]).get()

    job.refresh_from_db()
    assert "FinancialAggregate query 101" in job.error_message
    assert "403 Client Error" in job.error_message
    invalidate_mock.assert_not_called()


@override_config(
    HOPE_COUNTRY_REPORT_API_URL="https://reporting.example/api/offices/global/",
    HOPE_COUNTRY_REPORT_API_TOKEN="test-token",
    HOPE_FINANCIAL_REPORT_QUERY_ID=101,
    HOPE_DEMOGRAPHIC_REPORT_QUERY_ID=0,
)
def test_sync_fails_when_zero_rows_returned() -> None:
    from hope_dashboard.analysis.tasks import sync_daily_aggregates

    job = SyncDailyAggregatesJob.objects.create(description="Test empty sync")
    datasets_resp = _mock_response([{"id": 500, "arguments": {"year": 2026}}])
    empty_data_resp = _mock_response({"results": [], "next": None})

    with (
        patch(
            "hope_dashboard.analysis.tasks._fetch_url_with_retry",
            side_effect=[datasets_resp, empty_data_resp],
        ),
        patch("hope_dashboard.analysis.tasks._invalidate_aggregates_cache") as invalidate_mock,
        pytest.raises(RuntimeError, match="0 rows"),
    ):
        sync_daily_aggregates.apply(args=[job.pk, job.version]).get()

    job.refresh_from_db()
    assert "0 rows" in job.error_message
    invalidate_mock.assert_not_called()


@override_config(
    HOPE_COUNTRY_REPORT_API_URL="https://reporting.example/api/offices/global/",
    HOPE_COUNTRY_REPORT_API_TOKEN="test-token",
    HOPE_FINANCIAL_REPORT_QUERY_ID=101,
    HOPE_DEMOGRAPHIC_REPORT_QUERY_ID=0,
)
def test_sync_succeeds_and_invalidates_cache_when_rows_saved() -> None:
    from hope_dashboard.analysis.tasks import sync_daily_aggregates

    job = SyncDailyAggregatesJob.objects.create(description="Test success")
    datasets_resp = _mock_response([{"id": 500, "arguments": {"year": 2026}}])
    data_resp = _mock_response(
        {
            "results": [
                {
                    "date": "2026-12-03",
                    "country_slug": "kenya",
                    "dimension_type": "sector",
                    "dimension_value": "education",
                    "total_usd": 250,
                    "total_qty": 25,
                    "payment_count": 2,
                }
            ],
            "next": None,
        }
    )

    with (
        patch(
            "hope_dashboard.analysis.tasks._fetch_url_with_retry",
            side_effect=[datasets_resp, data_resp],
        ),
        patch("hope_dashboard.analysis.tasks._invalidate_aggregates_cache") as invalidate_mock,
    ):
        result = sync_daily_aggregates.apply(args=[job.pk, job.version]).get()

    assert result == "Successfully synced 1 rows."
    job.refresh_from_db()
    assert job.error_message == ""
    invalidate_mock.assert_called_once()
    assert FinancialAggregate.objects.filter(date="2026-12-03", country_slug="kenya").exists()

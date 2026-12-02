import pytest
from constance.test.pytest import override_config

pytestmark = pytest.mark.django_db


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

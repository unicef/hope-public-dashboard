import pytest


def test_celery() -> None:
    try:
        from hope_dashboard.config.celery import app

        assert app.clock
    except ImportError as e:
        pytest.fail(getattr(e, "message", "unknown error"))


def test_init_celery() -> None:
    try:
        from hope_dashboard.config.celery import init_sentry

        init_sentry()
    except ImportError as e:
        pytest.fail(getattr(e, "message", "unknown error"))


def test_celery_beat_uses_database_scheduler() -> None:
    from django.conf import settings

    assert "django_celery_beat" in settings.INSTALLED_APPS
    assert settings.CELERY_BEAT_SCHEDULER == "django_celery_beat.schedulers:DatabaseScheduler"


def test_celery_default_queue_uses_quorum_type() -> None:
    from django.conf import settings

    from hope_dashboard.config.celery import app

    assert settings.CELERY_TASK_DEFAULT_QUEUE == "default"
    assert settings.CELERY_TASK_DEFAULT_QUEUE_TYPE == "quorum"
    assert app.amqp.queues["default"].queue_arguments == {"x-queue-type": "quorum"}


@pytest.mark.django_db
def test_ensure_default_periodic_task() -> None:
    from hope_dashboard.analysis.constants import AGGREGATE_SYNC_INTERVAL_HOURS
    from hope_dashboard.utils.celery_beat import DEFAULT_TASK_PATH, ensure_default_periodic_task

    task = ensure_default_periodic_task()

    assert task.task == DEFAULT_TASK_PATH
    assert task.crontab.hour == f"*/{AGGREGATE_SYNC_INTERVAL_HOURS}"
    assert task.crontab.minute == "0"
    assert task.enabled is True
    assert ensure_default_periodic_task().pk == task.pk


def test_aggregate_cache_ttl_matches_sync_interval() -> None:
    from hope_dashboard.analysis.constants import AGGREGATE_CACHE_SECONDS, AGGREGATE_SYNC_INTERVAL_HOURS

    assert AGGREGATE_SYNC_INTERVAL_HOURS == 3
    assert AGGREGATE_CACHE_SECONDS == 3 * 60 * 60


@pytest.mark.django_db
def test_ensure_default_periodic_task_updates_existing_schedule() -> None:
    from django_celery_beat.models import CrontabSchedule, PeriodicTask

    from hope_dashboard.utils.celery_beat import (
        DEFAULT_TASK_NAME,
        DEFAULT_TASK_PATH,
        ensure_default_periodic_task,
    )

    old_crontab = CrontabSchedule.objects.create(
        minute="0",
        hour="2",
        day_of_week="*",
        day_of_month="*",
        month_of_year="*",
        timezone="UTC",
    )
    PeriodicTask.objects.create(
        name=DEFAULT_TASK_NAME,
        task=DEFAULT_TASK_PATH,
        crontab=old_crontab,
        enabled=False,
    )

    task = ensure_default_periodic_task()

    assert task.crontab.hour == "*/3"
    assert task.enabled is True

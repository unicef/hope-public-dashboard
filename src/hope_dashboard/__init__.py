from importlib.metadata import PackageNotFoundError, version

import django_stubs_ext as django_stubs

django_stubs.monkeypatch()


def get_full_version() -> str:
    try:
        return version("hope-public-dashboard")
    except PackageNotFoundError:
        return "0.0.0"


__version__ = VERSION = get_full_version()

# Load the Celery app on Django startup so admin queue actions use the
# configured broker, result backend and queue.
from .config.celery import app as celery_app  # noqa: E402

__all__ = ["VERSION", "__version__", "celery_app", "get_full_version"]

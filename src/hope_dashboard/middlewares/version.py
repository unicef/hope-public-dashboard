from __future__ import annotations

from typing import TYPE_CHECKING

from django.conf import settings

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.http import HttpRequest, HttpResponse


class VersionMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response
        super().__init__()

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        if version := settings.VERSION:
            response["X-Hope-Dashboard-Version"] = version
        return response

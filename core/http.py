"""HTTP для всего фреймворка: POST с JSON-телом и GET.

Только стандартная библиотека, чтобы не тянуть зависимости. В тестах вместо сети подставляется
`transport` (функция с той же сигнатурой), поэтому вся логика проверяется без стенда.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Callable

# transport(url, body, headers, timeout_s) -> (http_status, response_text); body None = GET
Transport = Callable[[str, "bytes | None", dict[str, str], float], tuple[int, str]]


def urllib_transport(url: str, body: "bytes | None", headers: dict[str, str], timeout_s: float) -> tuple[int, str]:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:  # 4xx / 5xx: тело ответа нужно для диагностики
        return exc.code, exc.read().decode("utf-8", errors="replace")


def post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str] | None = None,
    timeout_s: float = 60,
    transport: Transport | None = None,
) -> tuple[int, str]:
    all_headers = {"Content-Type": "application/json", **(headers or {})}
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return (transport or urllib_transport)(url, body, all_headers, timeout_s)


def get_text(
    url: str,
    headers: dict[str, str] | None = None,
    timeout_s: float = 60,
    transport: Transport | None = None,
) -> tuple[int, str]:
    return (transport or urllib_transport)(url, None, dict(headers or {}), timeout_s)

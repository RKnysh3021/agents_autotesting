"""LLM as a judge: модель оценивает ответ агента ЦЕЛИКОМ и выносит один вердикт.

Как это устроено:
  1. Инструкция судье (критерии) лежит в agents/<имя>/rubric.md и уходит как system-сообщение.
  2. В user-сообщении: контекст кейса (транскрипт), эталонный ответ и ответ агента, оба целиком.
  3. Судья отвечает ТОЛЬКО JSON: {"verdict": "pass"|"fail", "reason": "..."}.
  4. Если JSON не разобрался, это JudgeError: сбой проверки, а не провал агента.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from core.cases import Case
from core.http import Transport, post_json
from core.settings import Settings
from core.spec import AgentSpec


class JudgeError(RuntimeError):
    """Судья недоступен или вернул ответ, который нельзя разобрать."""


class ChatModel(Protocol):
    def chat(self, messages: list[dict[str, str]]) -> str: ...


class ModelClient:
    """Клиент модели по OpenAI-совместимому протоколу: POST {base_url}/chat/completions."""

    def __init__(self, settings: Settings, transport: Transport | None = None) -> None:
        self.settings = settings
        self.transport = transport

    def chat(self, messages: list[dict[str, str]]) -> str:
        s = self.settings
        headers = {"Authorization": f"Bearer {s.judge_api_key}"} if s.judge_api_key else {}
        url = s.judge_base_url.rstrip("/") + "/chat/completions"
        payload = {"model": s.judge_model, "messages": messages, "temperature": 0}
        try:
            status, body = post_json(url, payload, headers, s.judge_timeout_s, self.transport)
        except OSError as exc:
            raise JudgeError(f"Судья недоступен: {type(exc).__name__}: {exc}") from exc
        if status >= 400:
            raise JudgeError(f"Судья ответил HTTP {status}: {body[:300]}")
        try:
            return json.loads(body)["choices"][0]["message"]["content"]
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise JudgeError(f"Неожиданный формат ответа судьи: {body[:300]!r}") from exc


@dataclass(frozen=True)
class Verdict:
    status: str                                   # "pass" | "fail"
    reason: str                                   # обоснование судьи
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.status == "pass"

    def summary(self) -> str:
        return f"Вердикт судьи: {self.status.upper()}. {self.reason}"


def extract_json(text: str) -> dict[str, Any]:
    """Достать первый JSON-объект из ответа (модели оборачивают его в ```json и текст)."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise JudgeError(f"В ответе судьи нет JSON: {text[:200]!r}")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise JudgeError(f"Невалидный JSON судьи: {exc}; ответ: {text[:200]!r}") from exc
    if not isinstance(data, dict):
        raise JudgeError("Ожидался JSON-объект")
    return data


def parse_verdict(data: dict[str, Any]) -> Verdict:
    verdict = str(data.get("verdict", "")).strip().lower()
    if verdict not in ("pass", "fail"):
        raise JudgeError(f"В JSON судьи нет verdict pass|fail: {data}")
    reason = str(data.get("reason", "")).strip()
    if not reason:
        raise JudgeError(f"В JSON судьи нет обоснования reason: {data}")
    return Verdict(status=verdict, reason=reason, raw=data)


def _dump(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)


class Judge:
    def __init__(self, model: ChatModel, spec: AgentSpec) -> None:
        self.model = model
        self.spec = spec

    def build_messages(self, case: Case, actual: Any) -> list[dict[str, str]]:
        reference = (_dump(case.expected) if case.has_expected else
                     "НЕ ЗАДАН. Оцени ответ агента только по транскрипту, без сравнения с эталоном.")
        user = (
            f"{self.spec.judge_context(case)}\n\n"
            f"ЭТАЛОННЫЙ ОТВЕТ:\n{reference}\n\n"
            f"ОТВЕТ АГЕНТА:\n{_dump(actual)}"
        )
        return [
            {"role": "system", "content": self.spec.rubric_path.read_text(encoding="utf-8")},
            {"role": "user", "content": user},
        ]

    def evaluate(self, case: Case, actual: Any) -> Verdict:
        return parse_verdict(extract_json(self.model.chat(self.build_messages(case, actual))))

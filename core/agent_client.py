"""Дёргание API агента: отправить транскрипт, получить текст ответа.

Общий для всех агентов: поля запроса и имя флоу (endpoint) приходят из agents/<имя>/agent.py.
⚠️ ОТКРЫТО (вопросы 1, 11, 15 в журнале решений): реального примера HTTP-запроса и ответа агента
пока нет. Поэтому всё, что может отличаться, собрано в двух местах:
  - build_payload(): тело запроса (режимы langflow и plain, формат input_value);
  - настройки AGENT_RESPONSE_FIELD / AGENT_AUTH_*: где в ответе текст и как передаётся ключ.
Когда придёт реальный curl из вкладки API во Langflow, правится только этот файл и .env.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

from core.cases import Case
from core.spec import AgentSpec
from core.http import Transport, get_text, post_json
from core.settings import Settings


class AgentError(RuntimeError):
    """Агент недоступен или вернул ответ, из которого не удалось достать текст."""


@dataclass(frozen=True)
class AgentResponse:
    text: str          # текст ответа агента (то, что сравнивает судья)
    status: int        # HTTP-статус
    duration_s: float
    raw: str           # тело ответа как есть, для отладки


def case_message(fields: dict[str, Any], input_format: str) -> str:
    """Текст сообщения: json (все поля запроса одной строкой) или transcript (первое текстовое поле)."""
    if input_format == "json":
        return json.dumps(fields, ensure_ascii=False)
    if input_format == "transcript":
        return next((v for v in fields.values() if isinstance(v, str)), "")
    raise AgentError(f"AGENT_INPUT_FORMAT: допустимо json | transcript, получено {input_format!r}")


def build_payload(fields: dict[str, Any], transcript: str = "", mode: str = "plain", input_format: str = "json",
                  tweaks: dict[str, Any] | None = None) -> dict[str, Any]:
    """Тело запроса к агенту.

    plain:    поля запроса как есть.
    langflow: тело run-запроса Langflow (POST /api/v1/run/<endpoint>). В input_value уходит либо
              JSON с полями запроса (json), либо один текст `transcript`.
              Если заданы tweaks, они добавляются в запрос как есть.
              ⚠️ ОТКРЫТО: как именно Langflow принимает этот JSON, нужен curl из вкладки API.
    """
    if mode == "plain":
        return fields
    if mode == "langflow":
        if input_format not in ("json", "transcript"):
            raise AgentError(f"AGENT_INPUT_FORMAT: допустимо json | transcript, получено {input_format!r}")
        input_value = json.dumps(fields, ensure_ascii=False) if input_format == "json" else transcript
        body: dict[str, Any] = {"input_value": input_value, "input_type": "chat", "output_type": "chat"}
        if tweaks:
            body["tweaks"] = tweaks
        return body
    raise AgentError(f"Неизвестный AGENT_PAYLOAD_MODE: {mode!r}")


def extract_text(body: str, field: str) -> str:
    """Достать текст ответа. field пустой: тело целиком. Иначе путь через точку: "result.0.text"."""
    if not field:
        return body.strip()
    try:
        node: Any = json.loads(body)
    except json.JSONDecodeError as exc:
        raise AgentError(f"Ответ агента не JSON, а задан AGENT_RESPONSE_FIELD={field!r}: {body[:200]!r}") from exc
    for part in field.split("."):
        try:
            node = node[int(part)] if isinstance(node, list) else node[part]
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise AgentError(f"В ответе агента нет пути {field!r} (сломалось на {part!r}): {body[:200]!r}") from exc
    if isinstance(node, (int, float)) and not isinstance(node, bool):
        return str(node)
    if not isinstance(node, str):
        raise AgentError(f"По пути {field!r} лежит не строка, а {type(node).__name__}")
    return node.strip()


class AgentClient:
    def __init__(self, settings: Settings, spec: AgentSpec, transport: Transport | None = None) -> None:
        self.settings = settings
        self.spec = spec
        self.transport = transport

    def ask(self, case: Case) -> AgentResponse:
        if self.settings.agent_payload_mode == "isu":
            return self.ask_isu(case)
        s = self.settings
        headers: dict[str, str] = {}
        if s.agent_api_key:
            headers[s.agent_auth_header] = f"{s.agent_auth_scheme} {s.agent_api_key}".strip()
        fields = self.spec.build_input(case)
        text_input = next((v for v in fields.values() if isinstance(v, str)), "")
        url = s.agent_url.rstrip("/") + "/" + self.spec.endpoint
        started = time.monotonic()
        try:
            status, body = post_json(
                url,
                build_payload(fields, text_input, s.agent_payload_mode, s.agent_input_format, s.agent_tweaks),
                headers, s.agent_timeout_s, self.transport,
            )
        except OSError as exc:  # сеть, таймаут, DNS
            raise AgentError(f"Агент недоступен: {type(exc).__name__}: {exc}") from exc
        duration = time.monotonic() - started
        if status >= 400:
            raise AgentError(f"Агент ответил HTTP {status}: {body[:300]}")
        return AgentResponse(
            text=extract_text(body, s.agent_response_field), status=status, duration_s=duration, raw=body
        )

    def ask_isu(self, case: Case, sleep=time.sleep) -> AgentResponse:
        """Бэкенд ИСУ, два шага: POST {AGENT_API_URL}/client/prompt → номер сессии → GET .../session/<id>/messages.

        ⚠️ ОТКРЫТО: форма ответа на оба запроса неизвестна, поэтому пути к номеру сессии (AGENT_SESSION_FIELD)
        и к тексту ответа (AGENT_RESPONSE_FIELD) обязательно задаются в .env, по умолчанию их нет.
        Чтение /messages повторяется, пока по AGENT_RESPONSE_FIELD не появится текст или не выйдет AGENT_TIMEOUT_S.
        """
        s, route = self.settings, self.spec.isu
        missing = [name for name, value in {
            "treeCode/nodeId агента (agent.py)": route.tree_code and route.node_id is not None,
            "AGENT_SBERPDI": s.agent_sberpdi, "AGENT_SESSION_FIELD": s.agent_session_field,
            "AGENT_RESPONSE_FIELD": s.agent_response_field}.items() if not value]
        if missing:
            raise AgentError(f"⚠️ ОТКРЫТО: для режима isu не задано: {', '.join(missing)}")
        fields = self.spec.build_input(case)
        message = case_message(fields, s.agent_input_format)
        base = s.agent_url.rstrip("/")
        headers = {"sberPdi": s.agent_sberpdi}
        body = {"treeCode": route.tree_code, "nodeId": route.node_id, "messageRole": "USER_CUSTOM",
                "sessionId": None, "objectKey": "NULL", "objectType": "NULL", "addParams": [], "message": message}
        started = time.monotonic()
        try:
            status, text = post_json(f"{base}/client/prompt", body, headers, s.agent_timeout_s, self.transport)
            if status >= 400:
                raise AgentError(f"Агент ответил HTTP {status} на /client/prompt: {text[:300]}")
            session_id = extract_text(text, s.agent_session_field)
            while True:
                status, text = get_text(f"{base}/client/session/{session_id}/messages", headers,
                                        s.agent_timeout_s, self.transport)
                if status >= 400:
                    raise AgentError(f"Агент ответил HTTP {status} на /messages: {text[:300]}")
                try:
                    answer = extract_text(text, s.agent_response_field)
                except AgentError:
                    answer = ""
                if answer:
                    return AgentResponse(text=answer, status=status, duration_s=time.monotonic() - started, raw=text)
                if time.monotonic() - started > s.agent_timeout_s:
                    raise AgentError(f"Агент не ответил за {s.agent_timeout_s} с (сессия {session_id}): {text[:300]}")
                sleep(s.agent_poll_interval_s)
        except OSError as exc:
            raise AgentError(f"Агент недоступен: {type(exc).__name__}: {exc}") from exc

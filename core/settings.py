"""Настройки из переменных окружения (и из файла .env, если он есть).

Окружение выбирается переменной ISU_ENV (dev | stage). Для каждой переменной сначала ищется
вариант с суффиксом (AGENT_API_URL_DEV), затем общий (AGENT_API_URL).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

ENVS = ("dev", "stage")


def load_dotenv(path: str | Path = ".env") -> None:
    """Прочитать KEY=VALUE из файла в os.environ. Уже заданные переменные не перезаписываются."""
    file = Path(path)
    if not file.exists():
        return
    for line in file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _var(name: str, env: str, default: str = "") -> str:
    return os.getenv(f"{name}_{env.upper()}") or os.getenv(name) or default


@dataclass(frozen=True)
class Settings:
    env: str
    # --- агент (то, что тестируем) ---
    agent_url: str
    agent_api_key: str
    agent_auth_header: str      # в каком заголовке передавать ключ
    agent_auth_scheme: str      # префикс значения: "Bearer" или пусто
    agent_payload_mode: str     # "langflow" | "isu" (бэкенд ИСУ, два шага) | "plain" (поля кейса как есть)
    agent_input_format: str     # для langflow: что класть в input_value: "json" (поля кейса) | "transcript"
    agent_tweaks: dict          # для langflow: поле tweaks запроса (например проект и load_id для записи датасета)
    agent_response_field: str   # путь к тексту ответа в JSON, например "result.text"; пусто = тело как есть
    agent_timeout_s: float
    agent_sberpdi: str          # isu: значение заголовка sberPdi (⚠️ ОТКРЫТО: что это)
    agent_session_field: str    # isu: путь к номеру сессии в ответе на /client/prompt (⚠️ ОТКРЫТО)
    agent_poll_interval_s: float  # isu: пауза между чтениями /messages
    # --- судья (LLM, OpenAI-совместимый /chat/completions) ---
    judge_base_url: str
    judge_api_key: str
    judge_model: str
    judge_timeout_s: float

    def missing_for_live(self) -> list[str]:
        """Какие обязательные переменные не заданы для боевого прогона."""
        required = {
            "AGENT_API_URL": self.agent_url,
            "JUDGE_BASE_URL": self.judge_base_url,
            "JUDGE_MODEL": self.judge_model,
        }
        return [name for name, value in required.items() if not value]


# ⚠️ ОТКРЫТО: путь по стандартному ответу Langflow для Chat Output, на реальном флоу не проверялся.
LANGFLOW_RESPONSE_FIELD = "outputs.0.outputs.0.results.message.text"


def _tweaks(env: str) -> dict:
    raw = _var("AGENT_TWEAKS", env)
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"AGENT_TWEAKS должен быть JSON-объектом: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("AGENT_TWEAKS должен быть JSON-объектом")
    return data


def load_settings(env: str | None = None) -> Settings:
    load_dotenv()
    env = env or os.getenv("ISU_ENV", "dev")
    if env not in ENVS:
        raise ValueError(f"Неизвестное окружение: {env!r}, допустимо: {ENVS}")
    mode = _var("AGENT_PAYLOAD_MODE", env, "langflow")
    if mode not in ("langflow", "isu", "plain"):
        raise ValueError(f"AGENT_PAYLOAD_MODE: допустимо langflow | isu | plain, получено {mode!r}")
    langflow = mode == "langflow"
    return Settings(
        env=env,
        agent_url=_var("AGENT_API_URL", env),
        agent_api_key=_var("AGENT_API_KEY", env),
        # Langflow принимает ключ в заголовке x-api-key без префикса
        agent_auth_header=_var("AGENT_AUTH_HEADER", env, "x-api-key" if langflow else "Authorization"),
        agent_auth_scheme=_var("AGENT_AUTH_SCHEME", env, "" if langflow else "Bearer"),
        agent_payload_mode=mode,
        agent_input_format=_var("AGENT_INPUT_FORMAT", env, "json"),
        agent_tweaks=_tweaks(env),
        agent_response_field=_var("AGENT_RESPONSE_FIELD", env, LANGFLOW_RESPONSE_FIELD if langflow else ""),
        agent_timeout_s=float(_var("AGENT_TIMEOUT_S", env, "300")),
        agent_sberpdi=_var("AGENT_SBERPDI", env),
        agent_session_field=_var("AGENT_SESSION_FIELD", env),
        agent_poll_interval_s=float(_var("AGENT_POLL_INTERVAL_S", env, "5")),
        judge_base_url=_var("JUDGE_BASE_URL", env),
        judge_api_key=_var("JUDGE_API_KEY", env),
        judge_model=_var("JUDGE_MODEL", env),
        judge_timeout_s=float(_var("JUDGE_TIMEOUT_S", env, "300")),
    )

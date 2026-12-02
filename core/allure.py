"""Запись результатов в формат Allure (папка allure-results/): шаги, вложения, статусы.

Дальше отчёт строится командой `allure serve runs/<прогон>/allure-results` (или открыть report.html из папки прогона).
Статусы: passed | failed (судья забраковал ответ) | broken (сбой самой проверки: сеть, судья, кейс).
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

from core.runner import CaseRun
from core.spec import AgentSpec

CATEGORIES = [
    {"name": "Агент ошибся (вердикт судьи)", "matchedStatuses": ["failed"], "messageRegex": "^Судья.*"},
    {"name": "Сбой самой проверки (не вина агента)", "matchedStatuses": ["broken"]},
]

DESCRIPTION = (
    "Ответ агента оценивает LLM-судья. Нейросеть читает транскрипт, эталонный и фактический ответы "
    "и оценивает смысл целиком: совпадают ли тип и контекст встречи, цели, роли и участники, нет ли выдумок.\n\n"
    "Кейс пройден, если судья вынес вердикт PASS.\n\n"
    "«Сбой проверки» значит, что сломалась сама проверка (недоступен агент или судья), а не агент ответил неверно."
)

def _ms() -> int:
    return int(time.time() * 1000)


def _attach(folder: Path, prefix: str, kind: str, name: str, content: Any, ext: str = "json") -> dict[str, str]:
    """Вложение с читаемым именем: <агент>__<кейс>__<вид>-attachment.<расширение>."""
    if isinstance(content, str):
        ext = "txt"
    source = f"{prefix}__{kind}-attachment.{ext}"
    text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False, indent=2)
    (folder / source).write_text(text, encoding="utf-8")
    return {"name": name, "source": source, "type": "text/plain" if ext == "txt" else "application/json"}


def _short(text: str, limit: int = 160) -> str:
    return text if len(text) <= limit else text[:limit].rstrip() + "… (полностью во вложении)"


def _step(name: str, passed: bool, steps: list | None = None, attachments: list | None = None) -> dict[str, Any]:
    now = _ms()
    return {"name": _short(name), "status": "passed" if passed else "failed", "stage": "finished",
            "start": now, "stop": now, "steps": steps or [], "attachments": attachments or []}


def write_result(spec: AgentSpec, case, run: CaseRun | None, error: Exception | None,
                 started_ms: int, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    prefix = f"{spec.name}__{case.case_id}"
    attachments = ([_attach(folder, prefix, "expected", "Эталон: что ожидали от агента", case.expected)]
                   if case.has_expected else [])
    for fname, text in case.texts.items():
        attachments.append(_attach(folder, prefix, fname.removesuffix(".txt"),
                                   "Вход агента: транскрипт" if fname == "transcript.txt" else f"Вход: {fname}", text, "txt"))
    steps: list[dict[str, Any]] = []
    if run is None:
        status, message = "broken", f"{type(error).__name__}: {error}"
        steps.append(_step("Прогон кейса прервался: сбой самой проверки, не вина агента", False))
    else:
        attachments.append(_attach(folder, prefix, "agent-answer", "Ответ агента: что получили", run.actual))
        attachments.append(_attach(folder, prefix, "raw-api-response", "Сырой ответ API (для отладки)",
                                   run.response.raw[:20000], "txt"))
        steps.append(_step(f"Агент ответил за {run.response.duration_s:.1f} с", True))
        v = run.verdict
        steps.append(_step(f"LLM-судья оценил ответ целиком{'' if case.has_expected else ' (без эталона, только по транскрипту)'}: "
                           f"{'ПРОЙДЕН' if v.passed else 'ПРОВАЛЕН'}",
                           v.passed, steps=[_step(v.reason, v.passed)],
                           attachments=[_attach(folder, prefix, "judge-verdict", "Вердикт судьи (JSON)", v.raw)]))
        message = "" if v.passed else "Судья: " + v.reason
        status = "passed" if run.passed else "failed"
    result = {
        "uuid": str(uuid.uuid4()),
        "historyId": f"{spec.name}/{case.case_id}",
        "name": case.case_id,
        "fullName": f"agents.{spec.name}.{case.case_id}",
        "status": status,
        "statusDetails": {"message": message} if message else {},
        "description": DESCRIPTION, "stage": "finished", "start": started_ms, "stop": _ms(),
        "labels": [{"name": "suite", "value": spec.name}, {"name": "feature", "value": spec.name},
                   {"name": "story", "value": case.case_id}, {"name": "framework", "value": "isu-autotests-api"},
                   {"name": "tag", "value": "с эталоном" if case.has_expected else "без эталона"}],
        "steps": steps, "attachments": attachments,
    }
    path = folder / f"{prefix}-result.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "categories.json").write_text(json.dumps(CATEGORIES, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def write_environment(props: dict[str, str], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "environment.properties").write_text(
        "".join(f"{k}={v}\n" for k, v in props.items() if v), encoding="utf-8")

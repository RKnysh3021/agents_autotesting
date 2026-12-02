"""Один прогон кейса: агент → LLM-судья → результат."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.agent_client import AgentClient, AgentResponse
from core.cases import Case
from core.judge import Judge, Verdict
from core.spec import AgentSpec


@dataclass(frozen=True)
class CaseRun:
    case: Case
    response: AgentResponse
    actual: str                    # ответ агента (текст)
    verdict: Verdict               # вердикт LLM-судьи

    @property
    def passed(self) -> bool:
        return self.verdict.passed

    def summary(self) -> str:
        lines = [f"Кейс {self.case.case_id}: {'PASS' if self.passed else 'FAIL'}"]
        lines.append(self.verdict.summary())
        return "\n".join(lines)


def run_case(spec: AgentSpec, case: Case, agent: AgentClient, judge: Judge) -> CaseRun:
    response = agent.ask(case)
    actual = response.text
    verdict = judge.evaluate(case, actual)
    return CaseRun(case=case, response=response, actual=actual, verdict=verdict)


def save_run(run: CaseRun, folder: Path | str) -> Path:
    folder = Path(folder)
    """Сохранить результат в reports/<прогон>/<кейс>.json: ответ агента, эталон, вердикт."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{run.case.case_id}.json"
    data = {
        "case_id": run.case.case_id,
        "passed": run.passed,
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "agent_duration_s": round(run.response.duration_s, 2),
        "expected": run.case.expected,
        "agent_output": run.actual,
        "judge": {
            "status": run.verdict.status, "reason": run.verdict.reason,
        },
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path

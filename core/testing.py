"""Общая часть боевого теста: каждый agents/<имя>/test_agent.py вызывает run_golden_case().

Результаты делятся по агентам. Каждый запуск pytest получает у каждого агента свою папку runs/<агент>/<дата_время>/:
    allure-results/   файлы для Allure, имена читаемые
    allure-report/    полный отчёт Allure (если установлен Allure CLI), с историей прошлых прогонов ЭТОГО агента
    results/          подробный JSON по каждому кейсу
    report.html       простой отчёт без установки Allure
    summary.json      сводка прогона
runs/<агент>/INDEX.md — журнал прогонов агента, runs/INDEX.md — общий журнал всех агентов. Новые сверху.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from core.agent_client import AgentClient
from core.allure import write_environment, write_result
from core.allure_report import build_report
from core.cases import Case
from core.judge import Judge, ModelClient
from core.report_html import render
from core.runner import run_case, save_run
from core.settings import Settings, load_settings
from core.spec import AgentSpec

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"
RUN_ID = time.strftime("%Y-%m-%d_%H-%M-%S")
_entries: list[dict] = []          # итоги кейсов этого запуска pytest (всех агентов)
_settings: Settings | None = None


def run_dir(agent: str) -> Path:
    """Папка этого запуска для одного агента: runs/<агент>/<дата_время>/."""
    return RUNS_DIR / agent / RUN_ID


def run_golden_case(spec: AgentSpec, case: Case) -> None:
    global _settings
    settings = _settings = load_settings()
    missing = settings.missing_for_live()
    if missing:
        pytest.fail(f"Не заданы переменные: {', '.join(missing)}. Скопируйте .env.example в .env и заполните.")
    folder = run_dir(spec.name)
    allure_dir = folder / "allure-results"
    write_environment({"run": RUN_ID, "ISU_ENV": settings.env, "agent_mode": settings.agent_payload_mode,
                       "agent_url": settings.agent_url, "judge_model": settings.judge_model}, allure_dir)
    started = int(time.time() * 1000)
    try:
        run = run_case(spec, case, AgentClient(settings, spec), Judge(ModelClient(settings), spec))
    except Exception as exc:  # сбой самой проверки: в Allure это статус broken, тест падает как раньше
        write_result(spec, case, None, exc, started, allure_dir)
        _entries.append({"agent": spec.name, "case": case.case_id, "status": "broken", "reason": str(exc)[:300]})
        raise
    save_run(run, folder / "results")
    write_result(spec, case, run, None, started, allure_dir)
    _entries.append({"agent": spec.name, "case": case.case_id, "status": "passed" if run.passed else "failed",
                     "reason": run.verdict.reason})
    print(run.summary())
    assert run.passed, run.summary()


def finish_session() -> None:
    """Вызывается в конце запуска pytest: по каждому агенту сводка, отчёты и журнал. Без кейсов ничего не делает."""
    if not _entries or _settings is None:
        return
    for agent in sorted({e["agent"] for e in _entries}):
        _finish_agent(agent, [e for e in _entries if e["agent"] == agent])
    write_root_index()


def _finish_agent(agent: str, entries: list[dict]) -> None:
    folder, agent_runs = run_dir(agent), RUNS_DIR / agent
    counts = {s: sum(e["status"] == s for e in entries) for s in ("passed", "failed", "broken")}
    summary = {"run": RUN_ID, "agent": agent, "env": _settings.env, "agent_mode": _settings.agent_payload_mode,
               "judge_model": _settings.judge_model, **counts, "total": len(entries), "cases": entries}
    (folder / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    render(folder / "allure-results", folder / "report.html", f" · {agent} · прогон {RUN_ID}")
    allure_report = build_report(folder, agent_runs)       # история берётся из прошлых прогонов этого же агента
    write_agent_index(agent)
    print(f"\n{agent}, прогон {RUN_ID}: пройдено {counts['passed']}, провалено {counts['failed']}, "
          f"сбоев {counts['broken']}")
    print(f"Отчёт:   {folder / 'report.html'}")
    if allure_report:
        print(f"Allure:  allure open {allure_report}")


HEADER = ("| Прогон | Агент | Окружение | Режим вызова | Судья | Пройдено | Провалено | Сбоев | Отчёт |\n"
          "|---|---|---|---|---|---|---|---|---|\n")


def _rows(summaries: list[Path], base: Path) -> list[str]:
    rows = []
    for path in summaries:
        s = json.loads(path.read_text(encoding="utf-8"))
        link = path.parent.relative_to(base).as_posix() + "/report.html"
        rows.append(f"| {s['run']} | {s.get('agent', '')} | {s['env']} | {s['agent_mode']} | {s['judge_model']} | "
                    f"{s['passed']} | {s['failed']} | {s['broken']} | [отчёт]({link}) |")
    return rows


def write_agent_index(agent: str) -> None:
    """runs/<агент>/INDEX.md: прогоны одного агента, новые сверху."""
    base = RUNS_DIR / agent
    rows = _rows(sorted(base.glob("*/summary.json"), reverse=True), base)
    text = (f"# Журнал прогонов: {agent}\n\nНовые сверху. Allure: `allure open runs/{agent}/<прогон>/allure-report`.\n\n"
            + HEADER + "\n".join(rows) + "\n")
    (base / "INDEX.md").write_text(text, encoding="utf-8")


def write_root_index() -> None:
    """runs/INDEX.md: все прогоны всех агентов, новые сверху."""
    summaries = sorted(RUNS_DIR.glob("*/*/summary.json"), key=lambda p: (p.parent.name, p.parent.parent.name),
                       reverse=True)
    text = ("# Журнал прогонов всех агентов\n\nНовые сверху. Прогоны одного агента: `runs/<агент>/INDEX.md`.\n\n"
            + HEADER + "\n".join(_rows(summaries, RUNS_DIR)) + "\n")
    (RUNS_DIR / "INDEX.md").write_text(text, encoding="utf-8")

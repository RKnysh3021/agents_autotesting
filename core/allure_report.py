"""Полноценный отчёт Allure: собирается из allure-results командой `allure generate` и хранится в папке прогона.

Нужен установленный Allure CLI (brew install allure). Если его нет, шаг пропускается, остальное работает.
История: перед сборкой в результаты копируется папка history из предыдущего отчёта, поэтому в Allure
появляются тренды и сравнение с прошлыми запусками.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def build_report(run_dir: Path, runs_dir: Path) -> Path | None:
    """Собрать <папка прогона>/allure-report; runs_dir — папка прогонов этого агента (runs/<агент>). Возвращает путь к отчёту или None, если собрать не удалось."""
    exe = shutil.which("allure")
    if not exe:
        print("Allure CLI не найден, полный отчёт не собран (установка: brew install allure). "
              "Простой отчёт report.html готов.")
        return None
    results, report = run_dir / "allure-results", run_dir / "allure-report"
    # история: самый свежий предыдущий прогон, у которого собран отчёт с папкой history
    earlier = sorted(p for p in runs_dir.glob("*/allure-report/history") if p.parent.parent.name < run_dir.name)
    if earlier:
        shutil.copytree(earlier[-1], results / "history", dirs_exist_ok=True)
    cmd = [exe, "generate", str(results), "-o", str(report), "--clean"]
    if os.getenv("ALLURE_SINGLE_FILE") == "1":
        cmd.append("--single-file")  # один HTML-файл; поддерживается не всеми версиями Allure
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"Allure-отчёт не собран: {type(exc).__name__}: {exc}")
        return None
    if done.returncode != 0:
        print(f"Allure-отчёт не собран (код {done.returncode}): {(done.stderr or done.stdout).strip()[-400:]}")
        return None
    return report

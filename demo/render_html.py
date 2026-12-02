"""Собрать HTML-отчёт из папки allure-results вручную: python demo/render_html.py <allure-results> [выход.html]

Обычно это не нужно: отчёт report.html создаётся сам в папке прогона runs/<дата>/.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.report_html import render  # noqa: E402

src = Path(sys.argv[1] if len(sys.argv) > 1 else "allure-results")
out = Path(sys.argv[2] if len(sys.argv) > 2 else "allure-report.html")
print(f"Готово: {out} ({render(src, out)} кейсов)")

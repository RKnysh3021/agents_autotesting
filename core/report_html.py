"""Простой HTML-отчёт из папки allure-results без установки Allure (упрощённый предпросмотр)."""
from __future__ import annotations

import html
import json
from pathlib import Path

COLOR = {"passed": "#1f9d57", "failed": "#d64545", "broken": "#c98a00", "skipped": "#8a94a3"}
LABEL = {"passed": "Пройден", "failed": "Провален", "broken": "Сбой проверки"}
MARK = {"passed": "✓", "failed": "✗", "skipped": "–", "broken": "!"}
ORDER = ("broken", "failed", "passed")  # проблемные кейсы выше пройденных
e = html.escape

CSS = """body{font:15px/1.5 system-ui,sans-serif;margin:0;background:#f4f5f7;color:#1c2430}
header{background:#1f2a37;color:#fff;padding:22px 32px}header h1{margin:0 0 10px;font-size:22px}
.kpi span{display:inline-block;margin-right:26px;font-size:18px;font-weight:600}.env{font-size:12px;color:#aab4c3;margin-top:10px}
main{max-width:960px;margin:22px auto;padding:0 16px}
.legend{background:#fff;border-radius:6px;padding:4px 20px;margin-bottom:18px;border-left:6px solid #2a5db0}
.legend h3{margin:14px 0 4px}.legend p{margin:6px 0 12px;color:#3b4656}
section{background:#fff;padding:14px 20px;margin:12px 0;border-radius:6px}
.top{display:flex;align-items:center;gap:10px}.name{font-size:18px;font-weight:600}
.badge{color:#fff;font-size:12px;padding:3px 11px;border-radius:12px;font-weight:600}
.suite{color:#7a8594;font-size:13px;margin-bottom:6px}
.why{background:#fdf1f1;color:#8f2a2a;padding:9px 12px;border-radius:4px;margin:8px 0}
ul.steps,ul.steps ul{list-style:none;padding-left:20px;margin:6px 0}ul.steps ul{color:#4b5666;font-size:14px}
.att{margin-top:8px;border-top:1px solid #eceff3;padding-top:6px}
summary{cursor:pointer;color:#2a5db0;margin:3px 0;font-size:14px}
pre{background:#f0f1f3;padding:10px;overflow:auto;white-space:pre-wrap;font-size:12.5px;border-radius:4px}
footer{text-align:center;color:#8a94a3;font-size:12px;margin:20px}"""


def _steps(steps) -> str:
    out = []
    for st in steps:
        kids = _steps(st.get("steps", []))
        mark = f'<b style="color:{COLOR.get(st["status"], "#999")}">{MARK.get(st["status"], "?")}</b>'
        out.append(f'<li>{mark} {e(st["name"])}{"<ul>" + kids + "</ul>" if kids else ""}</li>')
    return "".join(out)


def _attachments(src: Path, r: dict) -> str:
    items = list(r.get("attachments", []))
    for st in r["steps"]:
        items += st.get("attachments", [])
    out = []
    for a in items:
        p = src / a["source"]
        body = e(p.read_text(encoding="utf-8")) if p.exists() else "(файл не найден)"
        out.append(f"<details><summary>{e(a['name'])}</summary><pre>{body}</pre></details>")
    return "".join(out)


def render(src: Path, out: Path, title_suffix: str = "") -> int:
    """Собрать HTML из src (папка allure-results) в файл out. Возвращает число кейсов."""
    results = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(src.glob("*-result.json"))]
    counts = {s: sum(r["status"] == s for r in results) for s in ORDER}
    env_path = src / "environment.properties"
    env_html = " · ".join(e(l) for l in env_path.read_text(encoding="utf-8").splitlines()) if env_path.exists() else ""
    legend = results[0].get("description", "") if results else ""
    legend_html = "".join(f"<p>{e(par).replace('**', '')}</p>" for par in legend.split("\n\n"))
    cards = []
    for r in sorted(results, key=lambda r: ORDER.index(r["status"])):
        msg = r.get("statusDetails", {}).get("message", "")
        suite = next(l["value"] for l in r["labels"] if l["name"] == "suite")
        why = f'<div class="why"><b>Почему провален:</b> {e(msg)}</div>' if msg and r["status"] != "passed" else ""
        cards.append(
            f'<section style="border-left:6px solid {COLOR[r["status"]]}"><div class="top">'
            f'<span class="name">{e(r["name"])}</span>'
            f'<span class="badge" style="background:{COLOR[r["status"]]}">{LABEL[r["status"]]}</span></div>'
            f'<div class="suite">агент: {e(suite)}</div>{why}<ul class="steps">{_steps(r["steps"])}</ul>'
            f'<div class="att">{_attachments(src, r)}</div></section>')
    out.write_text(
        f'<!doctype html><html lang="ru"><meta charset="utf-8"><title>Отчёт автотестов AI-агентов ИСУ</title>'
        f"<style>{CSS}</style><header><h1>Отчёт автотестов AI-агентов ИСУ{e(title_suffix)}</h1>"
        f'<div class="kpi"><span style="color:#7ee2a8">Пройдено: {counts["passed"]}</span>'
        f'<span style="color:#ffaaaa">Провалено: {counts["failed"]}</span>'
        f'<span style="color:#ffd76a">Сбой проверки: {counts["broken"]}</span><span>Всего: {len(results)}</span></div>'
        f'<div class="env">{env_html}</div></header><main><div class="legend"><h3>Как читать отчёт</h3>{legend_html}</div>'
        f'{"".join(cards)}</main><footer>Упрощённый предпросмотр без Allure. '
        f"Полный отчёт: allure serve allure-results</footer></html>", encoding="utf-8")
    return len(results)

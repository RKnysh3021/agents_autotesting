"""Эталонные данные, общие для всех агентов: чтение golden_data/<кейс>/ в объекты Case.

Один кейс = одна папка агента:
    expected_output.txt   эталонный ответ агента (текст). Необязателен: без него судья сверяет ответ только с входом
    case.yaml             параметры кейса (что именно, решает агент в agents/<имя>/agent.py)
    *.txt                 входные тексты кейса (например transcript.txt)
Общий код ничего не знает про поля конкретного агента.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


class CaseError(ValueError):
    """Кейс в golden_data заполнен неверно."""


@dataclass(frozen=True)
class Case:
    case_id: str
    expected: str = ""                                       # эталонный ответ агента (текст); "" = эталона нет
    meta: dict[str, Any] = field(default_factory=dict)       # содержимое case.yaml
    texts: dict[str, str] = field(default_factory=dict)      # имя файла .txt -> содержимое

    @property
    def has_expected(self) -> bool:
        return bool(self.expected)

    def text(self, name: str) -> str:
        if not self.texts.get(name):
            raise CaseError(f"{self.case_id}: нет или пустой файл {name}")
        return self.texts[name]

    def require(self, *keys: str) -> None:
        for key in keys:
            if self.meta.get(key) in (None, ""):
                raise CaseError(f"{self.case_id}: в case.yaml не задано поле {key}")


def load_case(folder: Path) -> Case:
    case_id = folder.name
    if not (folder / "case.yaml").exists():
        raise CaseError(f"{case_id}: нет файла case.yaml")
    meta = yaml.safe_load((folder / "case.yaml").read_text(encoding="utf-8")) or {}
    expected_file = folder / "expected_output.txt"
    expected = expected_file.read_text(encoding="utf-8").strip() if expected_file.exists() else ""
    if expected_file.exists() and not expected:
        raise CaseError(f"{case_id}: expected_output.txt пустой (удалите файл, если эталона нет)")
    texts = {p.name: p.read_text(encoding="utf-8").strip() for p in sorted(folder.glob("*.txt"))
             if p.name != "expected_output.txt"}
    return Case(case_id=case_id, expected=expected, meta=meta, texts=texts)


def load_cases(root: Path) -> list[Case]:
    """Все кейсы из папки golden_data агента, по алфавиту. Папки на «.» и «_» пропускаются."""
    folders = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith((".", "_")))
    return [load_case(folder) for folder in folders]

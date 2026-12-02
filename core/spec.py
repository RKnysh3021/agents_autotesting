"""Описание агента. Всё, что отличается между агентами, лежит в agents/<имя>/agent.py и выглядит так."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from core.cases import Case


@dataclass(frozen=True)
class IsuRoute:
    """Адрес агента в бэкенде ИСУ (isu-gigachat-integration): поля treeCode и nodeId запроса /client/prompt.
    None = не известно, тест остановится с пометкой ⚠️ ОТКРЫТО."""
    tree_code: str | None = None
    node_id: int | None = None


@dataclass(frozen=True)
class AgentSpec:
    name: str
    endpoint: str                                              # Langflow: имя флоу в URL /run/<endpoint>
    folder: Path                                               # папка агента (там golden_data/ и rubric.md)
    build_input: Callable[[Case], dict[str, Any]]              # поля запроса к агенту
    judge_context: Callable[[Case], str]                       # что показать судье кроме полей (транскрипт)
    isu: IsuRoute = IsuRoute()                                 # нужен только для AGENT_PAYLOAD_MODE=isu

    @property
    def golden_dir(self) -> Path:
        return self.folder / "golden_data"

    @property
    def rubric_path(self) -> Path:
        return self.folder / "rubric.md"

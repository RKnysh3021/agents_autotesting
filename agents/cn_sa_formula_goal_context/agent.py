"""Всё, что специфично для флоу cn_sa_formula_goal_context (Langflow): запрос, проверки, поля для судьи."""
from pathlib import Path
from typing import Any

from core.cases import Case
from core.spec import AgentSpec, IsuRoute


def build_input(case: Case) -> dict[str, Any]:
    """Поля запроса по описанию флоу: transcription, mentor_tab_num, meeting_id."""
    case.require("meeting_id", "mentor_tab_num")
    return {
        "transcription": case.text("transcript.txt"),
        "mentor_tab_num": case.meta["mentor_tab_num"],
        "meeting_id": str(case.meta["meeting_id"]),
    }


def judge_context(case: Case) -> str:
    return f"ТРАНСКРИПТ:\n{case.text('transcript.txt')}"


SPEC = AgentSpec(
    name="cn_sa_formula_goal_context",
    endpoint="cn_sa_formula_goal_context",
    folder=Path(__file__).parent,
    build_input=build_input,
    judge_context=judge_context,
    # ⚠️ ОТКРЫТО: treeCode и nodeId этого агента в бэкенде ИСУ не известны (пример ручки дан для ckr_summarization,
    # nodeId 10, это другой агент). Нужны только для AGENT_PAYLOAD_MODE=isu.
    isu=IsuRoute(tree_code=None, node_id=None),
)

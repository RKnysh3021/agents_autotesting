"""БОЕВОЙ тест агента cn_sa_formula_goal_context: каждый кейс из golden_data → агент → проверки → судья."""
import pytest

from agents.cn_sa_formula_goal_context.agent import SPEC
from core.cases import load_cases
from core.testing import run_golden_case


@pytest.mark.parametrize("case", load_cases(SPEC.golden_dir), ids=lambda c: c.case_id)
def test_agent_output_matches_golden(case):
    run_golden_case(SPEC, case)

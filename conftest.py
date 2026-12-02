"""Корневой conftest: после каждого запуска pytest собирает сводку и отчёт прогона (см. core/testing.py)."""


def pytest_sessionfinish(session, exitstatus):
    from core.testing import finish_session
    finish_session()

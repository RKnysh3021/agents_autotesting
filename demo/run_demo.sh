#!/usr/bin/env bash
# Демо одной командой: агент → тесты (судья — локальная модель) → HTML-отчёт.
#   bash demo/run_demo.sh          агент — «живая» локальная модель (результат непредсказуем)
#   bash demo/run_demo.sh canned   агент — заготовленные ответы (стабильно показывают пройден/провален)
# Запуск из корня репозитория: bash demo/run_demo.sh
set -u
cd "$(dirname "$0")/.."
# Демо-настройки задаются переменными окружения и имеют приоритет над вашим .env (он не меняется)
set -a; . demo/env.demo; set +a
curl -s http://localhost:11434/api/tags >/dev/null || { echo "Ollama не запущен. Запустите приложение Ollama или 'ollama serve'."; exit 1; }
if [ "${1:-}" = "canned" ]; then AGENT_SCRIPT=demo/fake_agent.py; else AGENT_SCRIPT=demo/llm_agent.py; fi
python3 "$AGENT_SCRIPT" >/tmp/demo_agent.log 2>&1 &
AGENT_PID=$!
sleep 1
python3 -m pytest agents/cn_sa_formula_goal_context/test_agent.py -v -p no:cacheprovider
kill $AGENT_PID 2>/dev/null
LAST=$(ls -d runs/cn_sa_formula_goal_context/*/ 2>/dev/null | sort | tail -1)
echo
echo "Папка прогона:           $LAST"
echo "Простой отчёт:           открыть ${LAST}report.html"
echo "Журнал агента:           runs/cn_sa_formula_goal_context/INDEX.md (общий: runs/INDEX.md)"
echo "Полный Allure:           allure open ${LAST}allure-report   (brew install allure)"

# isu-autotests-api

API-автотесты AI-агентов ИСУ. Один общий движок (`core/`) и по папке на каждого агента (`agents/<имя>/`).

## Структура
```
core/                       общий код, ничего не знает про конкретного агента
  agent_client.py           вызов API агента
  judge.py                  LLM-судья
  runner.py, testing.py     связка: агент → LLM-судья → отчёт
  cases.py, settings.py      чтение golden_data и настроек
  allure.py, allure_report.py, report_html.py   отчёты
agents/<имя>/               всё про одного агента
  agent.py                  описание: запрос к агенту и контекст для судьи
  rubric.md                 инструкция судье
  golden_data/<кейс>/       эталон: вход + ожидаемый ответ + case.yaml
  test_agent.py             БОЕВОЙ тест (результат)
  test_trace.py             ДУБЛЬ-ТЕСТ (разбор трейса Langfuse)
```
Тест агента импортирует только `core/` и свою папку. Новый агент = новая папка `agents/<имя>/` по образцу
`cn_sa_formula_goal_context`, `core/` не меняется.

## Статус агентов
| Агент | Боевой тест | Дубль-тест |
|---|---|---|
| cn_sa_formula_goal_context | работает, 3 кейса | заготовка ⚠️ ОТКРЫТО (вопрос 8) |
| cn_assignments_v2 | заготовка ⚠️ ОТКРЫТО (вопросы 1, 11, 15) | заготовка |
| customlab_task_tracker_dyn | заготовка ⚠️ ОТКРЫТО (вопросы 1, 11, 15) | заготовка |

## Запуск
```
pip install pytest pyyaml
cp .env.example .env                                   # адрес агента, ключи, судья
python -m pytest -s                                    # все агенты
python -m pytest agents/cn_sa_formula_goal_context -s  # один агент
```
`AGENT_API_URL` теперь база Langflow (`https://<langflow>/api/v1/run`), имя флоу добавляется из `agent.py`.
Результаты делятся по агентам: каждый запуск pytest кладёт у каждого агента свою папку.
```
runs/
  INDEX.md                          общий журнал всех агентов, новые сверху
  cn_sa_formula_goal_context/       всё про одного агента
    INDEX.md                        журнал прогонов этого агента
    2026-11-24_23-15-02/            один прогон
      report.html                   простой отчёт, открывается двойным кликом
      summary.json                  сводка: пройдено / провалено / сбоев
      allure-results/               сырые результаты Allure
      allure-report/                полный отчёт Allure: `allure open runs/<агент>/<прогон>/allure-report`
      results/<кейс>.json           подробный итог по каждому кейсу
  cn_assignments_v2/
    ...
```
Полный отчёт Allure собирается сам после прогона, нужен `brew install allure`. Папка `history` берётся из предыдущего
прогона того же агента, поэтому в отчёте видны тренды. Без Allure CLI остаётся простой `report.html`. `ALLURE_SINGLE_FILE=1` даёт один HTML-файл
(зависит от версии Allure).
Имена файлов читаемые: `<агент>__<кейс>__expected-attachment.txt`, `...__agent-answer-attachment.txt` и так далее.

## ⚠️ ОТКРЫТО
- Реальный curl и пример ответа флоу из вкладки Langflow «API» (вопросы 1, 11, 15): путь к тексту ответа
  по умолчанию `outputs.0.outputs.0.results.message.text` не проверен.
- Флоу cn_sa_formula_goal_context пишет в agent-dataset; тестовые `project_name`/`load_id` через `AGENT_TWEAKS` не заданы.
- `meeting_id`: нужна реальная запись встречи (вопрос 22).
- Безопасность не тестируется (решение D-025).

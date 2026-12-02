"""ДЕМО: «живой» агент. Читает транскрипт и сам пишет разбор через локальную модель (Ollama).

По протоколу Langflow, как настоящий флоу, но внутри не заготовки, а нейросеть с промтом из demo/agent_prompt.md.
Результат непредсказуем: агент может ответить верно, а может ошибиться, судья оценит то, что получилось.
Запуск: python demo/llm_agent.py   (порт 8099)
Переменные: AGENT_LLM_BASE_URL (по умолчанию http://localhost:11434/v1), AGENT_LLM_MODEL (по умолчанию qwen2.5:7b-instruct).
"""
import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BASE_URL = os.getenv("AGENT_LLM_BASE_URL", "http://localhost:11434/v1").rstrip("/")
MODEL = os.getenv("AGENT_LLM_MODEL", "qwen2.5:7b-instruct")
PROMPT = (Path(__file__).parent / "agent_prompt.md").read_text(encoding="utf-8")


def ask_model(transcript: str) -> str:
    payload = {"model": MODEL, "temperature": 0.2,
               "messages": [{"role": "system", "content": PROMPT},
                            {"role": "user", "content": f"ТРАНСКРИПТ:\n{transcript}"}]}
    request = urllib.request.Request(f"{BASE_URL}/chat/completions", method="POST",
                                     data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.loads(response.read().decode("utf-8"))["choices"][0]["message"]["content"].strip()


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
        fields = json.loads(body["input_value"])
        try:
            text, status = ask_model(fields["transcription"]), 200
        except Exception as exc:  # модель недоступна: отдаём понятную ошибку, а не пустой ответ
            text, status = f"Ошибка демо-агента: {type(exc).__name__}: {exc}", 500
        data = json.dumps({"outputs": [{"outputs": [{"results": {"message": {"text": text}}}]}]},
                          ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print("llm agent:", fmt % args)


if __name__ == "__main__":
    print(f"Живой агент ({MODEL}) слушает http://127.0.0.1:8099/api/v1/run/cn_sa_formula_goal_context")
    HTTPServer(("127.0.0.1", 8099), Handler).serve_forever()

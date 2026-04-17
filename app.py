import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


BASE_DIR = Path(__file__).resolve().parent


def load_env_file() -> None:
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if key and key not in os.environ:
            os.environ[key] = value


load_env_file()

PORT = int(os.environ.get("PORT", "3000"))
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")
YANDEX_API_KEY = os.environ.get("YANDEX_API_KEY", "")
YANDEX_MODEL_URI = os.environ.get("YANDEX_MODEL_URI", "")
DEFAULT_PROVIDER = os.environ.get("DEFAULT_PROVIDER", "yandex")


def read_json_body(handler: BaseHTTPRequestHandler) -> dict:
    content_length = int(handler.headers.get("Content-Length", "0"))
    if content_length <= 0:
        return {}
    payload = handler.rfile.read(content_length)
    return json.loads(payload.decode("utf-8"))


def send_json(handler: BaseHTTPRequestHandler, status_code: int, data: dict) -> None:
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    handler.send_response(status_code)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def post_json(url: str, headers: dict, payload: dict) -> tuple[int, dict]:
    request = Request(
        url=url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            body = response.read().decode("utf-8")
            return response.status, json.loads(body)
    except HTTPError as error:
        body = error.read().decode("utf-8")
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError:
            parsed = {"error": body or "HTTP error"}
        return error.code, parsed
    except URLError as error:
        return 500, {"error": f"Сетевая ошибка: {error.reason}"}


class ChatHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/api/health":
            self.handle_health()
            return

        file_path = BASE_DIR / ("index.html" if self.path == "/" else self.path.lstrip("/"))
        if not file_path.exists() or not file_path.is_file():
            send_json(self, 404, {"error": "Файл не найден"})
            return

        content = file_path.read_bytes()
        content_type, _ = mimetypes.guess_type(str(file_path))
        self.send_response(200)
        self.send_header("Content-Type", f"{content_type or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        if self.path != "/api/chat":
            send_json(self, 405, {"error": "Метод не поддерживается."})
            return
        self.handle_chat()

    def handle_health(self) -> None:
        has_deepseek = bool(DEEPSEEK_API_KEY)
        has_yandex = bool(YANDEX_API_KEY and YANDEX_MODEL_URI)
        providers = []
        if has_deepseek:
            providers.append("deepseek")
        if has_yandex:
            providers.append("yandex")

        send_json(
            self,
            200,
            {
                "status": "ok",
                "defaultProvider": DEFAULT_PROVIDER,
                "availableProviders": providers,
                "config": {
                    "deepseekConfigured": has_deepseek,
                    "yandexConfigured": has_yandex,
                    "yandexModelUriSet": bool(YANDEX_MODEL_URI),
                },
            },
        )

    def handle_chat(self) -> None:
        try:
            parsed = read_json_body(self)
        except json.JSONDecodeError:
            send_json(self, 400, {"error": "Некорректный JSON в теле запроса."})
            return

        provider = parsed.get("provider") or DEFAULT_PROVIDER
        messages = parsed.get("messages")
        if not isinstance(messages, list) or not messages:
            send_json(self, 400, {"error": "messages должен быть непустым массивом."})
            return

        if provider == "deepseek":
            self.handle_deepseek(messages)
            return
        if provider == "yandex":
            self.handle_yandex(messages)
            return

        send_json(self, 400, {"error": "Неизвестный provider. Используйте deepseek или yandex."})

    def handle_deepseek(self, messages: list) -> None:
        if not DEEPSEEK_API_KEY:
            send_json(self, 500, {"error": "Не задан DEEPSEEK_API_KEY в переменных окружения."})
            return

        status, payload = post_json(
            url="https://api.deepseek.com/chat/completions",
            headers={
                "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                "Content-Type": "application/json",
            },
            payload={
                "model": DEEPSEEK_MODEL,
                "messages": messages,
                "temperature": 0.7,
            },
        )

        if status >= 400:
            details = payload.get("error", {}).get("message") if isinstance(payload.get("error"), dict) else payload.get("error")
            send_json(self, status, {"error": details or "Ошибка DeepSeek API"})
            return

        reply = (
            payload.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
        )
        send_json(self, 200, {"reply": reply})

    def handle_yandex(self, messages: list) -> None:
        if not YANDEX_API_KEY or not YANDEX_MODEL_URI:
            send_json(
                self,
                500,
                {"error": "Для YandexGPT нужны YANDEX_API_KEY и YANDEX_MODEL_URI в переменных окружения."},
            )
            return

        yandex_messages = []
        for message in messages:
            role = message.get("role")
            if role in {"system", "user", "assistant"}:
                yandex_messages.append({"role": role, "text": str(message.get("content", ""))})

        status, payload = post_json(
            url="https://llm.api.cloud.yandex.net/foundationModels/v1/completion",
            headers={
                "Authorization": f"Api-Key {YANDEX_API_KEY}",
                "Content-Type": "application/json",
            },
            payload={
                "modelUri": YANDEX_MODEL_URI,
                "completionOptions": {
                    "stream": False,
                    "temperature": 0.7,
                    "maxTokens": "2000",
                },
                "messages": yandex_messages,
            },
        )

        if status >= 400:
            details = payload.get("message") or payload.get("error") or "Ошибка YandexGPT API"
            send_json(self, status, {"error": details})
            return

        reply = (
            payload.get("result", {})
            .get("alternatives", [{}])[0]
            .get("message", {})
            .get("text", "")
        )
        send_json(self, 200, {"reply": reply})

    def log_message(self, format: str, *args) -> None:
        return


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), ChatHandler)
    print(f"Server started: http://localhost:{PORT}")
    print(f"Default provider: {DEFAULT_PROVIDER}")
    print(f"DeepSeek model: {DEEPSEEK_MODEL}")
    print(f"Yandex model URI: {YANDEX_MODEL_URI or 'not set'}")
    server.serve_forever()

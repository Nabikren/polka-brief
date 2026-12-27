import csv
import json
import os
import sys
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from time import perf_counter
from urllib.request import Request, urlopen

from analysis_shop import bold_entities, parse, report, summary

ROOT = Path(__file__).resolve().parent
HISTORY = ROOT / "reports"


def config():
    path = ROOT / ".env"
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.startswith("#"):
                key, value = line.split("=", 1)
                env[key.strip()] = value.strip().strip('"')
    return {**env, **os.environ}


def post(url, body, headers=None):
    req = Request(
        url,
        json.dumps(body).encode(),
        {
            "User-Agent": "Polka/1.0",
            "Content-Type": "application/json",
            **(headers or {}),
        },
    )
    with urlopen(req, timeout=12) as res:
        return json.load(res)


def telegram(cfg, method, body):
    try:
        token = cfg["TELEGRAM_BOT_TOKEN"]
        result = post(f"https://api.telegram.org/bot{token}/{method}", body)
        if result["ok"]:
            return result["result"]
    except (OSError, ValueError, KeyError):
        pass
    raise ValueError(
        "Telegram не подтвердил запрос. Проверьте чат, токен и сеть. Перед повтором проверьте сообщения."
    )


def connect():
    cfg = config()
    updates = telegram(cfg, "getUpdates", {"limit": 100})
    ids = {
        m["chat"]["id"]
        for item in updates
        if (m := item.get("message"))
        and m["chat"]["type"] == "private"
        and m.get("text") == "/start"
    }
    if len(ids) != 1:
        raise ValueError(
            "Нужен /start из одного личного чата. При нескольких чатах укажите ID вручную."
        )
    print("ID личного чата для TELEGRAM_CHAT_ID:", ids.pop())


def choose(rep, cfg):
    items = [
        {
            k: r[k]
            for k in ("issues", "actions", "stock", "days", "gap", "ads", "streak")
        }
        for r in rep["rows"]
        if r["issues"]
    ][:3]
    if not items:
        return None, "Сигналов нет, запрос не нужен"
    if not cfg.get("GROQ_API_KEY"):
        return None, "Без AI · нет ключа"
    try:
        start = perf_counter()
        result = post(
            "https://api.groq.com/openai/v1/chat/completions",
            {
                "model": cfg["GROQ_MODEL"],
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {
                        "role": "system",
                        "content": (ROOT / "prompt.txt").read_text(
                            encoding="utf-8-sig"
                        ),
                    },
                    {"role": "user", "content": json.dumps(items, ensure_ascii=False)},
                ],
            },
            {"Authorization": "Bearer " + cfg["GROQ_API_KEY"]},
        )
        data = json.loads(result["choices"][0]["message"]["content"])
        indexes = data["choices"]
        if (
            set(data) != {"choices"}
            or type(indexes) != list
            or len(indexes) != len(items)
            or any(
                type(i) != int or not 0 <= i < len(x["actions"])
                for i, x in zip(indexes, items)
            )
        ):
            raise ValueError
        tokens = (result.get("usage") or {}).get("total_tokens", "—")
        return indexes, f"Groq · {perf_counter() - start:.1f} с · токенов {tokens}"
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return None, "Без AI · проверьте доступ к модели или формат ответа"


def analyze(raw, overrides, folder=HISTORY):
    dates, _ = parse(raw)
    prev = folder / ((dates[-1] - timedelta(days=1)).isoformat() + ".json")
    earlier = json.loads(prev.read_text(encoding="utf8")) if prev.exists() else None
    history = {x["sku"]: x["streak"] for x in earlier["rows"]} if earlier else None
    rep = report(raw, history, overrides)
    rep["text"] = summary(rep)
    return rep


def save(rep, folder=HISTORY):
    if rep["scenario"]:
        raise ValueError("Сценарий нельзя сохранить как факт.")
    folder.mkdir(exist_ok=True)
    path = folder / (rep["day"] + ".json")
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf8")
    temp.replace(path)


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, kind="application/json", status=200):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        files = {
            "/": ("web/index.html", "text/html"),
            "/ui.js": ("web/ui.js", "text/javascript"),
            "/shop.csv": ("data/shop.csv", "text/csv"),
        }
        if self.path not in files:
            return self.send_error(404)
        path, kind = files[self.path]
        self.reply((ROOT / path).read_bytes(), kind)

    def do_POST(self):
        host = self.headers.get("Host")
        if (
            host != f"127.0.0.1:{self.server.server_port}"
            or self.headers.get("Origin", "http://" + host) != "http://" + host
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 1500000:
                raise ValueError("Слишком большой запрос.")
            body = json.loads(self.rfile.read(size))
            cfg = config()
            if self.path == "/send":
                text = body["text"]
                if not cfg.get("TELEGRAM_CHAT_ID") or not cfg.get("TELEGRAM_BOT_TOKEN"):
                    raise ValueError(
                        "Заполните TELEGRAM_BOT_TOKEN и TELEGRAM_CHAT_ID в .env."
                    )
                if not isinstance(text, str) or not 0 < len(text) <= 4000:
                    raise ValueError("Проверьте длину сообщения.")
                message = telegram(
                    cfg,
                    "sendMessage",
                    {
                        "chat_id": cfg["TELEGRAM_CHAT_ID"],
                        "text": text,
                        "entities": bold_entities(text),
                    },
                )
                return self.reply({
                    "ok": True,
                    "bot": message["from"]["username"],
                    "number": message["message_id"],
                    "verified": message.get("text") == text,
                })
            if self.path not in ("/preview", "/save", "/ai"):
                return self.send_error(404)
            rep = analyze(body["raw"], body.get("changes", {}))
            if self.path == "/ai":
                picks, rep["status"] = choose(rep, cfg)
                rep["text"] = summary(rep, picks)
                for row, i in zip(rep["rows"], picks or []):
                    row["selected"] = i
            rep["entities"] = bold_entities(rep["text"])
            if self.path == "/save":
                save(rep)
            rep["ready"] = bool(
                cfg.get("TELEGRAM_CHAT_ID") and cfg.get("TELEGRAM_BOT_TOKEN")
            )
            self.reply(rep)
        except (ValueError, csv.Error) as e:
            self.reply({"error": str(e)}, status=400)
        except (KeyError, TypeError, AttributeError, OSError, OverflowError):
            self.reply(
                {"error": "Проверьте файл и доступ к папке reports."}, status=400
            )


if __name__ == "__main__":
    if "--chat" in sys.argv:
        try:
            connect()
        except ValueError as e:
            sys.exit(str(e))
    else:
        port = int(os.environ.get("POLKA_PORT", "18371"))
        print(f"http://127.0.0.1:{port}", flush=True)
        HTTPServer(("127.0.0.1", port), Handler).serve_forever()

"""HTTP-интерфейс консольного калькулятора из ЛР № 12 по паттернам."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from journey import Journey, distance
from lab12_mvc import FareModel


ASSETS = Path(__file__).with_name("web")
ROUTES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
}


def quote_form(data):
    trip = Journey(
        meters=distance(data["km"]),
        return_meters=distance(data["back"]),
        passengers=int(data["pax"]),
        bags=int(data["bags"]),
        waiting=int(data["wait"]),
        night=data.get("night") == "on",
    )
    model = FareModel(trip)
    model.choose(data["mode"], data["channel"])
    bill = model.quote()
    return {
        "total": bill.total,
        "items": [[item.label, item.cents] for item in bill.items],
        "comparison": model.comparison(),
    }


class TripHandler(BaseHTTPRequestHandler):
    def reply(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def json_reply(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.reply(status, "application/json; charset=utf-8", body)

    def do_GET(self):
        route = ROUTES.get(self.path)
        if route is None:
            self.json_reply(404, {"error": "Страница не найдена."})
            return
        filename, content_type = route
        self.reply(200, content_type, (ASSETS / filename).read_bytes())

    def do_POST(self):
        if self.path != "/api/calculate":
            self.json_reply(404, {"error": "Маршрут не найден."})
            return
        if self.headers.get_content_type() != "application/json":
            self.json_reply(415, {"error": "Ожидается запрос application/json."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 1 <= length <= 4096:
                raise ValueError
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
                raise ValueError
        except ValueError:
            self.json_reply(400, {"error": "Некорректный JSON или размер запроса."})
            return
        try:
            output = quote_form(data)
        except (KeyError, ValueError, argparse.ArgumentTypeError) as error:
            message = "Заполните все обязательные поля." if isinstance(error, KeyError) else str(error)
            self.json_reply(422, {"error": message})
            return
        self.json_reply(200, output)

    def log_message(self, format, *args):
        pass


def make_server(port):
    return ThreadingHTTPServer(("127.0.0.1", port), TripHandler)


def main():
    parser = argparse.ArgumentParser(description="Калькулятор стоимости поездки")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    with make_server(args.port) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()


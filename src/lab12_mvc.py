import argparse
import shlex
from dataclasses import replace
from typing import Protocol

from journey import BOOKING_FEE, RATES, Bill, Journey, calculate, distance, rub
from journey import trip_from, trip_parser


class FareModel:
    def __init__(self, trip: Journey):
        self.trip = trip
        self.mode = "taxi"
        self.channel = "desk"

    def update_trip(self, **changes):
        trial = replace(self.trip, **changes)
        self.trip = trial

    def choose(self, mode, channel):
        if mode not in RATES or channel not in BOOKING_FEE:
            raise ValueError("Тариф: taxi/shuttle/van, канал: desk/web")
        self.mode, self.channel = mode, channel

    def quote(self):
        return calculate(self.trip, self.mode, self.channel)

    def comparison(self):
        quotes = [(rate.title, calculate(self.trip, mode, self.channel).total)
                  for mode, rate in RATES.items()
                  if self.trip.passengers <= rate.capacity]
        return sorted(quotes, key=lambda item: item[1])


class View(Protocol):
    def info(self, message: str) -> None: ...
    def bill(self, description: str, bill: Bill) -> None: ...
    def ranking(self, quotes: list[tuple[str, int]]) -> None: ...


class ConsoleView:
    def info(self, message):
        print(message)

    def bill(self, description, bill):
        print(bill.receipt(description))

    def ranking(self, quotes):
        self.info("Предложения от меньшей цены к большей")
        for label, amount in quotes:
            self.info(f"  {label} — {rub(amount)}")


class Controller:
    HELP = "show | compare | km ЧИСЛО | pax ЧИСЛО | bags ЧИСЛО | choose ТАРИФ КАНАЛ | quit"

    def __init__(self, model: FareModel, view: View):
        self._model, self._view = model, view

    def handle(self, command):
        try:
            tokens = shlex.split(command)
            if tokens == ["quit"]:
                return False
            if tokens == ["show"]:
                title = f"{self._model.mode}/{self._model.channel}"
                self._view.bill(title, self._model.quote())
            elif tokens == ["compare"]:
                self._view.ranking(self._model.comparison())
            elif len(tokens) == 3 and tokens[0] == "choose":
                self._model.choose(tokens[1], tokens[2])
                self._view.info("Тариф и канал обновлены")
            elif len(tokens) == 2 and tokens[0] in ("km", "pax", "bags"):
                self._change(*tokens)
            else:
                self._view.info(self.HELP)
        except (ValueError, argparse.ArgumentTypeError) as error:
            self._view.info(f"Ошибка ввода: {error}")
        return True

    def _change(self, field, value):
        names = {"km": "meters", "pax": "passengers", "bags": "bags"}
        parsed = distance(value) if field == "km" else int(value)
        self._model.update_trip(**{names[field]: parsed})
        self._view.info("Данные маршрута обновлены")


def main():
    parser = trip_parser("Интерактивный калькулятор MVC")
    parser.add_argument("--interactive", action="store_true")
    args = parser.parse_args()
    try:
        controller = Controller(FareModel(trip_from(args)), ConsoleView())
    except ValueError as error:
        parser.error(str(error))

    if args.interactive:
        print(controller.HELP)
        while True:
            try:
                line = input("> ")
            except EOFError:
                break
            if not controller.handle(line):
                break
    else:
        for line in ("show", "km 19,5", "pax 6", "choose van web",
                     "show", "compare", "bags -1"):
            print(f"> {line}")
            controller.handle(line)


if __name__ == "__main__":
    main()

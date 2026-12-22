from __future__ import annotations

import argparse
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def distance(value: str) -> int:
    """Parse kilometers into whole meters."""
    try:
        km = Decimal(value.replace(",", "."))
        if not km.is_finite() or not 0 <= km <= 500:
            raise ValueError
        meters = int(km * 1000)
        if km != Decimal(meters).scaleb(-3):
            raise ValueError
        return meters
    except (InvalidOperation, ValueError) as error:
        raise argparse.ArgumentTypeError(
            "Расстояние: от 0 до 500 км, до трёх знаков после запятой"
        ) from error


def rub(cents: int) -> str:
    return f"{Decimal(cents) / 100:.2f} руб."


def rounded(amount) -> int:
    return int(Decimal(amount).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


@dataclass(frozen=True)
class Journey:
    meters: int
    passengers: int = 3
    bags: int = 2
    waiting: int = 6
    night: bool = False
    return_meters: int = 0

    def __post_init__(self):
        if not 1 <= self.meters <= 500_000:
            raise ValueError("Основной маршрут: от 1 м до 500 км")
        if not 0 <= self.return_meters <= 500_000:
            raise ValueError("Обратный маршрут: до 500 км")
        if not 1 <= self.passengers <= 18:
            raise ValueError("Допустимо от 1 до 18 пассажиров")
        if not 0 <= self.bags <= 24 or not 0 <= self.waiting <= 180:
            raise ValueError("Багаж: 0–24 места. Ожидание: 0–180 минут.")

    @property
    def total_meters(self):
        return self.meters + self.return_meters


@dataclass(frozen=True)
class Item:
    label: str
    cents: int


@dataclass(frozen=True)
class Bill:
    items: tuple[Item, ...] = ()

    @property
    def total(self):
        return sum(item.cents for item in self.items)

    def add(self, label, cents):
        return Bill(self.items + (Item(label, cents),)) if cents else self

    def discount(self, percent, limit=20_000):
        deduction = min(limit, rounded(Decimal(self.total) * percent / 100))
        return self.add(f"Скидка {percent}%", -deduction)

    def receipt(self, title):
        lines = [title, *(f"  {item.label}: {rub(item.cents)}" for item in self.items)]
        return "\n".join([*lines, f"  Итого: {rub(self.total)}"])


@dataclass(frozen=True)
class Rate:
    title: str
    capacity: int
    start: int
    per_km: int
    per_bag: int
    per_minute: int
    per_passenger: bool = False
    night_percent: int = 20

    def calculate(self, trip: Journey):
        if trip.passengers > self.capacity:
            raise ValueError(f"{self.title}: максимум {self.capacity} пассажиров")
        seats = trip.passengers if self.per_passenger else 1
        start = self.start * seats
        mileage = rounded(Decimal(self.per_km * seats * trip.total_meters) / 1000)
        night = rounded(Decimal(start + mileage) * self.night_percent / 100)
        return (
            Bill().add("Подача / посадка", start)
            .add("Расстояние", mileage)
            .add("Багаж", trip.bags * self.per_bag)
            .add("Ожидание сверх 5 мин", max(0, trip.waiting - 5) * self.per_minute)
            .add("Ночная надбавка", night if trip.night else 0)
        )


RATES = {
    "taxi": Rate("Такси", 4, 12_000, 2_500, 2_000, 700),
    "shuttle": Rate("Шаттл", 18, 4_500, 500, 500, 0, True, 10),
    "van": Rate("Минивэн", 8, 24_000, 3_900, 1_000, 900),
}
BOOKING_FEE = {"desk": 0, "web": 3_000}


def trip_parser(title):
    parser = argparse.ArgumentParser(description=title)
    parser.add_argument("--km", type=distance, default="12.5", help="путь туда")
    parser.add_argument("--back-km", type=distance, default="0")
    parser.add_argument("--pax", type=int, default=3, help="число пассажиров")
    parser.add_argument("--bags", type=int, default=2)
    parser.add_argument("--wait", type=int, default=6, help="ожидание, минут")
    parser.add_argument("--night", action="store_true")
    return parser


def trip_from(args):
    return Journey(args.km, args.pax, args.bags, args.wait, args.night, args.back_km)


def calculate(trip, mode, channel="desk", promo=False):
    bill = RATES[mode].calculate(trip)
    if promo:
        bill = bill.discount(10)
    return bill.add("Сбор за оформление", BOOKING_FEE[channel])

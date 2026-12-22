"""Воспроизводимые проверки для ЛР № 1–4."""

import argparse
import contextlib
import io
import json
import math
import platform
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

from journey import Journey
from lab12_mvc import ConsoleView, Controller, FareModel


ROOT = Path(__file__).resolve().parent


def run_cli(commands, *args):
    return subprocess.run(
        [sys.executable, "-X", "utf8", str(ROOT / "lab12_mvc.py"), "--interactive", *args],
        input="\n".join(commands) + "\n", capture_output=True, encoding="utf-8", timeout=10,
    )


def cli_total(commands, *args):
    run = run_cli(commands, *args)
    amounts = re.findall(r"Итого: ([\d.]+) руб\.", run.stdout)
    return amounts[-1] if run.returncode == 0 and amounts else f"код {run.returncode}"


def rejection(value):
    run = run_cli(["show", "quit"], "--km", value)
    if run.returncode == 2:
        if "Основной маршрут" in run.stderr:
            return "код 2, основной маршрут вне диапазона"
        if "Расстояние: от 0 до 500 км" in run.stderr:
            return "код 2, ошибка расстояния"
    return f"код {run.returncode}, {run.stderr.strip()}"


def too_precise():
    value = "1.23400000000000000000000000001"
    run = run_cli([f"km {value}", "show", "quit"])
    found = "Ошибка ввода: Расстояние" in run.stdout
    totals = re.findall(r"Итого: ([\d.]+) руб\.", run.stdout)
    return [run.returncode, found, totals]


def black_box():
    steps = [
        ("BB-01", "Маршрут 12,5 км по умолчанию, show", "479.50",
         lambda: cli_total(["show", "quit"])),
        ("BB-02", "1 м, без багажа и ожидания, show", "120.03",
         lambda: cli_total(["show", "quit"], "--km", "0.001", "--bags", "0", "--wait", "0")),
        ("BB-03", "500 км туда и 500 км обратно, без доплат, show", "25120.00",
         lambda: cli_total(["show", "quit"], "--km", "500", "--back-km", "500",
                           "--bags", "0", "--wait", "0")),
        ("BB-04", "500,001 км для основного маршрута", "код 2, ошибка расстояния",
         lambda: rejection("500.001")),
        ("BB-05", "0 км для основного маршрута", "код 2, основной маршрут вне диапазона",
         lambda: rejection("0")),
        ("BB-06", "km 1.23400000000000000000000000001 → show",
         [0, True, ["479.50"]], too_precise),
    ]
    return execute(steps)


def cli_summary(commands, args):
    run = run_cli(commands, *args)
    if run.returncode != 0:
        return [f"код {run.returncode}", run.stderr]
    return re.findall(r"Итого: ([\d.]+) руб\.", run.stdout)


def automatic():
    rows = json.loads((ROOT / "cases_auto.json").read_text(encoding="utf-8"))
    return execute([
        (row["id"], row["setup"], row["expected"],
         lambda row=row: cli_summary(row["commands"], row["args"]))
        for row in rows
    ])


def controller_run(commands):
    model = FareModel(Journey(12_500))
    controller = Controller(model, ConsoleView())
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        for command in commands:
            controller.handle(command)
    return model, output.getvalue()


def integration():
    def updated_bill():
        model, output = controller_run(["km 19,5", "pax 6", "choose van web", "show"])
        return [model.trip.meters, model.trip.passengers, model.mode, model.channel,
                "Сбор за оформление: 30.00 руб." in output,
                re.findall(r"Итого: ([\d.]+) руб\.", output)]

    def sorted_quotes():
        model, output = controller_run(["pax 6", "choose van web", "compare"])
        return re.findall(r"  (.+?) — ([\d.]+) руб\.", output)

    def rejected_update():
        model, output = controller_run(["bags 25", "show"])
        return [model.trip.bags, "Ошибка ввода: Багаж" in output,
                re.findall(r"Итого: ([\d.]+) руб\.", output)]

    def capacity():
        model, output = controller_run(["pax 5", "show", "choose shuttle desk", "show"])
        return ["Такси: максимум 4 пассажиров" in output,
                re.findall(r"Итого: ([\d.]+) руб\.", output)]

    return execute([
        ("IN-01", "km 19,5 → pax 6 → choose van web → show",
         [19500, 6, "van", "web", True, ["1059.50"]], updated_bill),
        ("IN-02", "pax 6 → choose van web → compare",
         [("Шаттл", "685.00"), ("Минивэн", "786.50")], sorted_quotes),
        ("IN-03", "bags 25 → show", [2, True, ["479.50"]], rejected_update),
        ("IN-04", "pax 5 → show → choose shuttle desk → show",
         [True, ["547.50"]], capacity),
    ])


def execute(steps):
    checks = []
    for case_id, setup, expected, probe in steps:
        observed = probe()
        checks.append({
            "id": case_id, "setup": setup, "expected": expected,
            "observed": observed, "passed": observed == expected,
        })
    return checks


def performance():
    model = FareModel(Journey(19_500, passengers=6, return_meters=5_000, night=True))
    model.choose("van", "web")

    def operation():
        return model.quote().total, tuple(value for _, value in model.comparison())

    # Сметы рассчитаны независимо. Минивэн: 240 + 955,50 + 20 + 9 + 239,10 + 30.
    # Шаттл: 270 + 735 + 10 + 100,50 + 30.
    expected = (149360, (114550, 149360))
    for _ in range(200):
        if operation() != expected:
            raise RuntimeError("Результат прогрева не совпал с контрольной сметой")
    rows = []
    for run in range(1, 4):
        samples = []
        mismatches = 0
        for _ in range(5000):
            started = time.perf_counter_ns()
            actual = operation()
            samples.append((time.perf_counter_ns() - started) / 1e6)
            mismatches += actual != expected
        ordered = sorted(samples)
        p95 = ordered[math.ceil(0.95 * len(samples)) - 1]
        rows.append({
            "run": run, "count": len(samples), "median_ms": statistics.median(samples),
            "p95_ms": p95, "max_ms": max(samples), "mismatches": mismatches,
            "passed": p95 <= 1.0 and mismatches == 0,
        })
    return {
        "platform": platform.platform(), "python": platform.python_version(),
        "expected": expected, "warmup": 200, "limit_p95_ms": 1.0, "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=int, choices=range(1, 5))
    args = parser.parse_args()
    function = (black_box, automatic, integration, performance)[args.lab - 1]
    result = function()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    rows = result["rows"] if args.lab == 4 else result
    return 0 if all(row["passed"] for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())


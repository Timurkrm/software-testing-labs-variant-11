"""Модульные тесты предметной логики. ЛР № 5."""

import argparse
import unittest

from journey import Bill, Journey, RATES, distance


class TripUnitTests(unittest.TestCase):
    def test_ut_01_distance_accepts_comma(self):
        self.assertEqual(distance("12,345"), 12_345)

    def test_ut_02_distance_rejects_fraction_of_meter(self):
        for value in ("0.0001", "1.23400000000000000000000000001"):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                distance(value)

    def test_ut_03_journey_sums_both_legs(self):
        self.assertEqual(Journey(12_500, return_meters=7_500).total_meters, 20_000)

    def test_ut_04_journey_rejects_invalid_passenger_count(self):
        for count in (0, 19):
            with self.subTest(count=count), self.assertRaisesRegex(ValueError, "пассажиров"):
                Journey(12_500, passengers=count)

    def test_ut_05_bill_add_keeps_original_immutable(self):
        original = Bill().add("Подача", 12_000)
        changed = original.add("Багаж", 4_000)
        self.assertEqual((original.total, changed.total), (12_000, 16_000))

    def test_ut_06_taxi_rounds_half_cent_up(self):
        bill = RATES["taxi"].calculate(Journey(1, bags=0, waiting=5))
        self.assertEqual(bill.total, 12_003)
        self.assertEqual([(i.label, i.cents) for i in bill.items],
                         [("Подача / посадка", 12_000), ("Расстояние", 3)])

    def test_ut_07_taxi_rejects_fifth_passenger(self):
        with self.assertRaisesRegex(ValueError, "максимум 4"):
            RATES["taxi"].calculate(Journey(1000, passengers=5))

    def test_ut_08_shuttle_charges_seats_and_night(self):
        bill = RATES["shuttle"].calculate(Journey(10_000, passengers=2, bags=0, night=True))
        self.assertEqual(bill.total, 20_900)
        self.assertEqual(bill.items[-1].cents, 1900)


if __name__ == "__main__":
    unittest.main(verbosity=2)


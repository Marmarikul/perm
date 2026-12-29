"""Загрузка годовых макроэкономических показателей Пермского края в SQLite."""
import argparse
import csv
import math
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "macro_data.csv"
DB_PATH = ROOT / "vacancies.db"


def load_macro(csv_path, db_path):
    with open(csv_path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, delimiter=";")
        rows = []
        keys = set()
        for row in reader:
            year = int(row["year"])
            value = float(row["value"].replace(",", "."))
            if not math.isfinite(value):
                raise ValueError(f"Недопустимое значение: {row}")
            if not 1990 <= year <= 2100:
                raise ValueError(f"Недопустимый год: {year}")
            key = (row["indicator"], year)
            if key in keys:
                raise ValueError(f"Дублирующаяся строка: {key}")
            keys.add(key)
            rows.append((
                "59", year, row["indicator"], row["name"], value,
                row["unit"], row["status"], row["source"], row["source_url"],
            ))
    if not rows:
        raise ValueError("CSV не содержит данных.")

    with sqlite3.connect(db_path) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS macro_indicators (
                region_code TEXT NOT NULL,
                year INTEGER NOT NULL,
                indicator TEXT NOT NULL,
                name TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT NOT NULL,
                status TEXT NOT NULL,
                source TEXT NOT NULL,
                source_url TEXT NOT NULL,
                PRIMARY KEY (region_code, year, indicator)
            )
        """)
        db.executemany("""
            INSERT OR REPLACE INTO macro_indicators
            (region_code, year, indicator, name, value, unit, status, source, source_url)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, rows)
        db.commit()

        print(f"Загружено строк: {len(rows)}")
        print("Показатели в базе:")
        for name, first, last, count in db.execute("""
            SELECT name, MIN(year), MAX(year), COUNT(*)
            FROM macro_indicators WHERE region_code = '59'
            GROUP BY indicator, name ORDER BY name
        """):
            print(f"{name}: {first}–{last}, наблюдений: {count}")
        print(f"База данных: {db_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=str(CSV_PATH), help="Путь к CSV с данными")
    parser.add_argument("--db", default=str(DB_PATH), help="Путь к базе SQLite")
    args = parser.parse_args()
    load_macro(args.csv, args.db)

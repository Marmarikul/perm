import json
import sqlite3
import time
from urllib.request import urlopen
from urllib.parse import urlencode

# Код региона: Пермский край.
URL = "https://opendata.trudvsem.ru/api/v1/vacancies/region/5900000000000"
LIMIT = 100
PAGES = None
DB_NAME = "vacancies.db"


def collect_vacancies():
    with sqlite3.connect(DB_NAME) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS vacancies (
                id TEXT PRIMARY KEY NOT NULL,
                profession TEXT,
                employer TEXT,
                inn TEXT,
                salary_min INTEGER,
                salary_max INTEGER,
                region TEXT,
                address TEXT,
                date TEXT
            )
        """)

        offset = 0
        total = 0
        seen = set()

        while PAGES is None or offset < PAGES:
            params = urlencode({"offset": offset, "limit": LIMIT})
            with urlopen(f"{URL}?{params}", timeout=60) as response:
                data = json.load(response)

            vacancies = data["results"]["vacancies"]
            if not vacancies:
                break

            new_count = 0
            for item in vacancies:
                v = item["vacancy"]
                company = v.get("company") or {}
                vacancy_id = v.get("id")
                if not vacancy_id or vacancy_id in seen:
                    continue

                db.execute("""
                    INSERT OR REPLACE INTO vacancies
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    vacancy_id,
                    v.get("job-name"),
                    company.get("name"),
                    company.get("inn"),
                    v.get("salary_min"),
                    v.get("salary_max"),
                    (v.get("region") or {}).get("name"),
                    (v.get("addresses") or {}).get("address", [{}])[0].get("location")
                    if (v.get("addresses") or {}).get("address") else None,
                    v.get("creation-date")
                ))
                seen.add(vacancy_id)
                new_count += 1

            db.commit()
            if new_count == 0:
                print("API не вернул новых записей. Сбор остановлен.")
                break

            total += new_count
            print(f"Страница {offset + 1}; сохранено: {total}")
            offset += 1
            time.sleep(1)

        print(f"Готово. Записано вакансий: {total}. База: {DB_NAME}")


if __name__ == "__main__":
    collect_vacancies()


import sqlite3
from pathlib import Path
from statistics import median

DB = Path(__file__).with_name("vacancies.db")

# Условие корректности зарплатного диапазона
SALARY = """
    typeof(salary_min) IN ('integer', 'real')
    AND typeof(salary_max) IN ('integer', 'real')
    AND salary_min > 0 AND salary_max >= salary_min
"""


def analyze_vacancies(db):
    print("\n=== 1. РЫНОК ТРУДА ===")

    # Количество вакансий и работодателей
    total, employers = db.execute("""
        SELECT COUNT(*),
               COUNT(DISTINCT NULLIF(TRIM(inn), ''))
        FROM vacancies
    """).fetchone()

    print("Количество вакансий:", total)
    print("Количество работодателей с ИНН:", employers)

    # Получение зарплат
    salaries = [
        row[0] for row in db.execute(f"""
            SELECT (salary_min + salary_max) / 2.0
            FROM vacancies
            WHERE {SALARY}
        """)
    ]

    print("Вакансий с корректной зарплатой:", len(salaries))

    if total:
        missing = (total - len(salaries)) / total * 100
        print(f"Доля без корректного диапазона: {missing:.1f}%")

    if salaries:
        print(f"Средняя зарплата: {sum(salaries)/len(salaries):.2f} руб.")
        print(f"Медианная зарплата: {median(salaries):.2f} руб.")
        print(f"Минимальная оценка: {min(salaries):.2f} руб.")
        print(f"Максимальная оценка: {max(salaries):.2f} руб.")

    # Наиболее востребованные профессии
    print("\nТОП-10 ПРОФЕССИЙ")

    for name, count in db.execute("""
        SELECT TRIM(profession), COUNT(*) AS n
        FROM vacancies
        WHERE NULLIF(TRIM(profession), '') IS NOT NULL
        GROUP BY TRIM(profession)
        ORDER BY n DESC
        LIMIT 10
    """):
        print(f"{name}: {count}")

    # Наиболее активные работодатели
    print("\nТОП-10 РАБОТОДАТЕЛЕЙ")

    for name, inn, count in db.execute("""
        SELECT MAX(employer), TRIM(inn), COUNT(*) AS n
        FROM vacancies
        WHERE NULLIF(TRIM(inn), '') IS NOT NULL
        GROUP BY TRIM(inn)
        ORDER BY n DESC
        LIMIT 10
    """):
        print(f"{name or 'Без названия'} (ИНН {inn}): {count}")

    # Средняя зарплата по профессиям
    print("\nЗАРПЛАТА ПО ПРОФЕССИЯМ")

    for name, count, value in db.execute(f"""
        SELECT TRIM(profession),
               COUNT(*) AS n,
               AVG((salary_min + salary_max)/2.0)
        FROM vacancies
        WHERE {SALARY}
          AND NULLIF(TRIM(profession), '') IS NOT NULL
        GROUP BY TRIM(profession)
        HAVING COUNT(*) >= 3
        ORDER BY n DESC
        LIMIT 10
    """):
        print(f"{name}: {value:.2f} руб. (n={count})")


def analyze_macro(db):
    print("\n=== 2. МАКРОЭКОНОМИКА ===")

    rows = db.execute("""
        SELECT indicator, name, year, value, unit, status
        FROM macro_indicators
        WHERE region_code = '59'
        ORDER BY indicator, year
    """)

    previous = None

    for code, name, year, value, unit, status in rows:
        change = ""

        # Расчёт изменения относительно предыдущего года
        if (
            previous
            and code == previous[0]
            and year == previous[1] + 1
            and unit == previous[3]
        ):
            old = previous[2]

            if unit == "%":
                change = f"; изменение: {value-old:+.2f} п.п."

            elif old > 0:
                growth = (value / old - 1) * 100
                change = f"; прирост: {growth:+.2f}%"

        if not previous or code != previous[0]:
            print(f"\n{name} ({unit})")

        print(f"{year}: {value:.2f} [{status}]{change}")

        previous = (code, year, value, unit)

    # Расчёт сальдо бюджета
    print("\nСАЛЬДО КОНСОЛИДИРОВАННОГО БЮДЖЕТА")

    for year, value in db.execute("""
        SELECT year,
               SUM(
                   CASE
                       WHEN indicator = 'budget_income'
                       THEN value
                       ELSE -value
                   END
               )
        FROM macro_indicators
        WHERE region_code = '59'
          AND unit = 'млрд рублей'
          AND indicator IN (
              'budget_income', 'budget_expense'
          )
        GROUP BY year
        HAVING COUNT(DISTINCT indicator) = 2
        ORDER BY year
    """):
        print(f"{year}: {value:.2f} млрд руб.")


def compare_wages(db):
    print("\n=== 3. СРАВНЕНИЕ ЗАРПЛАТ ===")

    rows = db.execute(f"""
        SELECT m.year,
               COUNT(*),
               AVG((v.salary_min + v.salary_max)/2.0),
               m.value
        FROM vacancies v
        JOIN macro_indicators m
          ON SUBSTR(v.date, 1, 4) = CAST(m.year AS TEXT)
        WHERE {SALARY}
          AND m.region_code = '59'
          AND m.indicator = 'wage'
          AND m.unit = 'рублей'
        GROUP BY m.year, m.value
        ORDER BY m.year
    """).fetchall()

    if not rows:
        print("Нет данных с совпадающими годами.")

    for year, count, offered, official in rows:
        print(f"{year}:")
        print(f"Вакансии: {offered:.2f} руб. (n={count})")
        print(f"Росстат: {official:.2f} руб.")

    print("Предлагаемая зарплата не равна фактической.")
    print("Вакансии по году создания не образуют полную историческую выборку.")


def main():
    if not DB.exists():
        print("База данных не найдена.")
        return

    with sqlite3.connect(
        DB.resolve().as_uri() + "?mode=ro",
        uri=True
    ) as db:

        tables = {
            r[0] for r in db.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

        if "vacancies" in tables:
            analyze_vacancies(db)
        else:
            print("Нет таблицы vacancies.")

        if "macro_indicators" in tables:
            analyze_macro(db)
        else:
            print("Нет таблицы macro_indicators.")

        if {"vacancies", "macro_indicators"} <= tables:
            compare_wages(db)


if __name__ == "__main__":
    main()

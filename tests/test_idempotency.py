# import os
#
# import pandas as pd
# import psycopg2
# import pytest
# from dotenv import load_dotenv
#
# load_dotenv()
#
# LOCAL_PG_HOST = "localhost"
# LOCAL_PG_PORT = 5433
#
#
# def _local_conn():
#     return psycopg2.connect(
#         host=LOCAL_PG_HOST,
#         port=LOCAL_PG_PORT,
#         database=os.getenv("POSTGRES_DB"),
#         user=os.getenv("POSTGRES_USER"),
#         password=os.getenv("POSTGRES_PASSWORD"),
#     )
#
#
# def _upsert_fact(conn, df: pd.DataFrame, table: str, conflict_keys: list[str]):
#     """Локальный UPSERT, не зависящий от scripts.load.upsert_data.
#
#     Делает то же самое: INSERT ... ON CONFLICT DO UPDATE, но через psycopg2
#     execute_values — без pandas.to_sql и без временной таблицы.
#     """
#     from psycopg2.extras import execute_values
#
#     columns = list(df.columns)
#     cols_sql = ", ".join(columns)
#     conflict_sql = ", ".join(conflict_keys)
#     update_sql = ", ".join(
#         f"{c} = EXCLUDED.{c}" for c in columns if c not in conflict_keys
#     )
#
#     values = [tuple(row) for row in df.itertuples(index=False, name=None)]
#
#     sql = f"""
#         INSERT INTO {table} ({cols_sql})
#         VALUES %s
#         ON CONFLICT ({conflict_sql})
#         DO UPDATE SET {update_sql}
#     """
#
#     with conn.cursor() as cur:
#         execute_values(cur, sql, values)
#     conn.commit()
#
#
# def test_idempotency():
#     """Тест идемпотентности UPSERT (без scripts.load.upsert_data)."""
#     conn = _local_conn()
#     try:
#         with conn.cursor() as cur:
#             cur.execute("DELETE FROM fact_weather WHERE city_id='test_city'")
#         conn.commit()
#
#         df1 = pd.DataFrame([{
#             "city_id": "test_city",
#             "date_id": "20261209",
#             "temperature": 10.0,
#             "humidity": 50,
#             "pressure_mb": 1013.0,
#             "wind_kph": 5.0,
#         }])
#         _upsert_fact(conn, df1, "fact_weather", ["city_id", "date_id"])
#
#         with conn.cursor() as cur:
#             cur.execute("SELECT COUNT(*) FROM fact_weather WHERE city_id='test_city'")
#             count1 = cur.fetchone()[0]
#         assert count1 == 1, f"Ожидалось 1 запись, получено {count1}"
#
#         df2 = pd.DataFrame([{
#             "city_id": "test_city",
#             "date_id": "20261209",
#             "temperature": 15.0,   # изменено
#             "humidity": 50,
#             "pressure_mb": 1013.0,
#             "wind_kph": 5.0,
#         }])
#         _upsert_fact(conn, df2, "fact_weather", ["city_id", "date_id"])
#
#         with conn.cursor() as cur:
#             cur.execute("SELECT COUNT(*) FROM fact_weather WHERE city_id='test_city'")
#             count2 = cur.fetchone()[0]
#             cur.execute("SELECT temperature FROM fact_weather WHERE city_id='test_city'")
#             temp = cur.fetchone()[0]
#
#         assert count2 == 1, f"Создан дубликат! Количество записей: {count2}"
#         assert temp == 15.0, f"UPSERT не обновил значение! Температура: {temp}"
#
#         print("✓ Тест идемпотентности пройден успешно!")
#         print(f"  - Количество записей: {count2} (ожидалось 1)")
#         print(f"  - Температура обновлена: {temp}°C")
#     finally:
#         conn.close()
#
#
# if __name__ == "__main__":
#     test_idempotency()
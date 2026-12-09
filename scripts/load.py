import os

import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()


def get_db_engine():
    user = os.getenv("POSTGRES_USER")
    pwd = os.getenv("POSTGRES_PASSWORD")
    host = "postgres_dwh"
    db = os.getenv("POSTGRES_DB")
    return create_engine(
        f"postgresql+psycopg2://{user}:{pwd}@{host}:5432/{db}",
        pool_pre_ping=True,
        pool_recycle=1800,
    )


def upsert_data(df: pd.DataFrame, table_name: str, conflict_keys):
    if df.empty:
        print(f"No rows for {table_name}, skip")
        return

    if isinstance(conflict_keys, str):
        conflict_keys = [k.strip() for k in conflict_keys.split(",")]

    engine = get_db_engine()
    cols = [c for c in df.columns if c not in conflict_keys]
    update_stmt = ", ".join([f"{c} = EXCLUDED.{c}" for c in cols])
    conflict_clause = ", ".join(conflict_keys)

    temp_table = f"temp_{table_name}"
    df.to_sql(temp_table, engine, if_exists="replace", index=False)

    with engine.begin() as conn:  # SQLAlchemy 1.x/2.x: commit автоматом
        query = text(
            f"""
            INSERT INTO {table_name} ({", ".join(df.columns)})
            SELECT * FROM {temp_table}
            ON CONFLICT ({conflict_clause})
            DO UPDATE SET {update_stmt}
            """
        )
        conn.execute(query)


    print(f"Successfully upserted {len(df)} rows into {table_name}")


def load_task(ti, **kwargs):
    transformed_data = ti.xcom_pull(task_ids="transform_weather")
    if not transformed_data:
        raise ValueError("No data from transform_weather")

    df_fact = pd.DataFrame(transformed_data["fact"])
    df_city = pd.DataFrame(transformed_data["city"])
    df_date = pd.DataFrame(transformed_data["date"])

    # Приводим дату к типу date (если колонка в БД типа date)
    if not df_date.empty:
        df_date["date"] = pd.to_datetime(df_date["date"]).dt.date

    upsert_data(df_city, "dim_city", "city_id")
    upsert_data(df_date, "dim_date", "date_id")
    upsert_data(df_fact, "fact_weather", "city_id, date_id")
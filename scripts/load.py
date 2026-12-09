import pandas as pd
import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()


def get_db_engine():
    user = os.getenv('POSTGRES_USER')
    pwd = os.getenv('POSTGRES_PASSWORD')
    host = 'postgres'  # Имя сервиса в Docker Compose
    db = os.getenv('POSTGRES_DB')
    return create_engine(f"postgresql+psycopg2://{user}:{pwd}@{host}:5432/{db}")


def upsert_data(df: pd.DataFrame, table_name: str, conflict_key: str):
    engine = get_db_engine()

    # Формируем список колонок для обновления (все, кроме ключа конфликта)
    cols = [c for c in df.columns if c != conflict_key]
    update_stmt = ", ".join([f"{c} = EXCLUDED.{c}" for c in cols])

    # Создаем временную таблицу для безопасного UPSERT
    temp_table = f"temp_{table_name}"
    df.to_sql(temp_table, engine, if_exists='replace', index=False)

    with engine.connect() as conn:
        query = text(f"""
            INSERT INTO {table_name} ({', '.join(df.columns)})
            SELECT * FROM {temp_table}
            ON CONFLICT ({conflict_key}) 
            DO UPDATE SET {update_stmt}
        """)
        conn.execute(query)
        conn.execute(text(f"DROP TABLE {temp_table}"))
        conn.commit()
    print(f"Successfully upserted data into {table_name}")


def load_task(ti, **kwargs):
    transformed_data = ti.xcom_pull(task_ids='transform_weather')

    df_fact = pd.DataFrame(transformed_data['fact'])
    df_city = pd.DataFrame(transformed_data['city'])
    df_date = pd.DataFrame(transformed_data['date'])

    # Загрузка справочников (ON CONFLICT DO NOTHING, так как они редко меняются)
    # Для упрощения используем тот же upsert, но можно оптимизировать
    upsert_data(df_city, 'dim_city', 'city_id')
    upsert_data(df_date, 'dim_date', 'date_id')

    # Загрузка фактов (ON CONFLICT DO UPDATE)
    upsert_data(df_fact, 'fact_weather', 'city_id, date_id')
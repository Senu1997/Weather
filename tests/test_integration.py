import pytest
import psycopg2
from scripts.extract import fetch_historical_weather
from scripts.transform import transform_weather_data
from scripts.load import load_task


@pytest.mark.integration
def test_full_etl_cycle_for_one_city():
    """
    Интеграционный тест: Extract -> Transform -> Load для одного города.
    Требует запущенных контейнеров (docker-compose up -d).
    """
    # 1. Extract
    raw_df = fetch_historical_weather(city='Samara')

    # 2. Transform
    clean_df = transform_weather_data(raw_df)

    # 3. Load
    rows_loaded = load_task(clean_df, table_name='weather_fact')
    assert rows_loaded > 0, "Данные не были загружены в БД"

    # 4. Проверка в БД
    conn = psycopg2.connect(
        dbname="weather_dwh", user="user", password="pass", host="localhost"
    )
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM weather_fact WHERE city = 'Samara';")
    count_in_db = cur.fetchone()[0]
    conn.close()

    assert count_in_db >= rows_loaded
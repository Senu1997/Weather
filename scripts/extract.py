import os
import json
import time
from datetime import datetime, timedelta

import boto3
import requests
from tenacity import (
    retry,
    wait_exponential,
    stop_after_attempt,
    retry_if_exception_type,
)
from dotenv import load_dotenv

load_dotenv()


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(requests.exceptions.HTTPError),
)
def fetch_historical_weather(city: str, api_key: str, date_str: str) -> dict:
    """Историческая погода для города на конкретную дату (YYYY-MM-DD)."""
    url = (
        f"http://api.weatherapi.com/v1/history.json?key={api_key}&q={city}&dt={date_str}"
    )
    response = requests.get(url, timeout=10)

    if response.status_code == 429:
        raise requests.exceptions.HTTPError("API Rate limit exceeded (429)")
    response.raise_for_status()
    return response.json()


def save_to_datalake(data: list, city: str, execution_date: str) -> str:
    """Сохраняет список ответов API (по дням) в MinIO/S3."""
    s3 = boto3.client(
        "s3",
        endpoint_url=os.getenv("S3_ENDPOINT"),
        aws_access_key_id=os.getenv("S3_ACCESS_KEY"),
        aws_secret_access_key=os.getenv("S3_SECRET_KEY"),
    )
    # путь: raw/weather/<execution_date>/<city>.json
    path = f"raw/weather/{execution_date}/{city}.json"
    s3.put_object(
        Bucket=os.getenv("S3_BUCKET"),
        Key=path,
        Body=json.dumps(data, ensure_ascii=False),
    )
    print(f"Data saved to S3: {path}")
    return path


def extract_task(cities: list, execution_date: str, **kwargs) -> dict:
    """
    Для каждого города собирает данные за 7 дней (сегодня и 6 дней назад)
    и сохраняет в S3 одним JSON-файлом на город.
    Возвращает словарь {city: s3_path} для передачи в XCom.
    """
    api_key = os.getenv("WEATHER_API_KEY")
    if not api_key:
        raise ValueError("WEATHER_API_KEY is not set")

    today = datetime.now()
    # 7 дат: сегодня, вчера, ..., 6 дней назад
    dates_to_fetch = [
        (today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)
    ]

    result_paths = {}

    for city in cities:
        all_data = []
        for date_str in dates_to_fetch:
            print(f"Fetching {city} for {date_str}...")
            # Пауза для соблюдения лимитов бесплатного тарифа
            time.sleep(1.5)
            data = fetch_historical_weather(city, api_key, date_str)
            all_data.append(data)

        path = save_to_datalake(all_data, city, execution_date)
        result_paths[city] = path

    return result_paths
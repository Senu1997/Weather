import requests
import boto3
import json
import os
import time
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from dotenv import load_dotenv

load_dotenv()


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(requests.exceptions.HTTPError)
)
def fetch_weather_data(city: str, api_key: str) -> dict:
    url = f"http://api.weatherapi.com/v1/current.json?key={api_key}&q={city}&aqi=no"
    response = requests.get(url, timeout=10)

    if response.status_code == 429:
        raise requests.exceptions.HTTPError("API Rate limit exceeded (429)")
    response.raise_for_status()
    return response.json()


def save_to_datalake(data: dict, city: str, execution_date: str):
    s3 = boto3.client(
        's3',
        endpoint_url=os.getenv('S3_ENDPOINT'),
        aws_access_key_id=os.getenv('S3_ACCESS_KEY'),
        aws_secret_access_key=os.getenv('S3_SECRET_KEY')
    )

    # Партиционирование: raw/weather/YYYY/MM/DD/city.json
    path = f"raw/weather/{execution_date}/{city}.json"

    s3.put_object(
        Bucket=os.getenv('S3_BUCKET'),
        Key=path,
        Body=json.dumps(data, ensure_ascii=False)
    )
    print(f"Data saved to S3: {path}")


def extract_task(city: str, execution_date: str, **kwargs):
    api_key = os.getenv('WEATHER_API_KEY')

    # Throttling: пауза 1.5 секунды между запросами для соблюдения лимитов бесплатного тарифа
    time.sleep(1.5)

    data = fetch_weather_data(city, api_key)
    save_to_datalake(data, city, execution_date)

    # Передаем путь в XCom для следующей задачи
    return f"raw/weather/{execution_date}/{city}.json"
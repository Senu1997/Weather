import pandas as pd
import json
import boto3
import os
from dotenv import load_dotenv

load_dotenv()


def read_from_datalake(s3_key: str) -> dict:
    s3 = boto3.client(
        's3',
        endpoint_url=os.getenv('S3_ENDPOINT'),
        aws_access_key_id=os.getenv('S3_ACCESS_KEY'),
        aws_secret_access_key=os.getenv('S3_SECRET_KEY')
    )
    response = s3.get_object(Bucket=os.getenv('S3_BUCKET'), Key=s3_key)
    return json.loads(response['Body'].read().decode('utf-8'))


def transform_weather_data(s3_key: str, **kwargs) -> dict:
    data = read_from_datalake(s3_key)

    # Извлечение данных из структуры WeatherAPI
    location = data.get('location', {})
    current = data.get('current', {})

    # Парсинг времени (формат WeatherAPI: "2023-10-01 15:30")
    last_updated_str = current.get('last_updated', '')
    dt = pd.to_datetime(last_updated_str)
    date_id = dt.strftime('%Y%m%d%H')

    city_id = location.get('name', 'Unknown').replace(' ', '_').lower()

    # Формирование DataFrame для таблицы фактов
    df_fact = pd.DataFrame([{
        'city_id': city_id,
        'date_id': date_id,
        'temperature': float(current.get('temp_c', 0.0)),  # Уже в Цельсиях!
        'humidity': int(current.get('humidity', 0)),
        'pressure_mb': float(current.get('pressure_mb', 0.0)),
        'wind_kph': float(current.get('wind_kph', 0.0))
    }])

    # Формирование DataFrame для справочника городов
    df_city = pd.DataFrame([{
        'city_id': city_id,
        'name': location.get('name', 'Unknown'),
        'country': location.get('country', 'Unknown'),
        'lat': float(location.get('lat', 0.0)),
        'lon': float(location.get('lon', 0.0))
    }])

    # Формирование DataFrame для справочника дат
    df_date = pd.DataFrame([{
        'date_id': date_id,
        'date': dt,
        'year': dt.year,
        'month': dt.month,
        'day': dt.day,
        'hour': dt.hour
    }])

    # Возвращаем словари для передачи через XCom (DataFrame напрямую в XCom передавать нельзя)
    return {
        'fact': df_fact.to_dict(orient='records'),
        'city': df_city.to_dict(orient='records'),
        'date': df_date.to_dict(orient='records')
    }
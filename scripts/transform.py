import os
import json

import boto3
import pandas as pd
from dotenv import load_dotenv

load_dotenv()


def read_from_datalake(s3_key: str):
    s3 = boto3.client(
        "s3",
        endpoint_url=os.getenv("S3_ENDPOINT"),
        aws_access_key_id=os.getenv("S3_ACCESS_KEY"),
        aws_secret_access_key=os.getenv("S3_SECRET_KEY"),
    )
    response = s3.get_object(Bucket=os.getenv("S3_BUCKET"), Key=s3_key)
    return json.loads(response["Body"].read().decode("utf-8"))


def transform_weather_data(ti, **kwargs) -> dict:
    # 1. Достаём словарь {city: s3_path} из XCom extract_weather
    paths = ti.xcom_pull(task_ids="extract_weather")
    if not paths:
        raise ValueError("No paths from extract_weather")

    all_fact, all_city, all_date = [], [], []

    # 2. Проходимся по каждому городу
    for city, s3_key in paths.items():
        raw_list = read_from_datalake(s3_key)
        if isinstance(raw_list, dict):
            raw_list = [raw_list]

        for day_data in raw_list:
            location = day_data.get("location", {})
            forecastday = day_data.get("forecast", {}).get("forecastday", [])
            if not forecastday:
                continue

            day = forecastday[0]
            dt = pd.to_datetime(day.get("date"))
            date_id = dt.strftime("%Y%m%d")
            city_id = location.get("name", "Unknown").replace(" ", "_").lower()

            day_summary = day.get("day", {})
            all_fact.append({
                "city_id": city_id,
                "date_id": date_id,
                "temperature": float(day_summary.get("avgtemp_c", 0.0)),
                "humidity": int(day_summary.get("avghumidity", 0)),
                "pressure_mb": float(day.get("hour", [{}])[0].get("pressure_mb", 1013.0)) if day.get("hour") else 1013.0,
                "wind_kph": float(day_summary.get("maxwind_kph", 0.0)),
            })
            all_city.append({
                "city_id": city_id,
                "name": location.get("name", "Unknown"),
                "country": location.get("country", "Unknown"),
                "lat": float(location.get("lat", 0.0)),
                "lon": float(location.get("lon", 0.0)),
            })
            all_date.append({
                "date_id": date_id,
                "date": dt.isoformat(),
                "year": dt.year,
                "month": dt.month,
                "day": dt.day,
                "hour": 0,
            })

    # 3. Убираем дубли в справочниках
    df_city = pd.DataFrame(all_city).drop_duplicates(subset=["city_id"])
    df_date = pd.DataFrame(all_date).drop_duplicates(subset=["date_id"])
    df_fact = pd.DataFrame(all_fact)

    return {
        "fact": df_fact.to_dict(orient="records"),
        "city": df_city.to_dict(orient="records"),
        "date": df_date.to_dict(orient="records"),
    }
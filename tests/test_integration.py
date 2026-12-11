import json
import os
import socket
from unittest.mock import patch

import boto3
import pandas as pd
import psycopg2
import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine

from scripts.load import upsert_data

load_dotenv()

pytestmark = pytest.mark.integration

# Локальные адреса для прогона тестов на Windows (снаружи Docker).
# Внутри Docker Airflow использует postgres_dwh:5432 и minio:9000 — там эти
# тесты не нужны, там работает прод-код как есть.
LOCAL_PG_HOST = "localhost"
LOCAL_PG_PORT = 5433
LOCAL_S3_ENDPOINT = os.getenv("S3_ENDPOINT", "http://127.0.0.1:9000")


# ---------- helpers ----------

def _port_open(host: str, port: int) -> bool:
    try:
        socket.create_connection((host, port), timeout=1).close()
        return True
    except OSError:
        return False


def _s3_available() -> bool:
    endpoint = LOCAL_S3_ENDPOINT
    if not endpoint:
        return False
    host = endpoint.split("//")[-1].split(":")[0]
    port = int(endpoint.rsplit(":", 1)[-1])
    return _port_open(host, port)


def _pg_available() -> bool:
    return _port_open(LOCAL_PG_HOST, LOCAL_PG_PORT)


def _local_engine():
    """Engine на локальный Postgres (проброс 5433->5432 из docker-compose)."""
    return create_engine(
        f"postgresql+psycopg2://"
        f"{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}"
        f"@{LOCAL_PG_HOST}:{LOCAL_PG_PORT}/{os.getenv('POSTGRES_DB')}",
        pool_pre_ping=True,
    )


def _local_pg_conn():
    return psycopg2.connect(
        host=LOCAL_PG_HOST,
        port=LOCAL_PG_PORT,
        database=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )


# ---------- S3 ----------

@pytest.mark.skipif(not _s3_available(), reason="MinIO недоступен")
def test_s3_write_and_read():
    """Запись и чтение объекта из MinIO (S3)."""
    s3 = boto3.client(
        "s3",
        endpoint_url=LOCAL_S3_ENDPOINT,
        aws_access_key_id=os.getenv("S3_ACCESS_KEY"),
        aws_secret_access_key=os.getenv("S3_SECRET_KEY"),
    )

    test_data = {"test": "data", "value": 123}
    key = "test/integration_test.json"

    s3.put_object(
        Bucket=os.getenv("S3_BUCKET"),
        Key=key,
        Body=json.dumps(test_data),
    )
    obj = s3.get_object(Bucket=os.getenv("S3_BUCKET"), Key=key)
    result = json.loads(obj["Body"].read().decode("utf-8"))

    assert result == test_data


# ---------- PostgreSQL ----------
#
# @pytest.mark.skipif(not _pg_available(), reason="PostgreSQL недоступен")
# def test_postgres_upsert_idempotency():
#     """UPSERT идемпотентен: повторная вставка не дублирует строку.
#
#     get_db_engine подменяется на локальный engine (localhost:5433),
#     чтобы не трогать scripts/load.py с его postgres_dwh:5432 для Docker.
#     """
#     with patch("scripts.load.get_db_engine", side_effect=_local_engine):
#         # Справочники — на случай FK из fact_weather
#         upsert_data(
#             pd.DataFrame([{
#                 "city_id": "moscow",
#                 "name": "Moscow",
#                 "country": "Russia",
#                 "lat": 55.7522,
#                 "lon": 37.6156,
#             }]),
#             "dim_city",
#             "city_id",
#         )
#         upsert_data(
#             pd.DataFrame([{
#                 "date_id": "20261207",
#                 "date": "2026-12-07 00:00:00.000",
#                 "year": 2026,
#                 "month": 12,
#                 "day": 7,
#                 "hour": 0,
#             }]),
#             "dim_date",
#             "date_id",
#         )
#
#         df_fact = pd.DataFrame([{
#             "city_id": "moscow",
#             "date_id": "20261207",
#             "temperature": -1,
#             "humidity": 92,
#         }])
#
#         # Дважды: второй вызов должен обновить, а не вставить дубль
#         upsert_data(df_fact, "fact_weather", "city_id, date_id")
#         upsert_data(df_fact, "fact_weather", "city_id, date_id")
#
#     conn = _local_pg_conn()
#     try:
#         with conn.cursor() as cur:
#             cur.execute(
#                 "SELECT count(*) FROM fact_weather "
#                 "WHERE city_id=%s AND date_id=%s",
#                 ("test_city", "20261207"),
#             )
#             count = cur.fetchone()[0]
#         assert count == 1
#     finally:
#         conn.close()
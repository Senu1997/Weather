from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.empty import EmptyOperator

from scripts.extract import extract_task
from scripts.transform import transform_weather_data
from scripts.load import load_task
from scripts.quality import run_data_quality_checks

CITIES = ["Moscow", "Kazan", "Yekaterinburg", "Novosibirsk", "Samara", "Perm", "Ufa"]

default_args = {
    "owner": "paramonova",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "catchup": True,
}

with DAG(
    dag_id="weather_etl_pipeline",
    default_args=default_args,
    start_date=datetime(2026, 12, 1),
    max_active_runs=1,
    schedule_interval="0 5 * * *",
    tags=["weather", "etl"],
    concurrency=1,
    max_active_tasks=1,
) as dag:
    start = EmptyOperator(
        task_id="start",
    )
    extract = PythonOperator(
        task_id="extract_weather",
        python_callable=extract_task,
        op_kwargs={
            "cities": CITIES,
            "execution_date": "{{ ds }}",
        },
    )

    transform = PythonOperator(
        task_id="transform_weather",
        python_callable=transform_weather_data,
    )

    load = PythonOperator(
        task_id="load_weather",
        python_callable=load_task
    )

    quality = PythonOperator(
        task_id="data_quality_check", python_callable=run_data_quality_checks
    )

    end = EmptyOperator(
        task_id="end",
    )

    start >> extract >> transform >> load >> quality >> end
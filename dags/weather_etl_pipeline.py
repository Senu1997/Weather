from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta
import sys
import os

from scripts.extract import extract_task
from scripts.transform import transform_weather_data
from scripts.load import load_task
from scripts.quality import run_data_quality_checks

default_args = {
    'owner': 'paramonova',
    'depends_on_past': False,
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
}

with DAG(
        dag_id='weather_etl_pipeline',
        default_args=default_args,
        schedule_interval='@hourly',  # Запуск каждый час
        start_date=datetime(2026, 1, 1),
        catchup=False,
        tags=['weather', 'etl', 'coursework']
) as dag:
    cities = os.getenv('CITIES_IDS', 'Moscow').split(',')

    extract_tasks = []

    for city in cities:
        # Задача извлечения для каждого города
        t_extract = PythonOperator(
            task_id=f'extract_weather_{city.strip()}',
            python_callable=extract_task,
            op_kwargs={
                'city': city.strip(),
                'execution_date': '{{ ds }}'  # YYYY-MM-DD
            }
        )
        extract_tasks.append(t_extract)

    # Задача трансформации (ожидает завершения всех извлечений)
    t_transform = PythonOperator(
        task_id='transform_weather',
        python_callable=transform_weather_data,
        op_kwargs={'s3_key': f"raw/weather/{{{{ ds }}}}/{cities[0].strip()}.json"}
        # Берем путь первого города как пример, в реальном проекте лучше агрегировать
    )

    # Задача загрузки
    t_load = PythonOperator(
        task_id='load_weather',
        python_callable=load_task
    )

    # Задача проверки качества
    t_quality = PythonOperator(
        task_id='data_quality_check',
        python_callable=run_data_quality_checks
    )

    # Настройка зависимостей
    extract_tasks >> t_transform >> t_load >> t_quality
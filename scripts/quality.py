import great_expectations as gx
import pandas as pd
import os
from dotenv import load_dotenv

load_dotenv()


def run_data_quality_checks(ti, **kwargs):
    transformed_data = ti.xcom_pull(task_ids='transform_weather')
    df_fact = pd.DataFrame(transformed_data['fact'])

    # Инициализация контекста Great Expectations (в памяти для простоты coursework)
    context = gx.get_context()

    # Создаем DataSource из Pandas DataFrame
    datasource = context.sources.add_or_update_pandas("weather_pandas_datasource")
    data_asset = datasource.add_dataframe_asset(name="fact_weather_df")
    batch_request = data_asset.build_batch_request(dataframe=df_fact)

    # Создаем набор ожиданий
    expectation_suite = context.add_or_update_expectation_suite("weather_facts_suite")

    # Ожидание 1: Температура в физически возможных пределах (-90 до 60 °C)
    expectation_suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeBetween(
            column="temperature", min_value=-90.0, max_value=60.0
        )
    )

    # Ожидание 2: Влажность от 0 до 100%
    expectation_suite.add_expectation(
        gx.expectations.ExpectColumnValuesToBeBetween(
            column="humidity", min_value=0, max_value=100
        )
    )

    # Ожидание 3: Отсутствие пропусков в ключевых полях
    expectation_suite.add_expectation(
        gx.expectations.ExpectColumnValuesToNotBeNull(column="city_id")
    )

    # Запуск валидации
    validator = context.get_validator(
        batch_request=batch_request,
        expectation_suite_name="weather_facts_suite"
    )
    results = validator.validate()

    if not results["success"]:
        raise ValueError("Data Quality Check Failed! Аномальные значения в данных.")

    print("Data Quality Check Passed Successfully!")
    return True
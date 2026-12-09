import pandas as pd
import great_expectations as gx
import great_expectations.expectations as gxe
from dotenv import load_dotenv

load_dotenv()


def run_data_quality_checks(ti, **kwargs):
    """
    Задача проверки качества данных.
    Данные берутся из XCom задачи transform_weather.
    Airflow автоматически подставляет ti (TaskInstance) в аргументы,
    если он объявлен в сигнатуре.
    """
    # 1. Достаём данные из XCom предыдущей задачи
    transformed_data = ti.xcom_pull(task_ids='transform_weather')

    if transformed_data is None:
        raise ValueError("No data found in XCom from transform_weather")

    # 2. Собираем DataFrame из фактов (там temperature, humidity, pressure_mb, wind_kph)
    df = pd.DataFrame(transformed_data['fact'])

    if df.empty:
        raise ValueError("fact DataFrame is empty — nothing to validate")

    print(f"Validating DataFrame with {len(df)} rows and columns: {list(df.columns)}")

    # 3. Получаем ephemeral-контекст GX (без файлового проекта)
    context = gx.get_context()

    # 4. Создаём batch из DataFrame через pandas_default (GX 1.x)
    batch = context.data_sources.pandas_default.read_dataframe(
        df,
        asset_name="weather_pandas_datasource"
    )

    # 5. Определяем ожидания
    expectations = [
        gxe.ExpectColumnToExist(column="city_id"),
        gxe.ExpectColumnToExist(column="date_id"),
        gxe.ExpectColumnToExist(column="temperature"),
        gxe.ExpectColumnValuesToNotBeNull(column="city_id"),
        gxe.ExpectColumnValuesToNotBeNull(column="date_id"),
        gxe.ExpectColumnValuesToNotBeNull(column="temperature"),
        gxe.ExpectColumnValuesToBeBetween(
            column="humidity", min_value=0, max_value=100
        ),
    ]

    # 6. Валидируем каждое ожидание
    all_passed = True
    for exp in expectations:
        result = batch.validate(exp)
        status = "PASS" if result.success else "FAIL"
        print(f"[{status}] {exp.__class__.__name__}")
        if not result.success:
            all_passed = False
            # Печатаем детали провала, чтобы было видно в логах
            print(result.describe())

    if not all_passed:
        raise ValueError("Data quality checks failed — see log for details")

    print("All data quality checks passed")
    return "All checks passed"
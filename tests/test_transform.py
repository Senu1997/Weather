from unittest.mock import MagicMock, patch
import pandas as pd

from scripts.transform import transform_weather_data


@patch("scripts.transform.read_from_datalake")
def test_transform_weather_data_structure(mock_read):
    """Проверка структуры выходных DataFrame"""

    # JSON в формате исторических данных WeatherAPI
    mock_json = {
        "location": {"name": "Samara", "country": "Russia", "lat": 53.2, "lon": 50.15},
        "forecast": {
            "forecastday": [
                {
                    "date": "2026-12-04",
                    "day": {
                        "avgtemp_c": 12.5,
                        "avghumidity": 70,
                        "maxwind_kph": 15.2,
                    },
                    "hour": [{"pressure_mb": 1013.0}],
                }
            ]
        },
    }
    # read_from_datalake возвращает список "дней" (функция поддерживает и dict, и list)
    mock_read.return_value = [mock_json]

    # Мок TaskInstance: XCom = {city: s3_key}
    ti = MagicMock()
    ti.xcom_pull.return_value = {"Samara": "weather/samara/2026-12-04.json"}

    # Выполнение
    result = transform_weather_data(ti)

    # Проверка наличия всех трёх наборов
    assert "fact" in result
    assert "city" in result
    assert "date" in result

    # Проверка структуры fact
    df_fact = pd.DataFrame(result["fact"])
    assert "temperature" in df_fact.columns
    assert df_fact["temperature"].iloc[0] == 12.5
    assert df_fact["humidity"].iloc[0] == 70

    # Дополнительно: справочники
    df_city = pd.DataFrame(result["city"])
    df_date = pd.DataFrame(result["date"])
    assert df_city["city_id"].iloc[0] == "samara"
    assert df_date["date_id"].iloc[0] == "20261204"

    # xcom_pull вызван с правильным task_id
    ti.xcom_pull.assert_called_once_with(task_ids="extract_weather")
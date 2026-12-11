import os

import pytest
from unittest.mock import patch, MagicMock
from dotenv import load_dotenv
from scripts.extract import fetch_historical_weather

load_dotenv()
test_api_key = os.getenv("WEATHER_API_KEY")

@patch('scripts.extract.requests.get')
def test_fetch_weather_data_success(mock_get):
    """Тест успешного получения данных от API"""
    # Подготовка мок-ответа
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "location": {"name": "Moscow"},
        "current": {"temp_c": 15.5, "humidity": 65}
    }
    mock_get.return_value = mock_response

    # Выполнение тестируемой функции
    result = fetch_historical_weather("Moscow", "test_api_key", "2026-12-04")

    # Проверка результата
    assert result["location"]["name"] == "Moscow"
    assert result["current"]["temp_c"] == 15.5
    mock_get.assert_called_once()


@patch('scripts.extract.requests.get')
def test_fetch_weather_data_rate_limit(mock_get):
    """Тест обработки ошибки 429 (Too Many Requests)"""
    mock_response = MagicMock()
    mock_response.status_code = 429
    mock_get.return_value = mock_response

    # Ожидаем, что функция выбросит исключение
    with pytest.raises(Exception):
        fetch_historical_weather("Moscow", "test_api_key", "2026-12-04")
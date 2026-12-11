import os
import time
from unittest.mock import MagicMock, patch

import pytest
import requests
import tenacity
from dotenv import load_dotenv

from scripts.extract import fetch_historical_weather

load_dotenv()
test_api_key = os.getenv("WEATHER_API_KEY")

def test_exponential_backoff():
    """Тест механизма exponential backoff при недоступности API.

    tenacity по умолчанию оборачивает последнее исключение в RetryError
    (reraise=False), поэтому наружу летит RetryError, а HTTPError лежит
    внутри как __cause__.
    """
    with patch("scripts.extract.requests.get") as mock_get:
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError(
            "Server Error"
        )
        mock_get.return_value = mock_response

        with pytest.raises(tenacity.RetryError) as exc_info:
            fetch_historical_weather("Moscow", "test_api_key", "2026-12-09")

        # исходная причина — HTTPError
        assert isinstance(exc_info.value.__cause__, requests.exceptions.HTTPError)

        # ровно 3 попытки (stop_after_attempt(3))
        assert mock_get.call_count == 3

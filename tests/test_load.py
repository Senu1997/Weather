import pytest
import pandas as pd
from unittest.mock import patch, MagicMock, call
from sqlalchemy import text
from scripts.load import upsert_data, load_task, get_db_engine


class TestGetDbEngine:
    """Тесты функции создания подключения к БД"""

    @patch('scripts.load.os.getenv')
    def test_get_db_engine_connection_string(self, mock_getenv):
        """Проверка корректности формирования строки подключения"""
        # Настройка моков для переменных окружения
        mock_getenv.side_effect = lambda key: {
            'POSTGRES_USER': 'test_user',
            'POSTGRES_PASSWORD': 'test_pass',
            'POSTGRES_DB': 'test_db'
        }.get(key)

        engine = get_db_engine()

        # Проверка, что движок создан с правильными параметрами
        assert engine is not None
        assert 'postgresql+psycopg2' in str(engine.url)
        assert 'test_user' in str(engine.url)
        assert 'test_db' in str(engine.url)


class TestUpsertData:
    """Тесты функции UPSERT"""

    @patch('scripts.load.get_db_engine')
    def test_upsert_empty_dataframe(self, mock_get_engine):
        """Тест обработки пустого DataFrame"""
        df = pd.DataFrame()
        mock_engine = MagicMock()
        mock_get_engine.return_value = mock_engine

        # Функция должна вернуть None для пустого DataFrame
        result = upsert_data(df, 'test_table', 'id')

        assert result is None
        # Метод to_sql не должен вызываться
        mock_engine.connect.assert_not_called()

    @patch('scripts.load.get_db_engine')
    def test_upsert_single_conflict_key(self, mock_get_engine):
        df = pd.DataFrame([{
            'city_id': 'moscow',
            'name': 'Moscow',
            'country': 'Russia',
        }])

        mock_engine = MagicMock()
        mock_conn = MagicMock()
        # ВАЖНО: код использует engine.begin(), а не engine.connect()
        mock_engine.begin.return_value.__enter__.return_value = mock_conn
        mock_get_engine.return_value = mock_engine

        with patch.object(pd.DataFrame, 'to_sql') as mock_to_sql:
            upsert_data(df, 'dim_city', 'city_id')

            # to_sql пишет в table_name (по текущему коду — без префикса temp_)
            mock_to_sql.assert_called_once()
            assert mock_to_sql.call_args[0][0] == 'temp_dim_city'

            # execute вызван на conn из engine.begin()
            assert mock_conn.execute.called
            sql = str(mock_conn.execute.call_args[0][0])
            assert 'ON CONFLICT (city_id)' in sql
            assert 'name = EXCLUDED.name' in sql
            assert 'country = EXCLUDED.country' in sql

    @patch('scripts.load.get_db_engine')
    def test_upsert_multiple_conflict_keys(self, mock_get_engine):
        df = pd.DataFrame([{
            'city_id': 'moscow', 'date_id': '20261209',
            'temperature': 15.5, 'humidity': 65,
        }])

        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_engine.begin.return_value.__enter__.return_value = mock_conn
        mock_get_engine.return_value = mock_engine

        with patch.object(pd.DataFrame, 'to_sql'):
            upsert_data(df, 'fact_weather', 'city_id, date_id')

        assert mock_conn.execute.called
        sql = str(mock_conn.execute.call_args[0][0])
        assert 'ON CONFLICT (city_id, date_id)' in sql
        assert 'temperature = EXCLUDED.temperature' in sql
        assert 'humidity = EXCLUDED.humidity' in sql

    @patch('scripts.load.get_db_engine')
    def test_upsert_conflict_keys_as_list(self, mock_get_engine):
        """Тест UPSERT когда conflict_keys передан как список"""
        df = pd.DataFrame([{
            'city_id': 'moscow',
            'date_id': '20261209',
            'temperature': 15.5,
        }])

        mock_engine = MagicMock()
        mock_conn = MagicMock()
        mock_engine.begin.return_value.__enter__.return_value = mock_conn
        mock_get_engine.return_value = mock_engine

        with patch.object(pd.DataFrame, 'to_sql'):
            upsert_data(df, 'fact_weather', ['city_id', 'date_id'])

        assert mock_conn.execute.called
        sql = str(mock_conn.execute.call_args[0][0])
        assert 'ON CONFLICT (city_id, date_id)' in sql
        assert 'temperature = EXCLUDED.temperature' in sql

class TestLoadTask:
    """Тесты основной задачи загрузки"""

    def test_load_task_no_data_from_xcom(self):
        """Тест обработки отсутствия данных из XCom"""
        # Мок TaskInstance
        ti = MagicMock()
        ti.xcom_pull.return_value = None

        # Ожидаем ValueError
        with pytest.raises(ValueError, match="No data from transform_weather"):
            load_task(ti)

    @patch('scripts.load.upsert_data')
    def test_load_task_successful_execution(self, mock_upsert):
        """Тест успешного выполнения задачи загрузки"""
        # Подготовка тестовых данных из XCom
        mock_xcom_data = {
            'fact': [{
                'city_id': 'moscow',
                'date_id': '20261209',
                'temperature': 15.5,
                'humidity': 65,
                'pressure_mb': 1013.0,
                'wind_kph': 10.5
            }],
            'city': [{
                'city_id': 'moscow',
                'name': 'Moscow',
                'country': 'Russia',
                'lat': 55.75,
                'lon': 37.62
            }],
            'date': [{
                'date_id': '20261209',
                'date': '2026-12-09',
                'year': 2026,
                'month': 12,
                'day': 9,
                'hour': 15
            }]
        }

        ti = MagicMock()
        ti.xcom_pull.return_value = mock_xcom_data

        # Выполнение задачи

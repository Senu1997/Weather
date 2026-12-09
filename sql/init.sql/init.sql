--docker compose exec postgres_dwh psql -U postgres -d postgres
-- Таблица измерений: Город
CREATE TABLE IF NOT EXISTS dim_city (
    city_id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(100),
    country VARCHAR(100),
    lat FLOAT,
    lon FLOAT
);

-- Таблица измерений: Дата и время
CREATE TABLE IF NOT EXISTS dim_date (
    date_id VARCHAR(20) PRIMARY KEY,
    date TIMESTAMP,
    year INT,
    month INT,
    day INT,
    hour INT
);

-- Таблица фактов: Погода
CREATE TABLE IF NOT EXISTS fact_weather (
    fact_id SERIAL PRIMARY KEY,
    city_id VARCHAR(50) REFERENCES dim_city(city_id),
    date_id VARCHAR(20) REFERENCES dim_date(date_id),
    temperature FLOAT,
    humidity INT,
    pressure_mb FLOAT,
    wind_kph FLOAT,
    UNIQUE (city_id, date_id)
);

-- Индексы для ускорения аналитических запросов
CREATE INDEX IF NOT EXISTS idx_fact_weather_city ON fact_weather(city_id);
CREATE INDEX IF NOT EXISTS idx_fact_weather_date ON fact_weather(date_id);
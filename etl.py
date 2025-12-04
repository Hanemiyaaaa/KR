import os
import csv
import time
import psycopg2
from psycopg2.extras import execute_values
import pandas as pd
from datetime import datetime
import traceback

# --------------- CONFIG ---------------
CSV_DIR = r"C:/datasets"
DB = {
    'host': 'localhost',
    'port': 5432,
    'user': '',
    'password': '',
    'dbname': 'kursa4'
}
SCHEMA = 'transport_dwh'
# --------------------------------------

def get_conn():
    conn = psycopg2.connect(
        host='localhost',
        port=5432,
        dbname='kursa4',
        user='',
        password='',
        options='-c client_encoding=UTF8'
    )
    conn.autocommit = False
    return conn

def create_schema_and_tables(conn):
    cur = conn.cursor()
    # Создание схемы
    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA};")
    cur.execute(f"SET search_path TO {SCHEMA};")
    # DDL (определение таблиц)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS dim_time (
      time_id        INT PRIMARY KEY,
      date           DATE,
      day            SMALLINT,
      month          SMALLINT,
      year           SMALLINT,
      day_of_week    SMALLINT,
      hour           SMALLINT,
      week_of_year   SMALLINT
    );
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS dim_driver (
      driver_id        INT PRIMARY KEY,
      name             VARCHAR(200),
      license_category VARCHAR(5),
      hire_date        DATE,
      birth_date       DATE,
      experience       SMALLINT,
      other_info       TEXT
    );
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS dim_vehicle (
      vehicle_id          INT PRIMARY KEY,
      type                VARCHAR(50),
      capacity            INT,
      model               VARCHAR(100),
      registration_number VARCHAR(50),
      other_specs         TEXT
    );
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS dim_client (
      client_id    INT PRIMARY KEY,
      client_name  VARCHAR(200),
      region       VARCHAR(100),
      client_type  VARCHAR(50),
      contact_info VARCHAR(100)
    );
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS dim_route (
      route_id           INT PRIMARY KEY,
      start_location     VARCHAR(150),
      end_location       VARCHAR(150),
      planned_distance_km INT,
      region             VARCHAR(100),
      route_name         VARCHAR(100)
    );
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS fact_trips (
      trip_id        INT PRIMARY KEY,
      vehicle_id     INT,
      driver_id      INT,
      route_id       INT,
      client_id      INT,
      start_time_id  INT,
      end_time_id    INT,
      distance_km    INT CHECK (distance_km >= 0),
      fuel_consumed  NUMERIC(8,2) CHECK (fuel_consumed >= 0),
      cargo_weight   INT,
      status         VARCHAR(20),
      cost           NUMERIC(12,2),
      income         NUMERIC(12,2),
      delay_minutes  INT,
      cargo_type     VARCHAR(50)
    );
    """)

    # --- Внешние ключи для fact_trips ---
    cur.execute(f"""
    ALTER TABLE {SCHEMA}.fact_trips
        ADD CONSTRAINT fk_fact_vehicle
            FOREIGN KEY (vehicle_id)
            REFERENCES {SCHEMA}.dim_vehicle(vehicle_id)
            ON UPDATE CASCADE ON DELETE RESTRICT,
        ADD CONSTRAINT fk_fact_driver
            FOREIGN KEY (driver_id)
            REFERENCES {SCHEMA}.dim_driver(driver_id)
            ON UPDATE CASCADE ON DELETE RESTRICT,
        ADD CONSTRAINT fk_fact_route
            FOREIGN KEY (route_id)
            REFERENCES {SCHEMA}.dim_route(route_id)
            ON UPDATE CASCADE ON DELETE RESTRICT,
        ADD CONSTRAINT fk_fact_client
            FOREIGN KEY (client_id)
            REFERENCES {SCHEMA}.dim_client(client_id)
            ON UPDATE CASCADE ON DELETE RESTRICT,
        ADD CONSTRAINT fk_fact_start_time
            FOREIGN KEY (start_time_id)
            REFERENCES {SCHEMA}.dim_time(time_id)
            ON UPDATE CASCADE ON DELETE RESTRICT,
        ADD CONSTRAINT fk_fact_end_time
            FOREIGN KEY (end_time_id)
            REFERENCES {SCHEMA}.dim_time(time_id)
            ON UPDATE CASCADE ON DELETE RESTRICT;
    """)

    # индексы для быстрого поиска
    cur.execute("CREATE INDEX IF NOT EXISTS idx_fact_start_time ON fact_trips(start_time_id);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_fact_driver ON fact_trips(driver_id);")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_fact_route ON fact_trips(route_id);")
    # таблица аудита ETL
    cur.execute("""
    CREATE TABLE IF NOT EXISTS audit_etl (
      run_id SERIAL PRIMARY KEY,
      started_at TIMESTAMP,
      finished_at TIMESTAMP,
      status VARCHAR(20),
      rows_loaded INT,
      errors TEXT
    );
    """)
    conn.commit()
    cur.close()

def load_csv_to_df(path):
    # использование pandas для чтения csv
    return pd.read_csv(path)

def upsert_dim_table(conn, df: pd.DataFrame, table_name: str, pk_col: str):
    # простой upsert с использованием INSERT ... ON CONFLICT
    cols = list(df.columns)
    cols_list = ','.join(cols)
    values_template = '(' + ','.join(['%s'] * len(cols)) + ')'
    placeholders = ','.join(['%s']*len(cols))
    # строим запрос
    update_expr = ','.join([f"{c}=EXCLUDED.{c}" for c in cols if c != pk_col])
    query = f"""
    INSERT INTO {SCHEMA}.{table_name} ({cols_list})
    VALUES %s
    ON CONFLICT ({pk_col}) DO UPDATE SET {update_expr};
    """
    data = [tuple(x) for x in df[cols].values.tolist()]
    cur = conn.cursor()
    execute_values(cur, query, data, template=None, page_size=100)
    conn.commit()
    cur.close()

def insert_fact_trips(conn, df: pd.DataFrame):
    # простой insert, пропуск дубликатов by ON CONFLICT DO NOTHING
    cols = list(df.columns)
    cols_list = ','.join(cols)
    query = f"""
    INSERT INTO {SCHEMA}.fact_trips ({cols_list}) VALUES %s
    ON CONFLICT (trip_id) DO UPDATE SET
    vehicle_id = EXCLUDED.vehicle_id,
    driver_id = EXCLUDED.driver_id,
    route_id = EXCLUDED.route_id,
    client_id = EXCLUDED.client_id,
    start_time_id = EXCLUDED.start_time_id,
    end_time_id = EXCLUDED.end_time_id,
    distance_km = EXCLUDED.distance_km,
    fuel_consumed = EXCLUDED.fuel_consumed,
    cargo_weight = EXCLUDED.cargo_weight,
    status = EXCLUDED.status,
    cost = EXCLUDED.cost,
    income = EXCLUDED.income,
    delay_minutes = EXCLUDED.delay_minutes,
    cargo_type = EXCLUDED.cargo_type;
    """
    data = [tuple(x) for x in df[cols].values.tolist()]
    cur = conn.cursor()
    execute_values(cur, query, data, page_size=100)
    conn.commit()
    cur.close()

def validate_and_transform(df_facts: pd.DataFrame, df_time: pd.DataFrame):
    df = df_facts.copy()
    dq_errors = []

    # --- 1. Проверка обязательных колонок на NaN ---
    required_cols = ['trip_id', 'vehicle_id', 'driver_id', 'route_id', 'client_id', 'distance_km', 'fuel_consumed']
    for col in required_cols:
        n_missing = df[col].isna().sum()
        if n_missing > 0:
            dq_errors.append(f"{n_missing} пропущенных значений в колонке {col}")
            df = df[df[col].notna()]

    # --- 2. Дубликаты по trip_id ---
    dup_ids = df[df.duplicated(subset=['trip_id'], keep=False)]['trip_id'].tolist()
    if dup_ids:
        dq_errors.append(f"Дубликаты trip_id: {dup_ids}")
        df = df.drop_duplicates(subset=['trip_id'], keep='first')

    # --- 3. Приведение типов ---
    df['distance_km'] = df['distance_km'].astype(int)
    df['fuel_consumed'] = df['fuel_consumed'].astype(float)
    df['delay_minutes'] = df['delay_minutes'].fillna(0).astype(int)

    # --- 4. Отрицательные значения ---
    neg_distance = (df['distance_km'] < 0).sum()
    neg_fuel = (df['fuel_consumed'] < 0).sum()
    if neg_distance > 0:
        dq_errors.append(f"{neg_distance} записей с отрицательным distance_km")
        df = df[df['distance_km'] >= 0]
    if neg_fuel > 0:
        dq_errors.append(f"{neg_fuel} записей с отрицательным fuel_consumed")
        df = df[df['fuel_consumed'] >= 0]

    # --- 5. Проверка time_id ---
    valid_time_ids = set(df_time['time_id'])
    invalid_start = (~df['start_time_id'].isin(valid_time_ids)).sum()
    invalid_end = (~df['end_time_id'].isin(valid_time_ids)).sum()
    if invalid_start > 0:
        dq_errors.append(f"{invalid_start} записей с некорректным start_time_id")
        df = df[df['start_time_id'].isin(valid_time_ids)]
    if invalid_end > 0:
        dq_errors.append(f"{invalid_end} записей с некорректным end_time_id")
        df = df[df['end_time_id'].isin(valid_time_ids)]

    # --- 6. Исправление end_time_id < start_time_id ---
    df.loc[df['end_time_id'] < df['start_time_id'], 'end_time_id'] = df.loc[df['end_time_id'] < df['start_time_id'], 'start_time_id']

    # --- 7. Derived metric (для внутреннего использования) ---
    df['fuel_per_100km'] = (df['fuel_consumed'] / df['distance_km'].replace({0:1})) * 100

    return df.drop(columns=['fuel_per_100km'], errors='ignore'), dq_errors


def register_audit(conn, started_at, finished_at, status, rows_loaded, errors=None):
    cur = conn.cursor()
    cur.execute(f"""
      INSERT INTO {SCHEMA}.audit_etl (started_at, finished_at, status, rows_loaded, errors)
      VALUES (%s,%s,%s,%s,%s);
    """, (started_at, finished_at, status, rows_loaded, errors))
    conn.commit()
    cur.close()

def run_etl():
    started = datetime.now()
    conn = None
    rows_loaded = 0
    status = 'SUCCESS'
    errors = None
    try:
        conn = get_conn()
        create_schema_and_tables(conn)

        # --- Чтение CSV ---
        dim_time = pd.read_csv(os.path.join(CSV_DIR, 'dim_time.csv'))
        dim_driver = pd.read_csv(os.path.join(CSV_DIR, 'dim_driver.csv'))
        dim_vehicle = pd.read_csv(os.path.join(CSV_DIR, 'dim_vehicle.csv'))
        dim_client = pd.read_csv(os.path.join(CSV_DIR, 'dim_client.csv'))
        dim_route = pd.read_csv(os.path.join(CSV_DIR, 'dim_route.csv'))
        fact_trips = pd.read_csv(os.path.join(CSV_DIR, 'fact_trips.csv'))

        # --- Валидация и трансформация ---
        fact_trips, dq_errors = validate_and_transform(fact_trips, dim_time)
        if dq_errors:
            errors = "\n".join(dq_errors)
            status = 'WARNING'

        # --- Upsert измерений ---
        upsert_dim_table(conn, dim_time, 'dim_time', 'time_id')
        upsert_dim_table(conn, dim_driver, 'dim_driver', 'driver_id')
        upsert_dim_table(conn, dim_vehicle, 'dim_vehicle', 'vehicle_id')
        upsert_dim_table(conn, dim_client, 'dim_client', 'client_id')
        upsert_dim_table(conn, dim_route, 'dim_route', 'route_id')

        # --- Вставка фактов ---
        insert_fact_trips(conn, fact_trips)
        rows_loaded = fact_trips.shape[0]

        # --- Создание и обновление витрин ---
        cur = conn.cursor()
        cur.execute(f"""
        CREATE MATERIALIZED VIEW IF NOT EXISTS {SCHEMA}.mv_driver_kpi AS
        SELECT d.driver_id, d.name, COUNT(f.trip_id) AS trips_count,
               SUM(f.distance_km) AS total_distance,
               SUM(f.fuel_consumed) AS total_fuel,
               ROUND(AVG(f.fuel_consumed::numeric / NULLIF(f.distance_km,0)),4) AS avg_fuel_per_km,
               ROUND(SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END)::numeric / COUNT(*)*100,2) AS completed_pct
        FROM fact_trips f
        JOIN dim_driver d ON f.driver_id = d.driver_id
        GROUP BY d.driver_id, d.name;

        CREATE MATERIALIZED VIEW IF NOT EXISTS {SCHEMA}.mv_route_kpi AS
        SELECT r.route_id, r.route_name, COUNT(f.trip_id) AS trips_count,
               SUM(f.distance_km) AS total_distance,
               AVG(f.delay_minutes) AS avg_delay_minutes,
               SUM(f.income - f.cost) AS total_profit
        FROM fact_trips f
        JOIN dim_route r ON f.route_id = r.route_id
        GROUP BY r.route_id, r.route_name;

        CREATE MATERIALIZED VIEW IF NOT EXISTS {SCHEMA}.mv_fuel_month AS
        SELECT t.year, t.month, SUM(f.fuel_consumed) AS fuel_liters
        FROM fact_trips f
        JOIN dim_time t ON f.start_time_id = t.time_id
        GROUP BY t.year, t.month
        ORDER BY t.year, t.month;
        """)
        conn.commit()

        # --- REFRESH витрин ---
        for mv in ['mv_driver_kpi','mv_route_kpi','mv_fuel_month']:
            cur.execute(f"REFRESH MATERIALIZED VIEW {SCHEMA}.{mv};")
        conn.commit()
        cur.close()

    except Exception as e:
        status = 'FAILED'
        errors = traceback.format_exc()
        if conn:
            conn.rollback()
        print("ETL ERROR:", errors)
    finally:
        finished = datetime.now()
        if conn:
            register_audit(conn, started, finished, status, rows_loaded, errors)
            conn.close()



if __name__ == "__main__":
    run_etl()

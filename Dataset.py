import pandas as pd
import numpy as np
from faker import Faker
import random

fake = Faker('ru_RU')

# -------------------------
# Генерация dim_time
# -------------------------
def generate_dim_time(start_year=2023, end_year=2025):
    date_range = pd.date_range(start=f'{start_year}-01-01', end=f'{end_year}-12-31', freq='H')
    dim_time = pd.DataFrame({
        'time_id': range(1, len(date_range)+1),
        'date': date_range.date,
        'day': date_range.day,
        'month': date_range.month,
        'year': date_range.year,
        'day_of_week': date_range.dayofweek + 1,  # 1 = Monday
        'hour': date_range.hour,
        'week_of_year': date_range.isocalendar().week
    })
    return dim_time

# -------------------------
# Генерация dim_driver
# -------------------------
def generate_dim_driver(num_drivers=50):
    categories = ['B', 'C', 'D', 'E']
    dim_driver = pd.DataFrame({
        'driver_id': range(1, num_drivers+1),
        'name': [fake.name() for _ in range(num_drivers)],
        'license_category': [random.choice(categories) for _ in range(num_drivers)],
        'hire_date': [fake.date_between(start_date='-10y', end_date='today') for _ in range(num_drivers)],
        'birth_date': [fake.date_of_birth(minimum_age=25, maximum_age=60) for _ in range(num_drivers)],
        'experience': [random.randint(1, 35) for _ in range(num_drivers)],
        'other_info': ['-' for _ in range(num_drivers)]
    })
    return dim_driver

# -------------------------
# Генерация dim_vehicle
# -------------------------
def generate_dim_vehicle(num_vehicles=30):
    vehicle_types = ['Truck', 'Van', 'MiniVan', 'Bus']
    models = ['GAZelle', 'Mercedes Sprinter', 'KAMAZ', 'Volvo', 'MAN', 'Ford Transit']
    dim_vehicle = pd.DataFrame({
        'vehicle_id': range(1, num_vehicles+1),
        'type': [random.choice(vehicle_types) for _ in range(num_vehicles)],
        'capacity': [random.randint(500, 20000) for _ in range(num_vehicles)],  # kg
        'model': [random.choice(models) for _ in range(num_vehicles)],
        'registration_number': [fake.license_plate() for _ in range(num_vehicles)],
        'other_specs': ['-' for _ in range(num_vehicles)]
    })
    return dim_vehicle

# -------------------------
# Генерация dim_client
# -------------------------
def generate_dim_client(num_clients=20):
    client_types = ['Individual', 'Company']
    dim_client = pd.DataFrame({
        'client_id': range(1, num_clients+1),
        'client_name': [fake.company() if random.random() < 0.7 else fake.name() for _ in range(num_clients)],
        'region': [fake.city() for _ in range(num_clients)],
        'client_type': [random.choice(client_types) for _ in range(num_clients)],
        'contact_info': [fake.phone_number() for _ in range(num_clients)]
    })
    return dim_client

# -------------------------
# Генерация dim_route
# -------------------------
def generate_dim_route(num_routes=50):
    cities = [fake.city() for _ in range(50)]
    dim_route = pd.DataFrame({
        'route_id': range(1, num_routes+1),
        'start_location': [random.choice(cities) for _ in range(num_routes)],
        'end_location': [random.choice(cities) for _ in range(num_routes)],
        'planned_distance_km': [random.randint(10, 1000) for _ in range(num_routes)],
        'region': [fake.region() for _ in range(num_routes)],
        'route_name': [f'Route_{i}' for i in range(1, num_routes+1)]
    })
    return dim_route

# -------------------------
# Генерация fact_trips
# -------------------------
def generate_fact_trips(num_trips=500, dim_time=None, dim_driver=None, dim_vehicle=None, dim_route=None, dim_client=None):
    status_choices = ['Completed', 'Cancelled', 'Delayed']
    fact_trips = pd.DataFrame({
        'trip_id': range(1, num_trips+1),
        'vehicle_id': [random.choice(dim_vehicle['vehicle_id']) for _ in range(num_trips)],
        'driver_id': [random.choice(dim_driver['driver_id']) for _ in range(num_trips)],
        'route_id': [random.choice(dim_route['route_id']) for _ in range(num_trips)],
        'client_id': [random.choice(dim_client['client_id']) for _ in range(num_trips)],
        'start_time_id': [random.choice(dim_time['time_id']) for _ in range(num_trips)],
        'end_time_id': [random.choice(dim_time['time_id']) for _ in range(num_trips)],
        'distance_km': [random.randint(10, 1000) for _ in range(num_trips)],
        'fuel_consumed': [round(random.uniform(5, 50), 2) for _ in range(num_trips)],
        'cargo_weight': [random.randint(100, 20000) for _ in range(num_trips)],
        'status': [random.choice(status_choices) for _ in range(num_trips)],
        'cost': [round(random.uniform(1000, 100000), 2) for _ in range(num_trips)],
        'income': [round(random.uniform(1500, 120000), 2) for _ in range(num_trips)],
        'delay_minutes': [random.randint(0, 180) for _ in range(num_trips)],
        'cargo_type': [random.choice(['Food', 'Electronics', 'Clothes', 'Furniture']) for _ in range(num_trips)]
    })
    return fact_trips

# -------------------------
# Генерация всех таблиц
# -------------------------
dim_time = generate_dim_time()
dim_driver = generate_dim_driver()
dim_vehicle = generate_dim_vehicle()
dim_client = generate_dim_client()
dim_route = generate_dim_route()
fact_trips = generate_fact_trips(
    dim_time=dim_time,
    dim_driver=dim_driver,
    dim_vehicle=dim_vehicle,
    dim_route=dim_route,
    dim_client=dim_client
)

# -------------------------
# Сохраняем в CSV
# -------------------------
dim_time.to_csv('dim_time.csv', index=False)
dim_driver.to_csv('dim_driver.csv', index=False)
dim_vehicle.to_csv('dim_vehicle.csv', index=False)
dim_client.to_csv('dim_client.csv', index=False)
dim_route.to_csv('dim_route.csv', index=False)
fact_trips.to_csv('fact_trips.csv', index=False)

print("Датасет успешно сгенерирован и сохранён в CSV")

import os
import math
from datetime import datetime, timedelta
import random
import json
from app import app, db
from models import Location, Route, Schedule

CITY_COORDS = {
    "DEL": (28.6139, 77.2090), "BOM": (19.0760, 72.8777),
    "BLR": (12.9716, 77.5946), "MAA": (13.0827, 80.2707),
    "CCU": (22.5726, 88.3639), "HYD": (17.3850, 78.4867),
    "PNQ": (18.5204, 73.8567), "AMD": (23.0225, 72.5714),
    "GOI": (15.2993, 74.1240), "COK": (9.9312, 76.2673),
    "JAI": (26.9124, 75.7873), "LKO": (26.8467, 80.9462),
}

city_names = {
    "DEL": "New Delhi", "BOM": "Mumbai", "BLR": "Bangalore", 
    "MAA": "Chennai", "CCU": "Kolkata", "HYD": "Hyderabad",
    "PNQ": "Pune", "AMD": "Ahmedabad", "GOI": "Goa",
    "COK": "Kochi", "JAI": "Jaipur", "LKO": "Lucknow"
}

def calc_dist(c1, c2):
    lat1, lon1 = CITY_COORDS[c1]
    lat2, lon2 = CITY_COORDS[c2]
    R = 6371
    dlat = math.radians(lat2-lat1)
    dlon = math.radians(lon2-lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return int(R * c)

with app.app_context():
    print("Clearing old inventory data...")
    Schedule.query.delete()
    Route.query.delete()
    Location.query.delete()
    db.session.commit()

    print("Creating locations...")
    locations = {}
    for code, name in city_names.items():
        l = Location(city_name=name, code=code)
        db.session.add(l)
        locations[code] = l
    db.session.commit()

    print("Creating routes...")
    routes = []
    codes = list(city_names.keys())
    for i in range(len(codes)):
        for j in range(len(codes)):
            if i != j:
                origin = codes[i]
                dest = codes[j]
                dist = calc_dist(origin, dest)
                
                # flights and trains for all pairs
                route_f = Route(origin_id=locations[origin].id, destination_id=locations[dest].id, mode='flight', distance_km=dist)
                db.session.add(route_f)
                routes.append(route_f)
                
                route_t = Route(origin_id=locations[origin].id, destination_id=locations[dest].id, mode='train', distance_km=int(dist*1.2))
                db.session.add(route_t)
                routes.append(route_t)
                
                # buses only for realistic driving distances (< 1500km)
                if dist < 1500:
                    route_b = Route(origin_id=locations[origin].id, destination_id=locations[dest].id, mode='bus', distance_km=int(dist*1.1))
                    db.session.add(route_b)
                    routes.append(route_b)

    db.session.commit()

    print("Generating schedules for the next 30 days...")
    start_date = datetime.now()
    
    fleet = {
        "flight": {"identifiers": ["Airbus A320", "Boeing 737", "Vistara A321", "IndiGo A320neo"], "speed_kmh": 800, "price_per_km": 4.5, "seats": 60}, 
        "bus": {"identifiers": ["Volvo B11R Sleeper", "Scania Semi-Sleeper", "Mercedes Benz Coach", "Ashok Leyland AC"], "speed_kmh": 60, "price_per_km": 1.5, "seats": 36}, 
        "train": {"identifiers": ["Rajdhani Express", "Shatabdi Express", "Vande Bharat", "Duronto Express"], "speed_kmh": 90, "price_per_km": 2.0, "seats": 120},
    }

    def generate_random_bookings(mode, total_seats):
        if mode == 'flight':
            all_seats = [f"{row}{seat}" for row in range(1, 11) for seat in ['A', 'B', 'C', 'D', 'E', 'F']]
        elif mode == 'bus':
            all_seats = [f"{berth}{num}" for num in range(1, 19) for berth in ['L', 'U']]
        else: # train
            all_seats = [f"S{num}" for num in range(1, total_seats + 1)]
            
        num_booked = int(total_seats * random.uniform(0.1, 0.7)) # up to 70% full
        booked_seats = random.sample(all_seats, num_booked)
        return json.dumps(booked_seats)

    schedules = []
    
    for day_offset in range(30): 
        current_date = start_date + timedelta(days=day_offset)
        
        for route in routes:
            mode_settings = fleet[route.mode]
            
            # Flights might have 1-3 flights a day, trains/buses 1-2
            num_schedules = random.randint(1, 3) if route.mode == 'flight' else random.randint(1, 2)
            
            for _ in range(num_schedules):
                dep_hour = random.randint(5, 22)
                dep_minute = random.choice([0, 15, 30, 45])
                dep_time = current_date.replace(hour=dep_hour, minute=dep_minute, second=0, microsecond=0)
                
                hours_taken = route.distance_km / mode_settings["speed_kmh"]
                hours_taken *= random.uniform(1.0, 1.1)
                
                duration = timedelta(hours=hours_taken)
                arr_time = dep_time + duration
                
                base_price = route.distance_km * mode_settings["price_per_km"]
                base_price *= random.uniform(0.8, 1.2)
                
                vehicle_id = random.choice(mode_settings["identifiers"])
                
                schedule = Schedule(
                    route_id=route.id,
                    departure_time=dep_time,
                    arrival_time=arr_time,
                    base_price=round(base_price, 0),
                    vehicle_identifier=vehicle_id,
                    total_seats=mode_settings["seats"],
                    booked_seats=generate_random_bookings(route.mode, mode_settings["seats"])
                )
                schedules.append(schedule)
                
        # Batch insert to DB for performance
        if day_offset % 5 == 0 and day_offset > 0:
            db.session.bulk_save_objects(schedules)
            db.session.commit()
            print(f"Committed batch up to day {day_offset}")
            schedules = []

    if schedules:
        db.session.bulk_save_objects(schedules)
        db.session.commit()
            
    print("Successfully generated extensive inventory across 12 major cities!")

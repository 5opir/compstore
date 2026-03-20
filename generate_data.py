# generate_data.py
# Run this script locally: python generate_data.py
# It will populate the database with sample users, products, and 500 interactions

from sqlmodel import SQLModel, Session, create_engine, select
from models.users import User
from models.processor import Processor
from models.motherboard import Motherboard
from models.graphics_card import GraphicsCard
from models.computer import Computer
from models.interaction import UserInteraction
from datetime import datetime, timedelta
import random
import json

# Database connection
engine = create_engine("sqlite:///compstore.db", echo=True)

# Create tables if not exist
SQLModel.metadata.create_all(engine)

# Sample data generators
def generate_users(num_users=10):
    users = []
    for i in range(1, num_users + 1):
        users.append({
            "email": f"user{i}@example.com",
            "username": f"user{i}",
            "full_name": f"User {i}",
            "password": "password",
            "is_active": True,
            "is_admin": False if i > 1 else True
        })
    return users

def generate_processors(num=20):
    brands = ["AMD", "Intel"]
    sockets = ["AM4", "LGA1200", "AM5", "LGA1700"]
    processors = []
    for i in range(1, num + 1):
        processors.append({
            "name": f"Processor {i}",
            "brand": random.choice(brands),
            "socket": random.choice(sockets),
            "cores": random.randint(4, 16),
            "threads": random.randint(8, 32),
            "base_clock": round(random.uniform(3.0, 4.5), 1),
            "boost_clock": round(random.uniform(4.0, 5.5), 1),
            "cache": random.randint(16, 64),
            "tdp": random.randint(65, 125),
            "price": round(random.uniform(100, 500), 2),
            "in_stock": True,
            "stock_quantity": random.randint(1, 50),
            "specifications": json.dumps({"architecture": random.choice(["Zen", "Core"])}),
            "image_url": f"https://example.com/processor{i}.jpg"
        })
    return processors

def generate_motherboards(num=20):
    brands = ["ASUS", "Gigabyte", "MSI"]
    chipsets = ["B450", "Z490", "B550", "Z590"]
    sockets = ["AM4", "LGA1200", "AM5", "LGA1700"]
    form_factors = ["ATX", "Micro ATX", "Mini ITX"]
    motherboards = []
    for i in range(1, num + 1):
        motherboards.append({
            "name": f"Motherboard {i}",
            "brand": random.choice(brands),
            "chipset": random.choice(chipsets),
            "socket": random.choice(sockets),
            "form_factor": random.choice(form_factors),
            "memory_slots": random.choice([2, 4]),
            "max_memory": random.choice([64, 128, 256]),
            "price": round(random.uniform(80, 300), 2),
            "in_stock": True,
            "stock_quantity": random.randint(1, 50),
            "specifications": json.dumps({"pcie": "4.0"}),
            "image_url": f"https://example.com/motherboard{i}.jpg"
        })
    return motherboards

def generate_graphics_cards(num=20):
    brands = ["NVIDIA", "AMD"]
    memory_types = ["GDDR6", "GDDR6X"]
    graphics_cards = []
    for i in range(1, num + 1):
        graphics_cards.append({
            "name": f"Graphics Card {i}",
            "brand": random.choice(brands),
            "memory_size": random.choice([4, 6, 8, 12, 16]),
            "memory_type": random.choice(memory_types),
            "core_clock": random.randint(1200, 1800),
            "boost_clock": random.randint(1500, 2000),
            "power_consumption": random.randint(150, 350),
            "length": round(random.uniform(200, 300), 1),
            "price": round(random.uniform(200, 1000), 2),
            "in_stock": True,
            "stock_quantity": random.randint(1, 50),
            "specifications": json.dumps({"ray_tracing": random.choice([True, False])}),
            "image_url": f"https://example.com/gpu{i}.jpg"
        })
    return graphics_cards

def generate_computers(processors, motherboards, graphics_cards, num=20):
    computers = []
    for i in range(1, num + 1):
        computers.append({
            "name": f"Computer {i}",
            "description": f"High performance computer {i}",
            "motherboard_id": random.choice(motherboards) if motherboards else 1,
            "processor_id": random.choice(processors) if processors else 1,
            "graphics_card_id": random.choice(graphics_cards) if graphics_cards else 1,
            "ram_size": random.choice([8, 16, 32, 64]),
            "storage_size": random.choice([256, 512, 1024, 2048]),
            "power_supply": random.randint(500, 1000),
            "case": random.choice(["Mid Tower", "Full Tower"]),
            "price": round(random.uniform(500, 2000), 2),
            "in_stock": True,
            "stock_quantity": random.randint(1, 50),
            "specifications": json.dumps({"os": "Windows"}),
            "image_url": f"https://example.com/computer{i}.jpg"
        })
    return computers

def generate_interactions(num_interactions=500, user_ids=[], item_types=['processor', 'motherboard', 'graphics_card', 'computer'], item_ids_dict={}):
    interaction_types = ['view', 'add_to_cart', 'purchase']
    interactions = []
    start_date = datetime.now() - timedelta(days=365)
    for _ in range(num_interactions):
        user_id = random.choice(user_ids)
        item_type = random.choice(item_types)
        item_ids = item_ids_dict.get(item_type, [1])
        item_id = random.choice(item_ids)
        inter_type = random.choice(interaction_types)
        timestamp = start_date + timedelta(days=random.randint(0, 365))
        interactions.append({
            "user_id": user_id,
            "item_type": item_type,
            "item_id": item_id,
            "interaction_type": inter_type,
            "timestamp": timestamp
        })
    return interactions

with Session(engine) as session:
    # Clear existing data if needed (optional)
    # session.exec(User.__table__.delete())
    # session.exec(Processor.__table__.delete())
    # ... similarly for others
    # session.commit()

    # Generate and insert users
    users_data = generate_users(10)
    user_ids = []
    for u in users_data:
        db_user = User(**u)
        session.add(db_user)
        session.commit()
        session.refresh(db_user)
        user_ids.append(db_user.id)

    # Generate and insert processors
    processors_data = generate_processors(20)
    processor_ids = []
    for p in processors_data:
        db_proc = Processor(**p)
        session.add(db_proc)
        session.commit()
        session.refresh(db_proc)
        processor_ids.append(db_proc.id)

    # Generate and insert motherboards
    motherboards_data = generate_motherboards(20)
    motherboard_ids = []
    for m in motherboards_data:
        db_mb = Motherboard(**m)
        session.add(db_mb)
        session.commit()
        session.refresh(db_mb)
        motherboard_ids.append(db_mb.id)

    # Generate and insert graphics cards
    graphics_cards_data = generate_graphics_cards(20)
    graphics_card_ids = []
    for g in graphics_cards_data:
        db_gc = GraphicsCard(**g)
        session.add(db_gc)
        session.commit()
        session.refresh(db_gc)
        graphics_card_ids.append(db_gc.id)

    # Generate and insert computers
    computers_data = generate_computers(processor_ids, motherboard_ids, graphics_card_ids, num=20)
    computer_ids = []
    for c in computers_data:
        db_comp = Computer(**c)
        session.add(db_comp)
        session.commit()
        session.refresh(db_comp)
        computer_ids.append(db_comp.id)

    # Generate interactions
    item_ids_dict = {
        'processor': processor_ids,
        'motherboard': motherboard_ids,
        'graphics_card': graphics_card_ids,
        'computer': computer_ids
    }
    interactions_data = generate_interactions(500, user_ids, item_ids_dict=item_ids_dict)

    # Insert interactions
    for inter in interactions_data:
        db_inter = UserInteraction(**inter)
        session.add(db_inter)
    session.commit()

print("Experimental data generated and inserted: 10 users, 80 products, 500 interactions.")
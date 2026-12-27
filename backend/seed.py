
import json
from pathlib import Path

from database import SessionLocal, Restaurant, Dish, create_tables

# Locate the project's data folder
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


def load_json(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_database():
    create_tables()

    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    db = SessionLocal()

    try:
        # Import restaurants
        for item in restaurants:
            existing = db.get(Restaurant, item["id"])

            if existing:
                for key, value in item.items():
                    setattr(existing, key, value)
            else:
                db.add(Restaurant(**item))

        db.commit()

        # Import dishes
        for item in dishes:
            existing = db.get(Dish, item["id"])

            if existing:
                for key, value in item.items():
                    setattr(existing, key, value)
            else:
                db.add(Dish(**item))

        db.commit()

        print(f"Restaurants imported: {db.query(Restaurant).count()}")
        print(f"Dishes imported: {db.query(Dish).count()}")

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()

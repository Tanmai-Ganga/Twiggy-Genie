
from pathlib import Path

from sqlalchemy import (
    create_engine,
    Column,
    String,
    Integer,
    Float,
    Boolean,
    ForeignKey,
    JSON,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship


# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "twiggy.db"

DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


# --------------------------------------------------
# USER TABLE
# --------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)

    address = Column(String)
    city = Column(String, nullable=False)
    diet = Column(String, default="nonveg")
    allergens = Column(JSON, default=list)
    default_budget = Column(Integer, default=500)

    carts = relationship("Cart", back_populates="user")


# --------------------------------------------------
# RESTAURANT TABLE
# --------------------------------------------------

class Restaurant(Base):
    __tablename__ = "restaurants"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    city = Column(String, nullable=False)
    cuisine = Column(String, nullable=False)
    description = Column(String)

    lat = Column(Float)
    lng = Column(Float)

    rating = Column(Float)
    open_hours = Column(String)
    is_open = Column(Boolean, default=True)
    price_band = Column(Integer)

    dishes = relationship("Dish", back_populates="restaurant")


# --------------------------------------------------
# DISH TABLE
# --------------------------------------------------

class Dish(Base):
    __tablename__ = "dishes"

    id = Column(String, primary_key=True, index=True)

    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id"),
        nullable=False
    )

    name = Column(String, nullable=False)
    veg_type = Column(String, nullable=False)
    jain_friendly = Column(Boolean, default=False)
    spice_level = Column(Integer)
    allergens = Column(JSON, default=list)

    price = Column(Integer, nullable=False)
    prep_minutes = Column(Integer)
    rating = Column(Float)

    restaurant = relationship("Restaurant", back_populates="dishes")
    cart_items = relationship("CartItem", back_populates="dish")


# --------------------------------------------------
# CART TABLE
# --------------------------------------------------

class Cart(Base):
    __tablename__ = "carts"

    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    status = Column(String, default="ACTIVE")

    user = relationship("User", back_populates="carts")

    items = relationship(
        "CartItem",
        back_populates="cart",
        cascade="all, delete-orphan"
    )


# --------------------------------------------------
# CART ITEMS TABLE
# --------------------------------------------------

class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(String, primary_key=True, index=True)

    cart_id = Column(
        String,
        ForeignKey("carts.id"),
        nullable=False
    )

    dish_id = Column(
        String,
        ForeignKey("dishes.id"),
        nullable=False
    )

    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Integer, nullable=False)

    cart = relationship("Cart", back_populates="items")
    dish = relationship("Dish", back_populates="cart_items")

    __table_args__ = (
        UniqueConstraint(
            "cart_id",
            "dish_id",
            name="unique_cart_dish"
        ),
    )


# --------------------------------------------------
# ORDER TABLE
# --------------------------------------------------

class Order(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True, index=True)

    user_id = Column(
        String,
        ForeignKey("users.id"),
        nullable=False
    )

    restaurant_id = Column(
        String,
        ForeignKey("restaurants.id"),
        nullable=False
    )

    status = Column(String, default="PLACED")
    delivery_address = Column(String, nullable=False)
    total_amount = Column(Integer, nullable=False)
    created_at = Column(String, nullable=False)

    items = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan"
    )


# --------------------------------------------------
# ORDER ITEMS TABLE
# --------------------------------------------------

class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(String, primary_key=True, index=True)

    order_id = Column(
        String,
        ForeignKey("orders.id"),
        nullable=False
    )

    dish_id = Column(
        String,
        ForeignKey("dishes.id"),
        nullable=False
    )

    dish_name = Column(String, nullable=False)
    quantity = Column(Integer, nullable=False)
    unit_price = Column(Integer, nullable=False)

    order = relationship("Order", back_populates="items")


# --------------------------------------------------
# ORDER CONFIRMATION TABLE
# --------------------------------------------------

class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"

    id = Column(String, primary_key=True, index=True)

    user_id = Column(
        String,
        ForeignKey("users.id"),
        nullable=False
    )

    cart_id = Column(
        String,
        ForeignKey("carts.id"),
        nullable=False
    )

    cart_snapshot = Column(JSON, nullable=False)
    expires_at = Column(String, nullable=False)
    used = Column(Boolean, default=False)


# --------------------------------------------------
# CREATE DATABASE TABLES
# --------------------------------------------------

def create_tables():
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    create_tables()

    print("Database tables checked successfully.")
    print(f"Database location: {DATABASE_PATH}")


from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import SessionLocal, Restaurant, Dish
from schemas import RestaurantResponse, DishResponse

router = APIRouter(prefix="/api", tags=["Restaurants"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/restaurants", response_model=list[RestaurantResponse])
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    db: Session = Depends(get_db)
):
    query = db.query(Restaurant)

    if city:
        query = query.filter(
            Restaurant.city.ilike(city.strip())
        )

    if cuisine:
        query = query.filter(
            Restaurant.cuisine.ilike(f"%{cuisine.strip()}%")
        )

    if min_rating is not None:
        query = query.filter(
            Restaurant.rating >= min_rating
        )

    restaurants = query.all()

    return restaurants


@router.get(
    "/restaurants/{restaurant_id}/menu",
    response_model=list[DishResponse]
)
def get_menu(
    restaurant_id: str,
    db: Session = Depends(get_db)
):
    restaurant = db.query(Restaurant).filter(
        Restaurant.id == restaurant_id
    ).first()

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail=f"Restaurant not found: {restaurant_id}"
        )

    dishes = db.query(Dish).filter(
        Dish.restaurant_id == restaurant_id
    ).all()

    return dishes


@router.get(
    "/dishes/{dish_id}",
    response_model=DishResponse
)
def get_dish(
    dish_id: str,
    db: Session = Depends(get_db)
):
    dish = db.query(Dish).filter(
        Dish.id == dish_id
    ).first()

    if not dish:
        raise HTTPException(
            status_code=404,
            detail=f"Dish not found: {dish_id}"
        )

    return dish

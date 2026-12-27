
from pydantic import BaseModel
from typing import Optional


class RestaurantResponse(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    description: Optional[str] = None
    rating: float
    is_open: bool
    price_band: int

    class Config:
        from_attributes = True


class DishResponse(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float

    class Config:
        from_attributes = True

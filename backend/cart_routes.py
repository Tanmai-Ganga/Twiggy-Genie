
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from database import (
    SessionLocal,
    User,
    Cart,
    CartItem,
    Dish,
    Restaurant,
)

from auth import get_current_user


router = APIRouter(prefix="/api/cart", tags=["Cart"])


# DATABASE SESSION

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# LEGACY DEMO USER
# Kept temporarily because order_routes.py still imports it.
# Cart endpoints below do NOT use this demo user.

DEMO_USER_ID = "demo-user-001"


def get_or_create_demo_user(db: Session):
    user = db.get(User, DEMO_USER_ID)

    if not user:
        user = User(
            id=DEMO_USER_ID,
            name="Demo User",
            email="demo@twiggy.local",
            password_hash="NOT_FOR_LOGIN",
            city="Hyderabad",
            diet="veg",
            allergens=["peanut"],
            default_budget=500,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    return user


# ACTIVE CART

def get_active_cart(db: Session, user_id: str):
    cart = db.query(Cart).filter(
        Cart.user_id == user_id,
        Cart.status == "ACTIVE"
    ).first()

    if not cart:
        cart = Cart(
            id=str(uuid.uuid4()),
            user_id=user_id,
            status="ACTIVE",
        )
        db.add(cart)
        db.commit()
        db.refresh(cart)

    return cart


# REQUEST SCHEMA

class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


# ADD TO CART

@router.post("/items")
def add_to_cart(
    request: AddToCartRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    dish = db.get(Dish, request.dish_id)

    if not dish:
        raise HTTPException(
            status_code=404,
            detail="Dish not found",
        )

    restaurant = db.get(Restaurant, dish.restaurant_id)

    if not restaurant or not restaurant.is_open:
        raise HTTPException(
            status_code=400,
            detail="This restaurant is currently closed.",
        )

    # DIET SAFETY CHECK

    diet = (user.diet or "nonveg").lower()
    veg_type = (dish.veg_type or "").lower()

    if diet == "veg" and veg_type != "veg":
        raise HTTPException(
            status_code=400,
            detail="This dish does not match your vegetarian profile.",
        )

    if diet == "jain" and not dish.jain_friendly:
        raise HTTPException(
            status_code=400,
            detail="This dish is not verified as Jain-friendly.",
        )

    if diet == "eggetarian" and veg_type not in ["veg", "egg", "eggetarian"]:
        raise HTTPException(
            status_code=400,
            detail="This dish does not match your eggetarian profile.",
        )

    # ALLERGEN SAFETY CHECK

    user_allergens = {
        str(item).strip().lower()
        for item in (user.allergens or [])
    }

    dish_allergens = {
        str(item).strip().lower()
        for item in (dish.allergens or [])
    }

    unsafe = user_allergens.intersection(dish_allergens)

    if unsafe:
        raise HTTPException(
            status_code=400,
            detail=(
                "Dish contains your restricted allergen(s): "
                + ", ".join(sorted(unsafe))
            ),
        )

    cart = get_active_cart(db, user.id)

    # ONE RESTAURANT PER CART

    for item in cart.items:
        existing_dish = db.get(Dish, item.dish_id)

        if (
            existing_dish
            and existing_dish.restaurant_id != dish.restaurant_id
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Your cart already contains dishes from "
                    "another restaurant. Clear it first."
                ),
            )

    # ADD OR INCREASE QUANTITY

    cart_item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish.id,
    ).first()

    if cart_item:
        cart_item.quantity += request.quantity
    else:
        cart_item = CartItem(
            id=str(uuid.uuid4()),
            cart_id=cart.id,
            dish_id=dish.id,
            quantity=request.quantity,
            unit_price=dish.price,
        )
        db.add(cart_item)

    db.commit()
    db.refresh(cart_item)

    return {
        "message": "Dish added to cart",
        "cart_id": cart.id,
        "dish": dish.name,
        "quantity": cart_item.quantity,
    }


# VIEW CART

@router.get("")
def view_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cart = get_active_cart(db, user.id)

    items = db.query(CartItem).options(
        joinedload(CartItem.dish)
    ).filter(
        CartItem.cart_id == cart.id
    ).all()

    result = []
    total = 0

    for item in items:
        subtotal = item.unit_price * item.quantity
        total += subtotal

        result.append({
            "dish_id": item.dish_id,
            "name": item.dish.name,
            "quantity": item.quantity,
            "unit_price": item.unit_price,
            "subtotal": subtotal,
        })

    return {
        "cart_id": cart.id,
        "items": result,
        "total": total,
    }


# REMOVE CART ITEM

@router.delete("/items/{dish_id}")
def remove_from_cart(
    dish_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cart = get_active_cart(db, user.id)

    item = db.query(CartItem).filter(
        CartItem.cart_id == cart.id,
        CartItem.dish_id == dish_id,
    ).first()

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found",
        )

    db.delete(item)
    db.commit()

    return {
        "message": "Dish removed from cart",
    }


# CLEAR CART

@router.delete("/clear")
def clear_cart(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cart = get_active_cart(db, user.id)

    db.query(CartItem).filter(
        CartItem.cart_id == cart.id
    ).delete()

    db.commit()

    return {
        "message": "Cart cleared successfully",
    }


import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import (
    SessionLocal,
    User,
    Cart,
    Dish,
    Restaurant,
    Order,
    OrderItem,
    OrderConfirmation,
)

from auth import get_current_user


router = APIRouter(prefix="/api", tags=["Orders"])


# DATABASE SESSION

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# REQUEST SCHEMA

class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    extra_confirmation: bool = False


# ACTIVE CART

def get_active_cart(db: Session, user_id: str):
    return db.query(Cart).filter(
        Cart.user_id == user_id,
        Cart.status == "ACTIVE"
    ).first()


# CART VALIDATION

def validate_cart(db: Session, user: User, cart: Cart):
    if not cart or not cart.items:
        raise HTTPException(
            status_code=400,
            detail="Your cart is empty."
        )

    restaurant_ids = set()
    total = 0

    diet = (user.diet or "nonveg").lower()

    restricted = {
        str(a).strip().lower()
        for a in (user.allergens or [])
    }

    for item in cart.items:
        dish = db.get(Dish, item.dish_id)

        if not dish:
            raise HTTPException(
                status_code=400,
                detail=f"Dish {item.dish_id} was not found."
            )

        restaurant = db.get(Restaurant, dish.restaurant_id)

        if not restaurant or not restaurant.is_open:
            raise HTTPException(
                status_code=400,
                detail="The restaurant is closed or unavailable."
            )

        restaurant_ids.add(dish.restaurant_id)

        veg_type = (dish.veg_type or "").lower()

        if diet == "veg" and veg_type != "veg":
            raise HTTPException(
                status_code=400,
                detail="This dish does not match your vegetarian profile."
            )

        if diet == "jain" and not dish.jain_friendly:
            raise HTTPException(
                status_code=400,
                detail="This dish is not verified as Jain-friendly."
            )

        if diet == "eggetarian" and veg_type not in [
            "veg", "egg", "eggetarian"
        ]:
            raise HTTPException(
                status_code=400,
                detail="This dish does not match your eggetarian profile."
            )

        dish_allergens = {
            str(a).strip().lower()
            for a in (dish.allergens or [])
        }

        matched = restricted.intersection(dish_allergens)

        if matched:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Dish contains your restricted allergen(s): "
                    + ", ".join(sorted(matched))
                )
            )

        total += item.quantity * item.unit_price

    if len(restaurant_ids) > 1:
        raise HTTPException(
            status_code=400,
            detail="A cart can contain dishes from only one restaurant."
        )

    return total


# CART SNAPSHOT

def make_snapshot(cart: Cart):
    return [
        {
            "dish_id": item.dish_id,
            "quantity": item.quantity,
            "unit_price": item.unit_price
        }
        for item in sorted(cart.items, key=lambda x: x.dish_id)
    ]


# ORDER PREVIEW

@router.post("/orders/preview")
def preview_order(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cart = get_active_cart(db, user.id)

    total = validate_cart(db, user, cart)

    first_dish = db.get(Dish, cart.items[0].dish_id)

    restaurant = db.get(
        Restaurant,
        first_dish.restaurant_id
    )

    confirmation_id = secrets.token_urlsafe(32)

    expires_at = (
        datetime.now(timezone.utc) + timedelta(minutes=5)
    )

    confirmation = OrderConfirmation(
        id=confirmation_id,
        user_id=user.id,
        cart_id=cart.id,
        cart_snapshot=make_snapshot(cart),
        expires_at=expires_at.isoformat(),
        used=False
    )

    db.add(confirmation)
    db.commit()

    return {
        "message": "Order preview created. No order has been placed.",
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "restaurant": restaurant.name,
        "items": [
            {
                "dish": item.dish.name,
                "quantity": item.quantity,
                "unit_price": item.unit_price,
                "subtotal": item.quantity * item.unit_price
            }
            for item in cart.items
        ],
        "total": total,
        "requires_extra_confirmation": total > 2000,
        "next_step": (
            "Review the order and explicitly confirm before placing it."
        )
    }


# PLACE ORDER

@router.post("/orders/place")
def place_order(
    request: PlaceOrderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    confirmation = db.query(OrderConfirmation).filter(
        OrderConfirmation.id == request.confirmation_id,
        OrderConfirmation.user_id == user.id
    ).first()

    if not confirmation:
        raise HTTPException(
            status_code=404,
            detail="Invalid confirmation ID."
        )

    if confirmation.used:
        raise HTTPException(
            status_code=400,
            detail="This confirmation ID has already been used."
        )

    expiry = datetime.fromisoformat(confirmation.expires_at)

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if datetime.now(timezone.utc) > expiry:
        raise HTTPException(
            status_code=400,
            detail="Confirmation expired. Please preview your order again."
        )

    cart = get_active_cart(db, user.id)

    if not cart or cart.id != confirmation.cart_id:
        raise HTTPException(
            status_code=400,
            detail="Your cart has changed. Please preview again."
        )

    if make_snapshot(cart) != confirmation.cart_snapshot:
        raise HTTPException(
            status_code=400,
            detail="Your cart has changed. Please preview again."
        )

    total = validate_cart(db, user, cart)

    if total > 2000 and not request.extra_confirmation:
        raise HTTPException(
            status_code=400,
            detail=(
                "This order exceeds INR 2,000. "
                "Extra confirmation is required."
            )
        )

    first_dish = db.get(Dish, cart.items[0].dish_id)

    order = Order(
        user_id=user.id,
        restaurant_id=first_dish.restaurant_id,
        status="PLACED",
        delivery_address=user.address or "Address not provided",
        total_amount=total,
        created_at=datetime.now(timezone.utc).isoformat()
    )

    db.add(order)
    db.flush()

    for item in cart.items:
        dish = db.get(Dish, item.dish_id)

        order_item = OrderItem(
            order_id=order.id,
            dish_id=dish.id,
            dish_name=dish.name,
            quantity=item.quantity,
            unit_price=item.unit_price
        )

        db.add(order_item)

    confirmation.used = True
    cart.status = "ORDERED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order placed successfully.",
        "order_id": order.id,
        "status": order.status,
        "total": order.total_amount
    }


# LIST ORDERS

@router.get("/orders")
def list_orders(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    orders = db.query(Order).filter(
        Order.user_id == user.id
    ).order_by(
        Order.created_at.desc()
    ).all()

    return [
        {
            "order_id": order.id,
            "status": order.status,
            "total": order.total_amount,
            "delivery_address": order.delivery_address,
            "created_at": order.created_at
        }
        for order in orders
    ]


# TRACK ORDER

@router.get("/orders/{order_id}")
def track_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    return {
        "order_id": order.id,
        "status": order.status,
        "total": order.total_amount,
        "delivery_address": order.delivery_address,
        "items": [
            {
                "dish": item.dish_name,
                "quantity": item.quantity,
                "unit_price": item.unit_price
            }
            for item in order.items
        ]
    }


# CANCEL ORDER

@router.post("/orders/{order_id}/cancel")
def cancel_order(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    if order.status not in ["PLACED", "ACCEPTED"]:
        raise HTTPException(
            status_code=400,
            detail="This order can no longer be cancelled."
        )

    order.status = "CANCELLED"

    db.commit()
    db.refresh(order)

    return {
        "message": "Order cancelled successfully.",
        "order_id": order.id,
        "status": order.status
    }


# ORDER STATUS SIMULATOR

@router.post("/orders/{order_id}/simulate")
def simulate_order_status(
    order_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found."
        )

    status_flow = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    if order.status == "CANCELLED":
        raise HTTPException(
            status_code=400,
            detail="Cancelled orders cannot be advanced."
        )

    if order.status not in status_flow:
        raise HTTPException(
            status_code=400,
            detail="Unknown order status."
        )

    current_index = status_flow.index(order.status)

    if current_index == len(status_flow) - 1:
        return {
            "message": "Order is already delivered.",
            "order_id": order.id,
            "status": order.status
        }

    order.status = status_flow[current_index + 1]

    db.commit()
    db.refresh(order)

    return {
        "message": "Order status updated successfully.",
        "order_id": order.id,
        "status": order.status
    }

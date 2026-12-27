
import secrets
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from database import SessionLocal, User
from auth import hash_password, verify_password, create_access_token


router = APIRouter(prefix="/api", tags=["Authentication"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------- REQUEST SCHEMAS ----------------

class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8)
    city: str
    address: str | None = None
    diet: str = "nonveg"
    allergens: list[str] = []
    default_budget: int = 500


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = []
    city: str
    budget: int = 500


# ---------------- REGISTER ----------------

@router.post("/register")
def register_user(
    request: RegisterRequest,
    db: Session = Depends(get_db)
):
    existing = db.query(User).filter(
        User.email == request.email
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered."
        )

    allowed_diets = ["veg", "jain", "eggetarian", "nonveg"]

    if request.diet.lower() not in allowed_diets:
        raise HTTPException(
            status_code=400,
            detail="Invalid diet preference."
        )

    if request.default_budget <= 0:
        raise HTTPException(
            status_code=400,
            detail="Budget must be greater than zero."
        )

    user = User(
        id=str(secrets.token_urlsafe(16)),
        name=request.name,
        email=request.email,
        password_hash=hash_password(request.password),
        city=request.city,
        address=request.address,
        diet=request.diet.lower(),
        allergens=[a.lower() for a in request.allergens],
        default_budget=request.default_budget
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id)

    return {
        "message": "Registration successful.",
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "city": user.city,
            "diet": user.diet,
            "allergens": user.allergens,
            "default_budget": user.default_budget
        }
    }


# ---------------- LOGIN ----------------

@router.post("/login")
def login_user(
    request: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == request.email
    ).first()

    if not user or not verify_password(
        request.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    return {
        "message": "Login successful.",
        "access_token": create_access_token(user.id),
        "token_type": "bearer"
    }


# ---------------- EVALUATOR TOKEN ----------------

@router.post("/eval/token")
def create_eval_token(
    request: EvalTokenRequest,
    db: Session = Depends(get_db)
):
    allowed_diets = ["veg", "jain", "eggetarian", "nonveg"]

    if request.diet.lower() not in allowed_diets:
        raise HTTPException(
            status_code=400,
            detail="Invalid diet. Use veg, jain, eggetarian or nonveg."
        )

    if request.budget <= 0:
        raise HTTPException(
            status_code=400,
            detail="Budget must be greater than zero."
        )

    if not request.city.strip():
        raise HTTPException(
            status_code=400,
            detail="City is required."
        )

    # Each evaluator profile gets its own user and token.
    user_id = str(secrets.token_urlsafe(16))
    email = f"eval-{user_id}@twiggy.local"

    user = User(
        id=user_id,
        name="Evaluator",
        email=email,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        city=request.city.strip(),
        diet=request.diet.lower(),
        allergens=[a.lower() for a in request.allergens],
        default_budget=request.budget
    )

    db.add(user)
    db.commit()

    return {
        "token": create_access_token(user.id),
        "token_type": "bearer",
        "profile": {
            "city": user.city,
            "diet": user.diet,
            "allergens": user.allergens,
            "budget": user.default_budget
        }
    }

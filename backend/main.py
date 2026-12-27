
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes import router
from cart_routes import router as cart_router
from order_routes import router as order_router
from auth_routes import router as auth_router

app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="1.0.0"
)

# Allow local frontend and deployed Vercel frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://twiggy-genie-app-three.vercel.app"
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routes
app.include_router(auth_router)
app.include_router(router)
app.include_router(cart_router)
app.include_router(order_router)


@app.get("/")
def home():
    return {
        "project": "Twiggy Genie",
        "message": "Welcome to Twiggy Genie!",
        "status": "running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}

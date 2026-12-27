
import os
import httpx

from mcp.server.fastmcp import FastMCP, Context

API_URL = os.getenv("TWIGGY_API_URL", "http://127.0.0.1:8000")

mcp = FastMCP(
    "Twiggy Genie",
    instructions=(
        "You are Twiggy Genie, a food-ordering assistant. "
        "Respect user diet and allergen restrictions. "
        "Never place an order without explicit user confirmation."
    ),
    host="127.0.0.1",
    port=8001,
    streamable_http_path="/mcp",
    stateless_http=True,
)


def get_token(ctx: Context) -> str:
    """Get the Bearer token from the incoming MCP HTTP request."""
    request = ctx.request_context.request

    if request is None:
        raise ValueError("HTTP request context is unavailable.")

    headers = getattr(request, "headers", None)

    if headers is None:
        raise ValueError("Request headers are unavailable.")

    authorization = headers.get("authorization", "")

    if not authorization.lower().startswith("bearer "):
        raise ValueError("A valid Bearer token is required.")

    return authorization


async def api_call(
    ctx: Context,
    method: str,
    path: str,
    params: dict | None = None,
    body: dict | None = None,
):
    """Call the authenticated Twiggy Commerce API."""
    authorization = get_token(ctx)

    async with httpx.AsyncClient(
        base_url=API_URL,
        timeout=20.0,
    ) as client:
        response = await client.request(
            method,
            path,
            params=params,
            json=body,
            headers={
                "Authorization": authorization,
                "Accept": "application/json",
            },
        )

        if response.is_error:
            return {
                "error": True,
                "status_code": response.status_code,
                "detail": response.text,
            }

        return response.json()


@mcp.tool()
async def search_restaurants(
    ctx: Context,
    city: str = "",
    cuisine: str = "",
    min_rating: float = 0,
) -> dict:
    """Search restaurants by city, cuisine and minimum rating."""
    return await api_call(
        ctx,
        "GET",
        "/api/restaurants",
        params={
            "city": city or None,
            "cuisine": cuisine or None,
            "min_rating": min_rating if min_rating > 0 else None,
        },
    )


@mcp.tool()
async def get_menu(ctx: Context, restaurant_id: str) -> dict:
    """Get all dishes on a restaurant's menu."""
    return await api_call(
        ctx,
        "GET",
        f"/api/restaurants/{restaurant_id}/menu",
    )


@mcp.tool()
async def add_to_cart(
    ctx: Context,
    dish_id: str,
    quantity: int = 1,
) -> dict:
    """Add a dish to the authenticated user's cart."""
    if quantity < 1 or quantity > 20:
        return {"error": True, "detail": "Quantity must be between 1 and 20."}

    return await api_call(
        ctx,
        "POST",
        "/api/cart/items",
        body={"dish_id": dish_id, "quantity": quantity},
    )


@mcp.tool()
async def view_cart(ctx: Context) -> dict:
    """View the authenticated user's current cart."""
    return await api_call(ctx, "GET", "/api/cart")


@mcp.tool()
async def preview_order(ctx: Context) -> dict:
    """Preview the cart and obtain a confirmation ID. Does not place an order."""
    return await api_call(ctx, "POST", "/api/orders/preview")


@mcp.tool()
async def place_order(
    ctx: Context,
    confirmation_id: str,
    extra_confirmation: bool = False,
) -> dict:
    """Place an order using a valid preview confirmation ID."""
    if not confirmation_id.strip():
        return {"error": True, "detail": "A confirmation ID is required."}

    return await api_call(
        ctx,
        "POST",
        "/api/orders/place",
        body={
            "confirmation_id": confirmation_id,
            "extra_confirmation": extra_confirmation,
        },
    )


@mcp.tool()
async def track_order(ctx: Context, order_id: str) -> dict:
    """Get the current status of an order."""
    return await api_call(
        ctx,
        "GET",
        f"/api/orders/{order_id}",
    )


@mcp.tool()
async def cancel_order(ctx: Context, order_id: str) -> dict:
    """Cancel an eligible order."""
    return await api_call(
        ctx,
        "POST",
        f"/api/orders/{order_id}/cancel",
    )


if __name__ == "__main__":
    mcp.run(transport="streamable-http")

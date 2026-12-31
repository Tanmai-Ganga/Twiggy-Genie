
import { useEffect, useState } from "react";

// Deployed backend URL. Can be overridden using VITE_API_URL in Vercel.
const API = (
  import.meta.env.VITE_API_URL ||
  "https://twiggy-genie-zs07.onrender.com"
).replace(/\/$/, "");

function normalizeToken(value) {
  return String(value || "")
    .trim()
    .replace(/^Bearer\s+/i, "")
    .trim();
}

export default function App() {
  const [token, setToken] = useState(() =>
    normalizeToken(localStorage.getItem("twiggy_token"))
  );
  const [authMode, setAuthMode] = useState("login");
  const [authLoading, setAuthLoading] = useState(false);
  const [authForm, setAuthForm] = useState({
    name: "",
    email: "",
    password: "",
    city: "",
    diet: "nonveg"
  });
  const [currentUser, setCurrentUser] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("twiggy_user") || "null");
    } catch {
      return null;
    }
  });
  const [input, setInput] = useState("");

  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Namaste! I'm Twiggy Genie. 🍽️ Tell me what you'd like to eat. I can find restaurants, check menus, filter vegetarian dishes and help you manage your cart."
    }
  ]);

  const [restaurants, setRestaurants] = useState([]);
  const [dishes, setDishes] = useState([]);
  const [cart, setCart] = useState(null);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [confirmation, setConfirmation] = useState(null);
  const [toolTrace, setToolTrace] = useState([]);

  function addMessage(role, text) {
    setMessages(previous => [...previous, { role, text }]);
  }

  function trace(tool, detail) {
    setToolTrace(previous => [
      ...previous,
      {
        tool,
        detail,
        time: new Date().toLocaleTimeString()
      }
    ]);
  }

  async function apiRequest(path, options = {}) {
    const cleanToken = normalizeToken(token);

    const headers = {
      Accept: "application/json",
      ...(options.body
        ? { "Content-Type": "application/json" }
        : {}),
      ...(cleanToken
        ? { Authorization: `Bearer ${cleanToken}` }
        : {}),
      ...options.headers
    };

    const response = await fetch(`${API}${path}`, {
      ...options,
      headers
    });

    const responseText = await response.text();
    let data = null;

    try {
      data = responseText ? JSON.parse(responseText) : null;
    } catch {
      data = responseText;
    }

    if (!response.ok) {
      const detail =
        data?.detail ||
        data?.message ||
        (typeof data === "string" ? data : "Request failed");

      throw new Error(
        typeof detail === "string"
          ? detail
          : JSON.stringify(detail)
      );
    }

    return data;
  }

  async function submitAuth(event) {
    event.preventDefault();
    if (authLoading) return;

    setAuthLoading(true);
    setNotice("");

    try {
      const isSignup = authMode === "signup";
      const path = isSignup ? "/api/register" : "/api/login";
      const payload = isSignup
        ? {
            name: authForm.name.trim(),
            email: authForm.email.trim(),
            password: authForm.password,
            city: authForm.city.trim(),
            diet: authForm.diet,
            allergens: [],
            default_budget: 500
          }
        : {
            email: authForm.email.trim(),
            password: authForm.password
          };

      const data = await apiRequest(path, {
        method: "POST",
        body: JSON.stringify(payload)
      });

      const newToken = normalizeToken(data?.access_token);
      if (!newToken) {
        throw new Error("The server did not return an access token.");
      }

      const user = data.user || {
        email: authForm.email.trim(),
        name: authForm.name.trim() || authForm.email.trim()
      };

      setToken(newToken);
      setCurrentUser(user);
      localStorage.setItem("twiggy_token", newToken);
      localStorage.setItem("twiggy_user", JSON.stringify(user));
      setAuthForm(previous => ({ ...previous, password: "" }));
      setCart(null);
      setConfirmation(null);
      setNotice(isSignup ? "Your account was created successfully." : "Login successful.");
      addMessage(
        "assistant",
        isSignup
          ? `Welcome to Twiggy Genie, ${user.name || "new user"}! Your account is ready.`
          : "Welcome back! You are now logged in."
      );
    } catch (error) {
      setNotice(error.message || "Authentication failed.");
    } finally {
      setAuthLoading(false);
    }
  }

  function disconnectAccount() {
    setToken("");
    setCurrentUser(null);
    localStorage.removeItem("twiggy_token");
    localStorage.removeItem("twiggy_user");
    setCart(null);
    setConfirmation(null);
    setNotice("You have been logged out.");
    addMessage("assistant", "You have been logged out of your Twiggy account.");
  }

  async function refreshCart() {
    if (!token) {
      setNotice("Please log in or create an account to view your cart.");
      return;
    }

    try {
      trace("get_cart", "GET /api/cart");

      const data = await apiRequest("/api/cart");
      setCart(data);

      return data;
    } catch (error) {
      setNotice(error.message);
      throw error;
    }
  }

  async function searchRestaurants(city = "Hyderabad") {
    trace(
      "search_restaurants",
      `GET /api/restaurants?city=${city}`
    );

    const data = await apiRequest(
      `/api/restaurants?city=${encodeURIComponent(city.trim())}`
    );

    const list = Array.isArray(data) ? data : [];
    setRestaurants(list);

    return list;
  }

  async function loadMenu(restaurant) {
    trace(
      "get_menu",
      `GET /api/restaurants/${restaurant.id}/menu`
    );

    const data = await apiRequest(
      `/api/restaurants/${encodeURIComponent(restaurant.id)}/menu`
    );

    const list = Array.isArray(data) ? data : [];
    setDishes(list);

    return list;
  }

  async function showRestaurants(city = "Hyderabad") {
    const list = await searchRestaurants(city);

    if (!list.length) {
      addMessage(
        "assistant",
        `I couldn't find restaurants in ${city}.`
      );
      return;
    }

    const result = list.map(r =>
      `• ${r.name} | ${r.cuisine} | Rating ${r.rating} | ${
        r.is_open ? "Open" : "Closed"
      } | ID: ${r.id}`
    ).join("\n");

    addMessage(
      "assistant",
      `Here are the restaurants I found in ${city}:\n\n${result}\n\nType "menu R004" to see a menu.`
    );
  }

  async function showRestaurantMenu(restaurantId) {
    const list = restaurants.length
      ? restaurants
      : await searchRestaurants("Hyderabad");

    const restaurant = list.find(
      r =>
        String(r.id).toLowerCase() ===
        restaurantId.toLowerCase()
    );

    if (!restaurant) {
      addMessage(
        "assistant",
        `Restaurant ${restaurantId} not found.`
      );
      return;
    }

    const menu = await loadMenu(restaurant);

    if (!menu.length) {
      addMessage(
        "assistant",
        `No dishes found at ${restaurant.name}.`
      );
      return;
    }

    const result = menu.map(d =>
      `• ${d.name} | ${d.veg_type} | ₹${d.price} | ${d.prep_minutes} min | ID: ${d.id}`
    ).join("\n");

    addMessage(
      "assistant",
      `Menu for ${restaurant.name}:\n\n${result}\n\nTo add a dish, type "add D0076 to cart".`
    );
  }

  async function findVegetarianDishes(
    budget = 500,
    avoidPeanuts = true
  ) {
    const list = await searchRestaurants("Hyderabad");
    const matches = [];

    for (const restaurant of list) {
      if (!restaurant.is_open) continue;

      const menu = await loadMenu(restaurant);

      const filtered = menu.filter(dish => {
        const vegetarian =
          String(dish.veg_type || "").toLowerCase() === "veg";

        const withinBudget =
          Number(dish.price) <= budget;

        const noPeanuts =
          !avoidPeanuts ||
          (
            Array.isArray(dish.allergens) &&
            !dish.allergens.some(a =>
              String(a)
                .toLowerCase()
                .replace(/[_\s-]/g, "")
                .includes("peanut")
            )
          );

        return vegetarian && withinBudget && noPeanuts;
      });

      matches.push(
        ...filtered.map(dish => ({
          ...dish,
          restaurant_name: restaurant.name
        }))
      );
    }

    setDishes(matches);

    if (!matches.length) {
      addMessage(
        "assistant",
        `No matching vegetarian dishes found under ₹${budget}.`
      );
      return;
    }

    const result = matches.map(d =>
      `• ${d.name} | ${d.restaurant_name} | ₹${d.price} | ${d.prep_minutes} min | ID: ${d.id}`
    ).join("\n");

    addMessage(
      "assistant",
      `Vegetarian dishes under ₹${budget}${
        avoidPeanuts
          ? " with no peanut allergen listed"
          : ""
      }:\n\n${result}\n\nAdd a dish by typing: add D0076 to cart.\n\nIf you have a peanut allergy, verify ingredients and cross-contact with the restaurant.`
    );
  }

  async function addDishToCart(dishId) {
    if (!token) {
      addMessage(
        "assistant",
        "Please log in or create a Twiggy account first."
      );
      return;
    }

    trace("add_to_cart", "POST /api/cart/items");

    await apiRequest("/api/cart/items", {
      method: "POST",
      body: JSON.stringify({
        dish_id: dishId,
        quantity: 1
      })
    });

    addMessage(
      "assistant",
      `Dish ${dishId} was added to your cart.`
    );

    await refreshCart();
  }

  async function removeDish(dishId) {
    if (!token) return;

    trace(
      "remove_from_cart",
      `DELETE /api/cart/items/${dishId}`
    );

    await apiRequest(
      `/api/cart/items/${encodeURIComponent(dishId)}`,
      { method: "DELETE" }
    );

    setNotice("Cart item removed.");
    await refreshCart();
  }

  async function previewOrder() {
    if (!token) {
      setNotice("Please log in or create an account first.");
      return;
    }

    trace("preview_order", "POST /api/orders/preview");

    const data = await apiRequest("/api/orders/preview", {
      method: "POST",
      body: JSON.stringify({})
    });

    setConfirmation(data);

    addMessage(
      "assistant",
      `Order preview created.\n\n${
        data.message || "Please review your order."
      }\nConfirmation ID: ${
        data.confirmation_id || "Not returned"
      }\n\nNo order has been placed yet.`
    );
  }

  async function placeOrder() {
    if (!token || !confirmation?.confirmation_id) {
      setNotice("Create a fresh order preview first.");
      return;
    }

    trace("place_order", "POST /api/orders/place");

    const data = await apiRequest("/api/orders/place", {
      method: "POST",
      body: JSON.stringify({
        confirmation_id: confirmation.confirmation_id,
        extra_confirmation: true
      })
    });

    setConfirmation(null);

    addMessage(
      "assistant",
      `Order response:\n${
        data.message || "Order request completed."
      }\n\n${JSON.stringify(data, null, 2)}`
    );

    await refreshCart();
  }

  async function sendMessage() {
    const message = input.trim();

    if (!message || loading) return;

    setInput("");
    addMessage("user", message);
    setLoading(true);
    setNotice("");

    try {
      const lower = message.toLowerCase();

      const cityMatch = message.match(
        /(?:in|around|near)\s+([a-zA-Z ]+?)(?:\s+under|\s+with|\s+without|$)/i
      );

      const city = cityMatch
        ? cityMatch[1].trim()
        : "Hyderabad";

      if (lower.includes("restaurant")) {
        await showRestaurants(city);
      } else if (
        lower.match(/menu\s+(r\d+)/i) ||
        lower.match(/dishes\s+(r\d+)/i)
      ) {
        const match = lower.match(
          /(?:menu|dishes)\s+(r\d+)/i
        );

        await showRestaurantMenu(match[1].toUpperCase());
      } else if (
        lower.includes("vegetarian") ||
        lower.includes("no peanuts") ||
        lower.includes("peanut")
      ) {
        const budgetMatch = lower.match(
          /(?:under|below|within)\s*₹?\s*(\d+)/
        );

        const budget = budgetMatch
          ? Number(budgetMatch[1])
          : 500;

        await findVegetarianDishes(
          budget,
          lower.includes("peanut")
        );
      } else if (
        lower.match(
          /add\s+(?:dish\s+)?([a-z0-9_-]+)\s+to\s+(?:my\s+)?cart/i
        )
      ) {
        const match = lower.match(
          /add\s+(?:dish\s+)?([a-z0-9_-]+)\s+to\s+(?:my\s+)?cart/i
        );

        await addDishToCart(match[1].toUpperCase());
      } else if (
        lower.includes("show cart") ||
        lower.includes("view cart") ||
        lower.includes("my cart")
      ) {
        await refreshCart();
        addMessage(
          "assistant",
          "Your cart has been refreshed."
        );
      } else if (
        lower.includes("preview order") ||
        lower.includes("checkout") ||
        lower.includes("order preview")
      ) {
        await previewOrder();
      } else if (
        lower.includes("place order") ||
        lower.includes("confirm order")
      ) {
        addMessage(
          "assistant",
          "For your safety, please review the order preview and click the Confirm and Place Order button. Typing a message alone will not place an order."
        );
      } else {
        addMessage(
          "assistant",
          `Try these requests:\n\n• Show restaurants in Hyderabad\n• Show menu R004\n• Find vegetarian dishes under ₹500 with no peanuts\n• Add D0076 to cart\n• View cart\n• Preview order\n• Place order`
        );
      }
    } catch (error) {
      addMessage(
        "assistant",
        `Something went wrong: ${error.message}`
      );

      setNotice(error.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (token) {
      refreshCart().catch(() => {});
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const cartItems = Array.isArray(cart)
    ? cart
    : Array.isArray(cart?.items)
      ? cart.items
      : Array.isArray(cart?.cart_items)
        ? cart.cart_items
        : [];

  return (
    <div style={styles.page}>
      <header style={styles.header}>
        <div>
          <h1 style={styles.logo}>🍽️ Twiggy Genie</h1>
          <p style={styles.subtitle}>
            Your AI-powered food ordering assistant
          </p>
        </div>

        <span style={styles.status}>
          {token
            ? `● Signed in${currentUser?.name ? ` as ${currentUser.name}` : ""}`
            : "○ Not signed in"}
        </span>
      </header>

      <main style={styles.layout}>
        <section style={styles.chatPanel}>
          <div style={styles.panelHeader}>
            <h2>Chat with Genie</h2>
            <span>Online</span>
          </div>

          <div style={styles.messages}>
            {messages.map((message, index) => (
              <div
                key={index}
                style={{
                  ...styles.message,
                  ...(message.role === "user"
                    ? styles.userMessage
                    : styles.botMessage)
                }}
              >
                <strong>
                  {message.role === "user"
                    ? "You"
                    : "Twiggy Genie"}
                </strong>

                <p style={styles.messageText}>
                  {message.text}
                </p>
              </div>
            ))}

            {loading && (
              <div style={styles.botMessage}>
                Twiggy Genie is thinking...
              </div>
            )}
          </div>

          <div style={styles.inputArea}>
            <input
              style={styles.chatInput}
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => {
                if (e.key === "Enter") sendMessage();
              }}
              placeholder="Ask Twiggy Genie..."
            />

            <button
              style={styles.primaryButton}
              onClick={sendMessage}
              disabled={loading}
            >
              Send
            </button>
          </div>
        </section>

        <aside style={styles.sidePanel}>
          <section style={styles.card}>
            {!token ? (
              <>
                <h2>🔐 Welcome to Twiggy Genie</h2>
                <p>Create an account or log in to manage your cart and orders.</p>

                <div style={styles.row}>
                  <button
                    type="button"
                    style={authMode === "login" ? styles.primaryButton : styles.smallButton}
                    onClick={() => setAuthMode("login")}
                  >
                    Login
                  </button>
                  <button
                    type="button"
                    style={authMode === "signup" ? styles.primaryButton : styles.smallButton}
                    onClick={() => setAuthMode("signup")}
                  >
                    Sign Up
                  </button>
                </div>

                <form onSubmit={submitAuth}>
                  {authMode === "signup" && (
                    <>
                      <label htmlFor="signup-name">Full name</label>
                      <input
                        id="signup-name"
                        style={styles.fullInput}
                        type="text"
                        autoComplete="name"
                        minLength={2}
                        maxLength={100}
                        required
                        value={authForm.name}
                        onChange={e => setAuthForm(previous => ({ ...previous, name: e.target.value }))}
                        placeholder="Enter your full name"
                      />
                      <label htmlFor="signup-city">City</label>
                      <input
                        id="signup-city"
                        style={styles.fullInput}
                        type="text"
                        required
                        value={authForm.city}
                        onChange={e => setAuthForm(previous => ({ ...previous, city: e.target.value }))}
                        placeholder="Enter your city"
                      />
                      <label htmlFor="signup-diet">Diet preference</label>
                      <select
                        id="signup-diet"
                        style={styles.fullInput}
                        value={authForm.diet}
                        onChange={e => setAuthForm(previous => ({ ...previous, diet: e.target.value }))}
                      >
                        <option value="veg">Vegetarian</option>
                        <option value="jain">Jain</option>
                        <option value="eggetarian">Eggetarian</option>
                        <option value="nonveg">Non-vegetarian</option>
                      </select>
                    </>
                  )}

                  <label htmlFor="auth-email">Email</label>
                  <input
                    id="auth-email"
                    style={styles.fullInput}
                    type="email"
                    autoComplete="email"
                    required
                    value={authForm.email}
                    onChange={e => setAuthForm(previous => ({ ...previous, email: e.target.value }))}
                    placeholder="Enter your email"
                  />

                  <label htmlFor="auth-password">Password</label>
                  <input
                    id="auth-password"
                    style={styles.fullInput}
                    type="password"
                    autoComplete={authMode === "signup" ? "new-password" : "current-password"}
                    minLength={authMode === "signup" ? 8 : undefined}
                    required
                    value={authForm.password}
                    onChange={e => setAuthForm(previous => ({ ...previous, password: e.target.value }))}
                    placeholder={authMode === "signup" ? "At least 8 characters" : "Enter your password"}
                  />

                  <button
                    type="submit"
                    style={styles.primaryButton}
                    disabled={authLoading}
                  >
                    {authLoading
                      ? "Please wait..."
                      : authMode === "signup" ? "Create Account" : "Login"}
                  </button>
                </form>
              </>
            ) : (
              <>
                <h2>👤 Your Account</h2>
                <p>Signed in as <strong>{currentUser?.name || currentUser?.email || "Twiggy user"}</strong></p>
                {currentUser?.email && <p>{currentUser.email}</p>}
                <button
                  style={styles.secondaryButton}
                  onClick={disconnectAccount}
                >
                  Logout
                </button>
              </>
            )}
          </section>

          <section style={styles.card}>
            <div style={styles.row}>
              <h2>🛒 Live Cart</h2>

              <button
                style={styles.smallButton}
                onClick={() => refreshCart().catch(() => {})}
              >
                Refresh
              </button>
            </div>

            {!token ? (
              <p>Log in or create an account to view your cart.</p>
            ) : cartItems.length === 0 ? (
              <p>Your cart is empty or has no items.</p>
            ) : (
              cartItems.map((item, index) => {
                const dish = item.dish || item;
                const dishId = item.dish_id || dish.id;

                return (
                  <div
                    style={styles.cartItem}
                    key={dishId || index}
                  >
                    <div>
                      <strong>{dish.name || dishId}</strong>
                      <p>Quantity: {item.quantity || 1}</p>

                      {dish.price !== undefined && (
                        <p>₹{dish.price}</p>
                      )}
                    </div>

                    {dishId && (
                      <button
                        style={styles.removeButton}
                        onClick={() =>
                          removeDish(dishId).catch(error =>
                            setNotice(error.message)
                          )
                        }
                      >
                        Remove
                      </button>
                    )}
                  </div>
                );
              })
            )}

            <button
              style={styles.primaryButton}
              onClick={() =>
                previewOrder().catch(error =>
                  setNotice(error.message)
                )
              }
              disabled={!token || loading}
            >
              Preview Order
            </button>
          </section>

          {confirmation?.confirmation_id && (
            <section style={styles.card}>
              <h2>📦 Order Confirmation</h2>

              <p>{confirmation.message}</p>

              <p style={styles.idText}>
                {confirmation.confirmation_id}
              </p>

              <p>
                Review your order before confirming. Clicking below
                sends the order confirmation request.
              </p>

              <button
                style={styles.primaryButton}
                onClick={() =>
                  placeOrder().catch(error =>
                    setNotice(error.message)
                  )
                }
                disabled={loading}
              >
                Confirm and Place Order
              </button>
            </section>
          )}

          <section style={styles.card}>
            <h2>🔧 Tool Activity</h2>

            {toolTrace.length === 0 ? (
              <p>Tool calls will appear here.</p>
            ) : (
              toolTrace.slice(-8).reverse().map((item, index) => (
                <div
                  style={styles.traceItem}
                  key={`${item.tool}-${index}`}
                >
                  <strong>{item.tool}</strong>
                  <p>{item.detail}</p>
                  <small>{item.time}</small>
                </div>
              ))
            )}
          </section>

          <section style={styles.card}>
            <h2>🍴 Restaurants Found</h2>

            {restaurants.length === 0 ? (
              <p>Search restaurants to see results.</p>
            ) : (
              restaurants.map(restaurant => (
                <div
                  style={styles.restaurantItem}
                  key={restaurant.id}
                >
                  <strong>{restaurant.name}</strong>

                  <p>
                    {restaurant.cuisine} · ⭐ {restaurant.rating}
                  </p>

                  <p>
                    {restaurant.is_open ? "Open" : "Closed"}
                  </p>

                  <button
                    style={styles.smallButton}
                    disabled={loading}
                    onClick={async () => {
                      setLoading(true);

                      try {
                        await showRestaurantMenu(restaurant.id);
                      } catch (error) {
                        setNotice(error.message);
                        addMessage("assistant", error.message);
                      } finally {
                        setLoading(false);
                      }
                    }}
                  >
                    View Menu
                  </button>
                </div>
              ))
            )}
          </section>
        </aside>
      </main>

      {notice && (
        <div style={styles.notice}>
          <span>{notice}</span>

          <button onClick={() => setNotice("")}>
            ✕
          </button>
        </div>
      )}
    </div>
  );
}

const styles = {
  page: {
    minHeight: "100vh",
    background: "#f4f6fb",
    color: "#202538",
    fontFamily: "Arial, sans-serif"
  },
  header: {
    background: "#fff",
    padding: "18px 5%",
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    flexWrap: "wrap",
    gap: "10px",
    boxShadow: "0 2px 12px #00000010"
  },
  logo: {
    margin: 0,
    color: "#6638c5",
    fontSize: "27px"
  },
  subtitle: {
    margin: "5px 0 0",
    color: "#777"
  },
  status: {
    color: "#26945b",
    fontWeight: "bold"
  },
  layout: {
    maxWidth: "1400px",
    margin: "25px auto",
    padding: "0 18px",
    display: "grid",
    gridTemplateColumns: "minmax(0, 1.5fr) minmax(280px, 1fr)",
    gap: "20px"
  },
  chatPanel: {
    background: "#fff",
    borderRadius: "14px",
    boxShadow: "0 3px 15px #0000000c",
    minHeight: "650px",
    display: "flex",
    flexDirection: "column",
    overflow: "hidden"
  },
  panelHeader: {
    padding: "16px 20px",
    borderBottom: "1px solid #eee",
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center"
  },
  messages: {
    padding: "20px",
    flex: 1,
    overflowY: "auto",
    maxHeight: "570px"
  },
  message: {
    padding: "13px 16px",
    borderRadius: "12px",
    marginBottom: "13px",
    maxWidth: "90%",
    whiteSpace: "pre-wrap",
    lineHeight: 1.5
  },
  userMessage: {
    background: "#eee8ff",
    marginLeft: "auto"
  },
  botMessage: {
    background: "#f1f3f8",
    marginRight: "auto"
  },
  messageText: {
    marginBottom: 0,
    overflowWrap: "anywhere"
  },
  inputArea: {
    padding: "15px",
    borderTop: "1px solid #eee",
    display: "flex",
    gap: "10px"
  },
  chatInput: {
    flex: 1,
    minWidth: 0,
    padding: "13px",
    border: "1px solid #ddd",
    borderRadius: "8px",
    fontSize: "15px"
  },
  sidePanel: {
    display: "flex",
    flexDirection: "column",
    gap: "15px"
  },
  card: {
    background: "#fff",
    borderRadius: "12px",
    padding: "17px",
    boxShadow: "0 3px 15px #0000000c",
    overflowWrap: "anywhere"
  },
  fullInput: {
    width: "100%",
    boxSizing: "border-box",
    padding: "12px",
    margin: "8px 0",
    border: "1px solid #ddd",
    borderRadius: "8px"
  },
  primaryButton: {
    background: "#6638c5",
    color: "#fff",
    border: "none",
    padding: "11px 16px",
    borderRadius: "8px",
    cursor: "pointer",
    marginTop: "8px"
  },
  secondaryButton: {
    background: "#eee",
    color: "#333",
    border: "none",
    padding: "10px 14px",
    borderRadius: "8px",
    cursor: "pointer",
    marginLeft: "8px"
  },
  smallButton: {
    background: "#eee8ff",
    color: "#6638c5",
    border: "none",
    padding: "7px 10px",
    borderRadius: "7px",
    cursor: "pointer"
  },
  removeButton: {
    background: "#ffe8e8",
    color: "#bd3030",
    border: "none",
    borderRadius: "7px",
    padding: "7px",
    cursor: "pointer",
    height: "fit-content"
  },
  row: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center"
  },
  cartItem: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: "10px",
    padding: "10px 0",
    borderBottom: "1px solid #eee"
  },
  traceItem: {
    padding: "9px",
    marginTop: "8px",
    background: "#f5f3fb",
    borderRadius: "7px",
    overflowWrap: "anywhere"
  },
  restaurantItem: {
    padding: "12px 0",
    borderBottom: "1px solid #eee"
  },
  idText: {
    fontSize: "11px",
    overflowWrap: "anywhere"
  },
  notice: {
    position: "fixed",
    bottom: "20px",
    left: "50%",
    transform: "translateX(-50%)",
    background: "#242424",
    color: "#fff",
    padding: "13px 18px",
    borderRadius: "9px",
    display: "flex",
    gap: "15px",
    alignItems: "center",
    maxWidth: "90%",
    zIndex: 10
  }
};

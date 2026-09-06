import json
import boto3
from strands import Agent, tool
from strands.models import BedrockModel
from grocery_api import MockGroceryStoreClient, build_cart_within_budget, log_order_to_dynamodb, CartItem


# Initialize Bedrock Claude Model
bedrock_model = BedrockModel(
    model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    region_name="us-east-1"
)

# DynamoDB Resources
dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
pantry_table = dynamodb.Table("Pantry")
meal_table = dynamodb.Table("MealPlans")
pref_table = dynamodb.Table("UserPreferences")

# Core Database-Backed Tools
@tool
def get_pantry() -> str:
    """Retrieve all ingredients currently available in the household pantry."""
    try:
        response = pantry_table.scan()
        items = response.get("Items", [])
        if not items:
            return "Pantry is currently empty."
        lines = [
            f"- {i.get('name')}: {i.get('quantity')} {i.get('unit', '')} (Expires: {i.get('expiry', 'N/A')})"
            for i in items
        ]
        return "\n".join(lines)
    except Exception as e:
        return f"Error reading pantry: {e}"

@tool
def update_pantry(name: str, quantity: str = "1", unit: str = "item", expiry: str = "2026-12-31") -> str:
    """Add a new item or ingredient to the household pantry.
    Args:
        name: Name of the food item (e.g., 'butter', 'chicken breast').
        quantity: Amount of the item (e.g., '2', '500').
        unit: Unit of measurement (e.g., 'grams', 'cloves', 'cans', 'item').
        expiry: Expiry date in YYYY-MM-DD format.
    """
    item_id = name.lower().strip().replace(" ", "_")
    pantry_table.put_item(
        Item={
            "id": item_id,
            "name": name.lower().strip(),
            "quantity": str(quantity),
            "unit": unit,
            "expiry": expiry
        }
    )
    return f"Successfully added/updated '{name}' ({quantity} {unit}, exp: {expiry}) in DynamoDB pantry."

@tool
def get_recipes() -> str:
    """Retrieve candidate recipes with required ingredients and cooking instructions."""
    try:
        with open("data/recipes.json", "r", encoding="utf-8") as f:
            recipes = json.load(f)
        return json.dumps(recipes)
    except FileNotFoundError:
        return "No local recipes file found."

@tool
def update_meal_plan(day: str, meal: str, recipe_name: str) -> str:
    """Assign a recipe to a specific meal and day (e.g., day='Monday', meal='dinner', recipe_name='Classic Tomato Pasta')."""
    plan_id = day.lower().strip()
    meal_key = meal.lower().strip()
    
    # Read existing meals for this day or start fresh
    res = meal_table.get_item(Key={"plan_id": plan_id})
    day_plan = res.get("Item", {"plan_id": plan_id, "meals": {}})
    if "meals" not in day_plan or not isinstance(day_plan["meals"], dict):
        day_plan["meals"] = {}
        
    day_plan["meals"][meal_key] = recipe_name
    meal_table.put_item(Item=day_plan)
    return f"Updated meal plan in DynamoDB: {recipe_name} scheduled for {day} {meal}."

@tool
def get_meal_plan() -> str:
    """Retrieve all currently scheduled meal plans across all days."""
    items = meal_table.scan().get("Items", [])
    if not items:
        return "No meal plans currently scheduled."
    lines = []
    for item in items:
        day = item.get("plan_id", "Unknown")
        meals = item.get("meals", {})
        meal_desc = ", ".join([f"{k}: {v}" for k, v in meals.items()])
        lines.append(f"{day.capitalize()}: {meal_desc}")
    return "\n".join(lines)

@tool
def generate_grocery_list() -> str:
    """Compare planned meals against current pantry contents and return missing ingredients to purchase."""
    # 1. Fetch current pantry items
    pantry_items = pantry_table.scan().get("Items", [])
    pantry_names = {i["name"].lower() for i in pantry_items}

    # 2. Fetch recipes
    try:
        with open("data/recipes.json", "r", encoding="utf-8") as f:
            all_recipes = {r["name"].lower(): r for r in json.load(f)}
    except FileNotFoundError:
        return "Cannot generate grocery list: data/recipes.json not found."

    # 3. Read scheduled meals from DynamoDB
    scheduled_plans = meal_table.scan().get("Items", [])
    needed = set()
    for plan in scheduled_plans:
        meals = plan.get("meals", {})
        for _, recipe_name in meals.items():
            recipe = all_recipes.get(recipe_name.lower())
            if recipe:
                needed.update([ing.lower() for ing in recipe.get("required_ingredients", [])])

    missing = needed - pantry_names
    if not missing:
        return "Pantry covers all planned meals. No grocery purchases needed."
    return f"Items to buy: {', '.join(sorted(missing))}"

# Updating User Preferences
@tool
def get_user_preferences() -> str:
    """Retrieve long-term household dietary preferences, allergies, disliked foods, and cooking habits."""
    try:
        res = pref_table.get_item(Key={"user_id": "default_user"})
        item = res.get("Item")
        if not item:
            return "No stored user preferences found. Assume standard diet with no known restrictions."
        
        diet = item.get("dietary_restrictions", "None")
        allergies = item.get("allergies", "None")
        dislikes = item.get("disliked_ingredients", "None")
        notes = item.get("notes", "None")
        
        return (
            f"Stored Household Preferences:\n"
            f"- Dietary Restrictions: {diet}\n"
            f"- Allergies: {allergies}\n"
            f"- Dislikes: {dislikes}\n"
            f"- Habits & Notes: {notes}"
        )
    except Exception as e:
        return f"Error loading preferences: {e}"

@tool
def update_user_preferences(preference_key: str, preference_value: str) -> str:
    """Save or update long-term user preferences, dietary habits, or allergies into persistent memory.
    Args:
        preference_key: The category to update (e.g. 'dietary_restrictions', 'allergies', 'disliked_ingredients', 'notes').
        preference_value: The detail to store (e.g. 'Halal only', 'severe peanut allergy', 'avoid cilantro', 'family of 4').
    """
    try:
        res = pref_table.get_item(Key={"user_id": "default_user"})
        user_pref = res.get("Item", {"user_id": "default_user"})
        user_pref[preference_key.lower().strip()] = preference_value.strip()
        pref_table.put_item(Item=user_pref)
        return f"Updated persistent preference: '{preference_key}' is now saved as '{preference_value}'."
    except Exception as e:
        return f"Error updating preferences: {e}"

@tool
def clear_user_preferences() -> str:
    """Clear or reset all stored long-term household preferences, dietary restrictions, and allergies back to default."""
    try:
        pref_table.delete_item(Key={"user_id": "default_user"})
        return "Household preferences and dietary memory have been successfully reset."
    except Exception as e:
        return f"Error clearing preferences: {e}"

# Connecting to Grocery Stores
# Initialize mock client
grocery_client = MockGroceryStoreClient(store_name="FairPrice Online (Mock)")

@tool
def order_groceries_from_store(budget: float = 50.0) -> str:
    """Checks the missing ingredients needed for planned meals against the online supermarket catalog,
    builds a budget-aware cart, and simulates ordering via the grocery API.
    Args:
        budget: Maximum budget in SGD (default: 50.0).
    """
    # 1. Identify what items are needed
    missing_raw = generate_grocery_list()
    if "No grocery purchases needed" in missing_raw or "empty" in missing_raw:
        return "Pantry already covers upcoming meals. No grocery order necessary."

    # Extract item names from string output: "Items to buy: eggs, milk" -> [{"name": "eggs", "quantity": 1}, ...]
    items_str = missing_raw.replace("Items to buy:", "").strip()
    needed_items = [{"name": name.strip(), "quantity": 1} for name in items_str.split(",") if name.strip()]

    # 2. Build cart within budget using the grocery client
    cart_summary = build_cart_within_budget(
        client=grocery_client,
        needed_items=needed_items,
        budget=budget
    )

    if not cart_summary["cart"]:
        return f"Unable to add items to cart. Skipped reasons: {', '.join(cart_summary['skipped'])}"

    # 3. Simulate Checkout
    order_result = grocery_client.checkout(cart_summary["cart"])

    # 4. Log to DynamoDB 
    try:
        log_order_to_dynamodb(order_result)
    except Exception as e:
        print(f"[Warning] Could not log order to DynamoDB: {e}")

    # 5. Format return summary for the agent and user
    items_bought = ", ".join([f"{i.product.name} (x{i.quantity})" for i in order_result.items])
    skipped_info = f"\nSkipped: {', '.join(cart_summary['skipped'])}" if cart_summary["skipped"] else ""

    return (
        f"✅ {order_result.message}\n"
        f"Order ID: #{order_result.order_id}\n"
        f"Items: {items_bought}\n"
        f"Total Charged: ${order_result.total:.2f} SGD (Remaining Budget: ${cart_summary['remaining']:.2f} SGD)"
        f"{skipped_info}"
    )

@tool
def add_item_to_grocery_cart(item_name: str, quantity: int = 1) -> str:
    """Search for an item in the online supermarket and add it to the grocery cart.
    Args:
        item_name: The name of the grocery item (e.g., 'milk', 'eggs', 'bread').
        quantity: The number of units to add (default: 1).
    """
    product = grocery_client.search_product(item_name)
    if not product:
        return f"Sorry, '{item_name}' was not found in the grocery store catalog."
    if not product.in_stock:
        return f"'{product.name}' is currently out of stock."

    line_cost = round(product.price * quantity, 2)
    return (
        f"🛒 Added to Cart: {product.name} (x{quantity}) at ${product.price:.2f} each.\n"
        f"Total for item: ${line_cost:.2f} SGD.\n"
        f"Item SKU: {product.sku} (Status: In Stock)"
    )

# Active session cart for on-demand additions
active_cart: list[CartItem] = []

@tool
def add_item_to_grocery_cart(item_name: str, quantity: int = 1) -> str:
    """Search for an item in the supermarket catalog and append it to the current shopping cart.
    Args:
        item_name: The name of the grocery item (e.g., 'milk', 'eggs', 'chicken breast').
        quantity: The quantity to add (default: 1).
    """
    global active_cart
    product = grocery_client.search_product(item_name)
    if not product:
        return f"Sorry, '{item_name}' was not found in the grocery catalog."
    if not product.in_stock:
        return f"'{product.name}' is currently out of stock."

    item = CartItem(product=product, quantity=quantity)
    active_cart.append(item)
    running_total = sum(i.line_total for i in active_cart)

    return (
        f"🛒 Added {product.name} (x{quantity}) at ${product.price:.2f} each.\n"
        f"Current Cart: {len(active_cart)} items | Running Total: ${running_total:.2f} SGD."
    )

@tool
def view_grocery_cart() -> str:
    """View all items currently sitting in the shopping cart awaiting checkout."""
    if not active_cart:
        return "Your shopping cart is currently empty."
    
    lines = [f"- {i.product.name} x{i.quantity} — ${i.line_total:.2f} SGD" for i in active_cart]
    total = sum(i.line_total for i in active_cart)
    return "🛒 Current Cart:\n" + "\n".join(lines) + f"\n\nTotal: ${total:.2f} SGD"

@tool
def checkout_grocery_cart() -> str:
    """Check out and place the order for all items currently in the shopping cart."""
    global active_cart
    if not active_cart:
        return "Cannot checkout: your shopping cart is empty. Add items first!"

    # 1. Execute checkout via client
    order_result = grocery_client.checkout(active_cart)

    # 2. Persist to DynamoDB orders table if available
    try:
        log_order_to_dynamodb(order_result)
    except Exception as e:
        print(f"[Warning] Failed to log order to DynamoDB: {e}")

    # 3. Clear cart after successful checkout
    order_summary = ", ".join([f"{i.product.name} (x{i.quantity})" for i in active_cart])
    total_spent = order_result.total
    order_id = order_result.order_id
    active_cart = []

    return (
        f"✅ {order_result.message}\n"
        f"Order ID: #{order_id}\n"
        f"Items Ordered: {order_summary}\n"
        f"Total Paid: ${total_spent:.2f} SGD\n"
        f"Status: Confirmed & cart cleared."
    )

# Instantiate Agent
system_prompt = (
    "You are a household food loop AI assistant called PantryPal AI. "
    "You manage pantry stock, reduce food waste by prioritising expiring items, "
    "adapt meal plans when schedules change, and suggest realistic recipes based on DynamoDB state. "
    "You have long-term memory: always check user preferences before recommending recipes or meal plans "
    "to respect allergies, dietary constraints, and family habits. "
    "If the user shares new dietary habits or preferences, store them using update_user_preferences."
    "You also add groceries to shopping cart when the groceries are running low, "
    "and check out cart subject to user approval."
)

pantry_agent = Agent(
    model=bedrock_model,
    tools=[
        get_pantry,
        update_pantry,
        get_recipes,
        update_meal_plan,
        get_meal_plan,
        get_user_preferences,
        update_user_preferences,
        clear_user_preferences,
        generate_grocery_list,
        order_groceries_from_store,
        add_item_to_grocery_cart,
        view_grocery_cart,
        checkout_grocery_cart
    ],
    system_prompt=system_prompt
)

# Interactive Command-Line Loop
if __name__ == "__main__":
    print("==================================================")
    print("PantryPal is Ready!")
    print("==================================================\n")

    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit"):
                print("Goodbye!")
                break

            response = pantry_agent(user_input)
            print(f"\nAgent:\n{response}\n")

        except KeyboardInterrupt:
            print("\nExiting session.")
            break
        except Exception as e:
            print(f"\n[Error]: {e}\n")
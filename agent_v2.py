import json
import boto3
from strands import Agent, tool
from strands.models import BedrockModel

# 1. Initialize Bedrock Claude Model
bedrock_model = BedrockModel(
    model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    region_name="us-east-1"
)

# 2. DynamoDB Resources
dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
pantry_table = dynamodb.Table("Pantry")
meal_table = dynamodb.Table("MealPlans")
pref_table = dynamodb.Table("UserPreferences")

# 3. Core Database-Backed Tools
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

# 4. Instantiate Agent
system_prompt = (
    "You are a household food loop AI assistant called PantryPal AI. "
    "You manage pantry stock, reduce food waste by prioritizing expiring items, "
    "adapt meal plans when schedules change, and suggest realistic recipes based on DynamoDB state."
)

pantry_agent = Agent(
    model=bedrock_model,
    tools=[
        get_pantry,
        update_pantry,
        get_recipes,
        update_meal_plan,
        get_meal_plan,
        generate_grocery_list
    ],
    system_prompt=system_prompt
)

# 5. Interactive Command-Line Loop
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
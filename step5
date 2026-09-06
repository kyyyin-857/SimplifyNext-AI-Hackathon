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
def add_pantry_item(name: str, quantity: str = "1", unit: str = "item", expiry: str = "2026-12-31") -> str:
    """Add a new item or ingredient to the household pantry."""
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
    """Assign a recipe to a specific meal and day."""
    plan_id = day.lower().strip()
    meal_key = meal.lower().strip()
    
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
    pantry_items = pantry_table.scan().get("Items", [])
    pantry_names = {i["name"].lower() for i in pantry_items}

    try:
        with open("data/recipes.json", "r", encoding="utf-8") as f:
            all_recipes = {r["name"].lower(): r for r in json.load(f)}
    except FileNotFoundError:
        return "Cannot generate grocery list: data/recipes.json not found."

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

# --- STEP 6 NEW TOOLS: User Preferences & Session State ---

@tool
def get_user_preferences(user_id: str = "default_user") -> str:
    """Retrieve dietary restrictions, allergies, or household preferences saved in DynamoDB."""
    try:
        res = pref_table.get_item(Key={"user_id": user_id})
        item = res.get("Item")
        if not item:
            return "No specific preferences saved yet."
        return f"User preferences: {json.dumps(item.get('preferences', {}))}"
    except Exception as e:
        return f"Error loading preferences: {e}"

@tool
def set_user_preference(key: str, value: str, user_id: str = "default_user") -> str:
    """Save or update a dietary preference or restriction in DynamoDB (e.g., key='diet', value='vegetarian')."""
    try:
        res = pref_table.get_item(Key={"user_id": user_id})
        item = res.get("Item", {"user_id": user_id, "preferences": {}})
        if "preferences" not in item or not isinstance(item["preferences"], dict):
            item["preferences"] = {}
        
        item["preferences"][key] = value
        pref_table.put_item(Item=item)
        return f"Saved preference '{key}: {value}' in DynamoDB UserPreferences."
    except Exception as e:
        return f"Error saving preference: {e}"

# 4. Instantiate Agent
system_prompt = (
    "You are a household food loop AI assistant called PantryPal AI. "
    "You manage pantry stock, reduce food waste by prioritizing expiring items, "
    "adapt meal plans when schedules change, remember user preferences and dietary rules, "
    "and maintain contextual memory throughout conversations."
)

agent = Agent(
    model=bedrock_model,
    tools=[
        get_pantry,
        add_pantry_item,
        get_recipes,
        update_meal_plan,
        get_meal_plan,
        generate_grocery_list,
        get_user_preferences,
        set_user_preference
    ],
    system_prompt=system_prompt
)

# 5. Interactive CLI Loop with In-Session Memory
if __name__ == "__main__":
    print("==================================================")
    print("PantryPal AI (Step 6 Memory Enabled)")
    print("==================================================\n")

    # Conversation history maintained across turns in this session
    session_history = []

    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit"):
                print("Goodbye!")
                break

            # Append user input to session history
            session_history.append({"role": "user", "content": user_input})

            # Pass history/context to the agent model
            response = agent(user_input)
            
            # Store assistant response in history
            session_history.append({"role": "assistant", "content": str(response)})

            print(f"\nAgent:\n{response}\n")

        except KeyboardInterrupt:
            print("\nExiting session.")
            break
        except Exception as e:
            print(f"\n[Error]: {e}\n")

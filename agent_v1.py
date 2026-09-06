import json
from pathlib import Path
from strands import Agent, tool
from strands.models import BedrockModel

# 1. Initialize Bedrock Claude Model
# Make sure region_name matches where your credentials and Bedrock access reside
bedrock_model = BedrockModel(
    model_id="us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    region_name="us-east-1"
)

PANTRY_FILE = Path("data/pantry.json")
RECIPES_FILE = Path("data/recipes.json")

# In-memory meal plan state (Phase 5 will migrate this to DynamoDB)
meal_plan_state = {}

# 2. Core Retrieval & Management Tools
@tool
def get_pantry() -> str:
    """Retrieve all ingredients currently available in the household pantry."""
    if not PANTRY_FILE.exists():
        return "Pantry is currently empty."
    with open(PANTRY_FILE, "r", encoding="utf-8") as f:
        return json.dumps(json.load(f))

@tool
def add_pantry_item(name: str, quantity: str = "1", unit: str = "item") -> str:
    """Add a new item or ingredient to the household pantry.
    Args:
        name: Name of the food item (e.g., 'butter', 'chicken breast').
        quantity: Amount of the item (e.g., '2', '500').
        unit: Unit of measurement (e.g., 'grams', 'cloves', 'cans', 'item').
    """
    PANTRY_FILE.parent.mkdir(parents=True, exist_ok=True)
    pantry = []
    if PANTRY_FILE.exists():
        with open(PANTRY_FILE, "r", encoding="utf-8") as f:
            pantry = json.load(f)

    # Check if item already exists; update quantity or append
    for item in pantry:
        if item.get("name", "").lower() == name.lower():
            item["quantity"] = quantity
            item["unit"] = unit
            break
    else:
        pantry.append({"name": name, "quantity": quantity, "unit": unit})

    with open(PANTRY_FILE, "w", encoding="utf-8") as f:
        json.dump(pantry, f, indent=2)

    return f"Successfully added/updated '{name}' ({quantity} {unit}) in your pantry."

@tool
def get_recipes() -> str:
    """Retrieve candidate recipes with required ingredients and cooking instructions."""
    if not RECIPES_FILE.exists():
        return "No recipes available."
    with open(RECIPES_FILE, "r", encoding="utf-8") as f:
        return json.dumps(json.load(f))

@tool
def add_recipe(name: str, required_ingredients: list[str], instructions: str, prep_time_minutes: int = 15) -> str:
    """Save a new recipe into the recipe catalog.
    Args:
        name: Name of the dish (e.g., 'Kimchi Fried Rice').
        required_ingredients: List of ingredient names needed (e.g., ['rice', 'kimchi', 'egg', 'sesame oil']).
        instructions: Brief step-by-step preparation and cooking instructions.
        prep_time_minutes: Total preparation and cook time in minutes.
    """
    RECIPES_FILE.parent.mkdir(parents=True, exist_ok=True)
    recipes = []
    if RECIPES_FILE.exists():
        with open(RECIPES_FILE, "r", encoding="utf-8") as f:
            recipes = json.load(f)

    clean_ingredients = [ing.lower().strip() for ing in required_ingredients]
    new_recipe = {
        "name": name,
        "required_ingredients": clean_ingredients,
        "instructions": instructions,
        "prep_time_minutes": prep_time_minutes
    }

    # Replace if recipe exists, otherwise append
    recipes = [r for r in recipes if r.get("name", "").lower() != name.lower()]
    recipes.append(new_recipe)

    with open(RECIPES_FILE, "w", encoding="utf-8") as f:
        json.dump(recipes, f, indent=2)

    return f"Successfully saved recipe '{name}' with {len(clean_ingredients)} ingredients."

@tool
def update_meal_plan(day: str, meal: str, recipe_name: str) -> str:
    """Assign a recipe to a specific meal and day (e.g., day='Monday', meal='dinner', recipe_name='Classic Tomato Pasta')."""
    if day not in meal_plan_state:
        meal_plan_state[day] = {}
    meal_plan_state[day][meal] = recipe_name
    return f"Updated meal plan: {recipe_name} scheduled for {day} {meal}."

@tool
def generate_grocery_list() -> str:
    """Compare planned meals against current pantry contents and return missing ingredients to purchase."""
    if not PANTRY_FILE.exists() or not RECIPES_FILE.exists():
        return "Missing pantry or recipes records."

    with open(PANTRY_FILE, "r", encoding="utf-8") as f:
        pantry = json.load(f)
    pantry_items = {item["name"].lower() for item in pantry}

    with open(RECIPES_FILE, "r", encoding="utf-8") as f:
        all_recipes = {r["name"].lower(): r for r in json.load(f)}

    needed = set()
    for day, meals in meal_plan_state.items():
        for meal, name in meals.items():
            recipe = all_recipes.get(name.lower())
            if recipe:
                needed.update(recipe.get("required_ingredients", []))

    missing = needed - pantry_items
    if not missing:
        return "Pantry covers all planned meals. No grocery purchases needed."
    return f"Items to buy: {', '.join(sorted(missing))}"

# 3. Instantiate Agent
system_prompt = (
    "You are a household food loop AI assistant called PantryPal AI. "
    "You can inspect the pantry, add pantry items, look up recipes, add new recipes, "
    "schedule meals, and generate grocery shopping lists. "
    "When a user mentions buying or receiving groceries, store them using add_pantry_item. "
    "When a user shares a new meal idea or dish, store it using add_recipe."
)

agent = Agent(
    model=bedrock_model,
    tools=[
        get_pantry,
        add_pantry_item,
        get_recipes,
        add_recipe,
        update_meal_plan,
        generate_grocery_list
    ],
    system_prompt=system_prompt
)

# 4. Interactive Command-Line Loop
if __name__ == "__main__":
    print("==================================================")
    print("PantryPal is Ready!")
    print("Commands:")
    print("  Type your question/request naturally.")
    print("  Type 'add-item' to quickly record a pantry item.")
    print("  Type 'add-recipe' to quickly record a recipe.")
    print("  Type 'exit' to quit.")
    print("==================================================\n")

    while True:
        try:
            user_input = input("You: ").strip()
            if not user_input:
                continue

            if user_input.lower() in ("exit", "quit"):
                print("Goodbye!")
                break

            # Manual quick-add shortcuts
            if user_input.lower() == "add-item":
                name = input("  Item name: ").strip()
                qty = input("  Quantity: ").strip() or "1"
                unit = input("  Unit (e.g., pcs, grams, can): ").strip() or "pcs"
                print(add_pantry_item(name=name, quantity=qty, unit=unit))
                continue

            if user_input.lower() == "add-recipe":
                name = input("  Recipe name: ").strip()
                ings = input("  Ingredients (comma-separated): ").strip()
                instr = input("  Brief instructions: ").strip()
                time_str = input("  Prep/cook time (minutes): ").strip() or "15"
                ingredients_list = [i.strip() for i in ings.split(",") if i.strip()]
                print(add_recipe(name=name, required_ingredients=ingredients_list, instructions=instr, prep_time_minutes=int(time_str)))
                continue

            # Natural language processing by Bedrock agent
            response = agent(user_input)
            print(f"\nAgent:\n{response}\n")

        except KeyboardInterrupt:
            print("\nExiting session.")
            break
        except Exception as e:
            print(f"\n[Error]: {e}\n")
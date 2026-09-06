import json
import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource("dynamodb", region_name="us-east-1")

def create_table(table_name: str, key_name: str

):
    try:
        table = dynamodb.create_table(
            TableName=table_name,
            KeySchema=[{"AttributeName": key_name, "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": key_name, "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST"
        )
        print(f"Creating '{table_name}'...")
        table.wait_until_exists()
        print(f"'{table_name}' ready!")
    except ClientError as e:
        if e.response["Error"]["Code"] == "ResourceInUseException":
            print(f"'{table_name}' already exists.")
        else:
            raise e

def seed_data():
    pantry_table = dynamodb.Table("Pantry")
    try:
        with open("data/pantry.json", "r") as f:
            items = json.load(f)
            with pantry_table.batch_writer() as batch:
                for item in items:
                    batch.put_item(Item=item)
        print("Pantry seeded successfully.")
    except FileNotFoundError:
        print("data/pantry.json not found, skipped seeding.")

if __name__ == "__main__":
    create_table("Pantry", "id")
    create_table("UserPreferences", "user_id")
    create_table("MealPlans", "plan_id")
    seed_data()
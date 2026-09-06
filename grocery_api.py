"""
grocery_api.py
---------------
Grocery store integration layer for PantryPal.

FairPrice and RedMart do not expose public developer APIs, so this module defines
a GroceryStoreClient interface with a MockGroceryStoreClient implementation that
simulates catalog search, pricing, and checkout. This lets the rest of the app
(budget logic, UI, agent) be built and demoed end-to-end now, and swapped for a
real integration later (official partner API, or a browser-automation adapter)
without touching any other file.
"""

import time
import uuid
import random
from dataclasses import dataclass, field
from typing import List, Dict, Optional
from abc import ABC, abstractmethod

import boto3


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class Product:
    sku: str
    name: str
    price: float
    unit: str
    in_stock: bool = True


@dataclass
class CartItem:
    product: Product
    quantity: int

    @property
    def line_total(self) -> float:
        return round(self.product.price * self.quantity, 2)


@dataclass
class CheckoutResult:
    order_id: str
    store: str
    items: List[CartItem]
    total: float
    status: str  # "confirmed" | "rejected"
    message: str = ""


# ---------------------------------------------------------------------------
# Client interface
# ---------------------------------------------------------------------------

class GroceryStoreClient(ABC):
    """Common interface any grocery backend (real or mocked) must implement."""

    store_name: str = "generic"

    @abstractmethod
    def search_product(self, item_name: str) -> Optional[Product]:
        ...

    @abstractmethod
    def checkout(self, cart: List[CartItem]) -> CheckoutResult:
        ...


class MockGroceryStoreClient(GroceryStoreClient):
    """
    Simulates a grocery store's catalog + checkout.

    Swap this out for a real implementation later, e.g.:
      - FairPriceAPIClient (if/when an official partner API becomes available)
      - BrowserAutomationClient (Selenium/Playwright driving the real site)
    Both would implement the same two methods, so nothing else in the app changes.
    """

    # A tiny fake catalog so demo results are consistent, not fully random
    _CATALOG_PRICES = {
        "eggs": 4.20, "milk": 3.10, "bread": 2.80, "rice": 8.50,
        "chicken breast": 9.90, "onion": 1.20, "garlic": 1.50,
        "tomato": 2.40, "pasta": 2.90, "cooking oil": 6.50,
    }

    def __init__(self, store_name: str = "FairPrice (mock)"):
        self.store_name = store_name

    def search_product(self, item_name: str) -> Optional[Product]:
        # Simulated network latency
        time.sleep(0.15)
        key = item_name.strip().lower()
        base_price = self._CATALOG_PRICES.get(key, round(random.uniform(1.5, 12.0), 2))
        return Product(
            sku=f"MOCK-{abs(hash(key)) % 100000}",
            name=item_name.title(),
            price=base_price,
            unit="unit",
            in_stock=random.random() > 0.05,  # ~95% in stock
        )

    def checkout(self, cart: List[CartItem]) -> CheckoutResult:
        time.sleep(0.3)  # simulate checkout round-trip
        total = round(sum(item.line_total for item in cart), 2)
        return CheckoutResult(
            order_id=str(uuid.uuid4())[:8],
            store=self.store_name,
            items=cart,
            total=total,
            status="confirmed",
            message=f"Order placed with {self.store_name}. Delivery ETA: 2 hours.",
        )


# ---------------------------------------------------------------------------
# Budget-aware cart builder
# ---------------------------------------------------------------------------

def build_cart_within_budget(
    client: GroceryStoreClient,
    needed_items: List[Dict],
    budget: float,
) -> Dict:
    """
    needed_items: list of {"name": str, "quantity": int} for items that are
                  low/expired in the pantry (the agent decides this upstream).
    budget: max total spend in SGD.

    Greedily fills the cart in the given order, skipping items that would
    push the running total over budget. Returns a summary dict the UI can render.
    """
    cart: List[CartItem] = []
    skipped: List[str] = []
    running_total = 0.0

    for item in needed_items:
        product = client.search_product(item["name"])
        if product is None or not product.in_stock:
            skipped.append(f"{item['name']} (out of stock)")
            continue

        qty = item.get("quantity", 1)
        line_cost = round(product.price * qty, 2)

        if running_total + line_cost > budget:
            skipped.append(f"{item['name']} (over budget)")
            continue

        cart.append(CartItem(product=product, quantity=qty))
        running_total += line_cost

    return {
        "cart": cart,
        "skipped": skipped,
        "subtotal": round(running_total, 2),
        "budget": budget,
        "remaining": round(budget - running_total, 2),
    }


# ---------------------------------------------------------------------------
# Optional: log confirmed orders to DynamoDB, following the same pattern
# used for the Pantry table in app.py
# ---------------------------------------------------------------------------

def log_order_to_dynamodb(result: CheckoutResult, region_name: str = "us-east-1") -> None:
    dynamodb = boto3.resource("dynamodb", region_name=region_name)
    orders_table = dynamodb.Table("GroceryOrders")
    orders_table.put_item(
        Item={
            "order_id": result.order_id,
            "store": result.store,
            "status": result.status,
            "total": str(result.total),
            "items": [
                {"name": i.product.name, "qty": i.quantity, "price": str(i.product.price)}
                for i in result.items
            ],
            "timestamp": int(time.time()),
        }
    )

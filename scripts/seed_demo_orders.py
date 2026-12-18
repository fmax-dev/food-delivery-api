"""Add demo orders, for screenshots and for trying out the app.

Create the restaurants first (through /docs or /scalar), then run this from the
project root:

    uv run python -m scripts.seed_demo_orders

Orders are created through OrderService, so they follow the same rules as the
API. Running it again only adds orders that aren't there yet.
"""

import asyncio
import sys

from sqlmodel import select

from backend.db.session import async_session, engine
from backend.models import Order, OrderStatus, Restaurant
from backend.schemas.order import OrderCreate
from backend.services.order import OrderService

# The statuses a new ("placed") order passes through to reach each final status
ROUTES: dict[OrderStatus, list[OrderStatus]] = {
    OrderStatus.placed: [],
    OrderStatus.preparing: [OrderStatus.preparing],
    OrderStatus.out_for_delivery: [OrderStatus.preparing, OrderStatus.out_for_delivery],
    OrderStatus.delivered: [
        OrderStatus.preparing,
        OrderStatus.out_for_delivery,
        OrderStatus.delivered,
    ],
    OrderStatus.cancelled: [OrderStatus.cancelled],
}

# (restaurant, customer, items, total, address, final status)
# The order of this list is the order of the rows on the /orders page.
DEMO_ORDERS = [
    ("Basil & Ember", "Maya R.", "1x Margherita Pizza, 1x Tiramisu",
     22.50, "14 Maple Court", OrderStatus.delivered),
    ("Little Saffron", "Daniel K.", "2x Butter Chicken, 3x Garlic Naan",
     38.00, "7 Harbor Lane", OrderStatus.out_for_delivery),
    ("Nori Corner", "Priya S.", "1x Salmon Nigiri Set, 1x Miso Soup",
     24.75, "221 Willow Street", OrderStatus.preparing),
    ("Casa Paprika", "Leo M.", "3x Carnitas Tacos, 1x Horchata",
     17.50, "58 Cedar Avenue", OrderStatus.placed),
    ("Basil & Ember", "Sofia T.", "1x Truffle Tagliatelle, 1x Garden Salad",
     29.00, "9 Orchard Road", OrderStatus.preparing),
    ("Crumb & Kettle", "Ethan B.", "4x Cinnamon Rolls, 2x Flat White",
     26.00, "33 Birch Close", OrderStatus.delivered),
    ("Little Saffron", "Amara O.", "1x Lamb Biryani, 1x Mango Lassi",
     21.25, "102 Juniper Way", OrderStatus.delivered),
    ("Nori Corner", "Noah W.", "2x Chicken Katsu Curry",
     27.00, "45 Linden Park", OrderStatus.delivered),
    ("Basil & Ember", "Hana L.", "2x Pepperoni Pizza, 1x Garlic Bread",
     34.50, "6 Rowan Terrace", OrderStatus.out_for_delivery),
    ("Casa Paprika", "Omar F.", "1x Burrito Bowl, 1x Chips & Guacamole",
     18.75, "77 Alder Street", OrderStatus.preparing),
    ("Basil & Ember", "Chloe D.", "1x Lasagna, 2x Cannoli",
     25.50, "12 Poplar Mews", OrderStatus.placed),
    ("Basil & Ember", "Marcus J.", "1x Mushroom Risotto",
     16.00, "3 Elm Gardens", OrderStatus.cancelled),
]  # fmt: skip


class SeedError(Exception):
    """The restaurants aren't ready, so nothing was created."""


async def seed_orders() -> int:
    """Create the demo orders that don't exist yet. Returns how many were added."""
    async with async_session() as session:
        restaurants = (await session.exec(select(Restaurant))).all()
        by_name = {r.name.strip().lower(): r for r in restaurants}

        # Check every restaurant up front, so a problem never leaves half the orders
        needed = sorted({name for name, *_ in DEMO_ORDERS})
        missing = [name for name in needed if name.lower() not in by_name]
        if missing:
            raise SeedError(f"Create these restaurants first: {', '.join(missing)}")

        closed = [name for name in needed if not by_name[name.lower()].is_open]
        if closed:
            raise SeedError(f"Set these restaurants to open: {', '.join(closed)}")

        restaurant_ids = {name: by_name[name.lower()].id for name in needed}
        service = OrderService(session)
        added = 0

        for name, customer, items, total, address, final_status in DEMO_ORDERS:
            existing = await session.exec(
                select(Order).where(
                    Order.restaurant_id == restaurant_ids[name],
                    Order.customer_name == customer,
                    Order.items_summary == items,
                )
            )
            if existing.first() is not None:
                continue

            order = await service.add_order(
                OrderCreate(
                    restaurant_id=restaurant_ids[name],
                    customer_name=customer,
                    items_summary=items,
                    total_price=total,
                    delivery_address=address,
                )
            )
            for status in ROUTES[final_status]:
                await service.update_order(order.id, {"status": status})
            added += 1

        return added


async def main() -> int:
    engine.echo = False  # keep the output readable
    print(f"Database: {engine.url.database} on {engine.url.host}")

    try:
        added = await seed_orders()
    except SeedError as error:
        print(error)
        return 1
    finally:
        await engine.dispose()

    print(f"Added {added} orders ({len(DEMO_ORDERS) - added} were already there).")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

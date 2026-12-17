from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlmodel import func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from backend.models.order import Order, OrderStatus
from backend.models.restaurant import Restaurant
from backend.schemas.order import OrderCreate
from backend.db.session import async_session

# For each status, the statuses an order is allowed to move to next
ALLOWED_STATUS_CHANGES: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.placed: {OrderStatus.preparing, OrderStatus.cancelled},
    OrderStatus.preparing: {OrderStatus.out_for_delivery, OrderStatus.cancelled},
    OrderStatus.out_for_delivery: {OrderStatus.delivered},
    OrderStatus.delivered: set(),
    OrderStatus.cancelled: set(),
}


class OrderService:
    def __init__(self, session: AsyncSession):
        self.session = session

    # Get an Order
    async def get_order(self, id: int) -> Order | None:
        return await self.session.get(Order, id)

    # Get order in new session
    async def get_order_in_session(self, id: int) -> Order | None:
        async with async_session() as session:
            return await session.get(Order, id)

    # latest Order
    async def get_latest(self) -> Order | None:
        # Querying orders, sort by timestamps descending, and get the absolute top row
        query = (
            select(Order).order_by(Order.created_at.desc()).limit(1)
        )

        # Executing the async query
        result = await self.session.exec(query)

        return result.first()

    # List Orders
    async def list_orders(self, 
    status: OrderStatus | None = None,
    restaurant_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    limit: int = 50,
    offset: int = 0
    ) -> list[Order]:
        statement = select(Order)

        if status is not None:
            statement = statement.where(Order.status == status)

        if restaurant_id is not None:
            statement = statement.where(Order.restaurant_id == restaurant_id)

        if min_price is not None:
            statement = statement.where(Order.total_price >= min_price)

        if max_price is not None:
            statement = statement.where(Order.total_price <= max_price)

        # Without a fixed order, LIMIT/OFFSET pages can repeat or skip rows
        statement = statement.order_by(Order.id).limit(limit).offset(offset)

        result = await self.session.exec(statement)

        return result.all()

    # Count Orders
    async def count_orders(self, restaurant_id: int | None = None) -> int:
        statement = select(func.count()).select_from(Order)

        if restaurant_id is not None:
            statement = statement.where(Order.restaurant_id == restaurant_id)

        result = await self.session.exec(statement)

        return result.one()

    # List Orders for Restaurant
    async def list_for_restaurant(self,
    restaurant_id: int,
    status=None,
    min_price=None,
    max_price=None,
    limit=50,
    offset=0
    ) -> list[Order]:
        return await self.list_orders(
            restaurant_id=restaurant_id,
            status=status,
            min_price=min_price,
            max_price=max_price,
            limit=limit,
            offset=offset
        )

    # Create an Order
    async def add_order(self, order_create: OrderCreate) -> Order:
        # Checking if Restaurant exists
        restaurant = await self.session.get(Restaurant, order_create.restaurant_id)

        if restaurant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Restaurant not found!"
            )

        if not restaurant.is_open:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Restuarant already closed!"
            )

        # Converting Pydantic data into an unpacked dictionary for the SQLAlchemy model
        new_order = Order(
            **order_create.model_dump(),
            status = OrderStatus.placed,
            estimated_delivery = datetime.now() + timedelta(minutes=35)  # noqa: DTZ005
        )

        # Adding the new object to the tracking session
        self.session.add(new_order)

        # Commiting and refreshing the DB
        await self.session.commit()
        await self.session.refresh(new_order)

        return new_order

    # Updating Order
    async def update_order(self, id: int, update_data: dict) -> Order:
        # Checking if the Order exist
        updated_order = await self.session.get(Order, id)

        if not updated_order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No such order exists!"
            )

        # If exists, then check if it's cancelled
        if updated_order.status == OrderStatus.cancelled:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot update a cancelled order!"
            )

        # A status can only move along the delivery flow (repeating it is fine)
        new_status = update_data.get("status")

        if new_status is not None and new_status != updated_order.status:
            if new_status not in ALLOWED_STATUS_CHANGES[updated_order.status]:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Cannot change an order from '{updated_order.status.value}' "
                        f"to '{new_status.value}'!"
                    )
                )

        # If all check passed, then we update order
        updated_order.sqlmodel_update(update_data)

        # Commit and refresh DB
        await self.session.commit()
        await self.session.refresh(updated_order)

        return updated_order

    # Delete Order
    async def delete_order(self, id: int) -> None:
        # Checking the status of the order
        deleted_order = await self.session.get(Order, id)

        if not deleted_order:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cannot delete an order that doesn't exist!"
            )

        if deleted_order.status == OrderStatus.out_for_delivery:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete an order that's already out for delivery!"
            )

        # Otherwise, we delete and commit
        await self.session.delete(deleted_order)
        await self.session.commit()


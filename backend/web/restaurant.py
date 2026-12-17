from fastapi import APIRouter, HTTPException, Path, Request, status

from backend.api.dependencies import OrderServiceDep, RestaurantServiceDep
from backend.web.pagination import PAGE_SIZE, Pager
from backend.web.template import templates

restaurant_router = APIRouter()


@restaurant_router.get("/restaurants")
async def list_restaurants(
	request: Request,
	service: RestaurantServiceDep,
	page: int = 1,
):
	pager = Pager.for_request(page, await service.count_restaurants())
	restaurants = await service.list_restaurants(limit=PAGE_SIZE, offset=pager.offset)
	return templates.TemplateResponse(
		request,
		"restaurants/list.html",
		{"restaurants": restaurants, "pager": pager},
	)


@restaurant_router.get("/restaurants/{id}")
async def restaurant_detail(
	request: Request,
	service: RestaurantServiceDep,
	order_service: OrderServiceDep,
	# Validate the path ID as a positive 32-bit signed integer (max 2^31 - 1) and prevents invalid IDs and database integer overflow errors before querying.
	id: int = Path(ge=1, le=2_147_483_647, description="Unique resource ID (must be a positive 32-bit signed integer)"),
	page: int = 1,
):
	restaurant = await service.get_restaurant(id)

	if restaurant is None:
		raise HTTPException(
			status_code=status.HTTP_404_NOT_FOUND,
			detail="Restaurant not found",
		)

	pager = Pager.for_request(page, await order_service.count_orders(restaurant_id=id))
	orders = await order_service.list_for_restaurant(
		id, limit=PAGE_SIZE, offset=pager.offset
	)
	return templates.TemplateResponse(
		request,
		"restaurants/detail.html",
		{"restaurant": restaurant, "orders": orders, "pager": pager},
	)


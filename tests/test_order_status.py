import pytest

FLOW = ["preparing", "out_for_delivery", "delivered"]


def set_status(client, order_id: int, status: str):
    return client.patch(f"/api/order/{order_id}", json={"status": status})


def current_status(client, order_id: int) -> str:
    return client.get(f"/api/order/{order_id}").json()["status"]


def advance(client, order_id: int, *statuses: str) -> None:
    for status in statuses:
        response = set_status(client, order_id, status)
        assert response.status_code == 200, response.text


@pytest.fixture
def order_id(make_restaurant, make_order) -> int:
    return make_order(make_restaurant())


def test_order_moves_through_the_whole_delivery_flow(client, order_id):
    advance(client, order_id, *FLOW)

    assert current_status(client, order_id) == "delivered"


@pytest.mark.parametrize(
    "route",
    [pytest.param([], id="placed"), pytest.param(["preparing"], id="preparing")],
)
def test_order_can_be_cancelled_before_it_leaves_the_restaurant(
    client, order_id, route
):
    advance(client, order_id, *route)

    assert set_status(client, order_id, "cancelled").status_code == 200


def test_repeating_the_current_status_is_allowed(client, order_id):
    assert set_status(client, order_id, "placed").status_code == 200


def test_address_can_change_without_touching_the_status(client, order_id):
    response = client.patch(
        f"/api/order/{order_id}", json={"delivery_address": "2 Side Street"}
    )

    assert response.status_code == 200
    assert response.json()["delivery_address"] == "2 Side Street"
    assert current_status(client, order_id) == "placed"


@pytest.mark.parametrize(
    ("route", "attempted"),
    [
        pytest.param(FLOW, "placed", id="delivered-back-to-placed"),
        pytest.param(FLOW, "cancelled", id="delivered-to-cancelled"),
        pytest.param([], "delivered", id="placed-skipping-ahead"),
        pytest.param(["preparing"], "placed", id="preparing-back-to-placed"),
        pytest.param(
            ["preparing", "out_for_delivery"],
            "cancelled",
            id="cancelling-while-out-for-delivery",
        ),
    ],
)
def test_invalid_status_change_is_rejected(client, order_id, route, attempted):
    advance(client, order_id, *route)
    status_before = route[-1] if route else "placed"

    response = set_status(client, order_id, attempted)

    assert response.status_code == 409
    assert current_status(client, order_id) == status_before


def test_cancelled_order_cannot_be_updated(client, order_id):
    advance(client, order_id, "cancelled")

    response = client.patch(
        f"/api/order/{order_id}", json={"delivery_address": "2 Side Street"}
    )

    assert response.status_code == 409

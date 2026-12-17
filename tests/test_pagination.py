import re

import pytest

PAGE_SIZE = 25
TOTAL = 60  # 25 + 25 + 10, so the last page is a partial one


def badge_total(html: str) -> int:
    return int(re.search(r'class="count">(\d+)<', html).group(1))


def order_rows(html: str) -> int:
    return html.count('data-status="')


def restaurant_rows(html: str) -> int:
    return html.count('class="row-link"')


@pytest.fixture
def busy_restaurant(make_restaurant, make_order) -> int:
    restaurant_id = make_restaurant()
    for n in range(1, TOTAL + 1):
        make_order(restaurant_id, customer_name=f"customer-{n:02d}")
    return restaurant_id


# --- list queries need a stable order, or LIMIT/OFFSET pages can overlap ---


@pytest.mark.parametrize(
    ("url", "table"),
    [("/api/order", '"order"'), ("/api/restaurant", "restaurant")],
)
def test_list_endpoint_sorts_its_rows(client, sql_statements, url, table):
    client.get(url)

    selects = [s for s in sql_statements if f"FROM {table}" in s]
    assert selects, "expected the endpoint to query the table"
    assert all("ORDER BY" in s for s in selects)


# --- the orders page ---


def test_orders_page_shows_the_real_total_but_only_one_page_of_rows(
    client, busy_restaurant
):
    html = client.get("/orders").text

    assert badge_total(html) == TOTAL
    assert order_rows(html) == PAGE_SIZE
    assert "customer-25" in html
    assert "customer-26" not in html
    assert 'href="?page=2"' in html


def test_orders_page_two_continues_where_page_one_stopped(client, busy_restaurant):
    html = client.get("/orders?page=2").text

    assert order_rows(html) == PAGE_SIZE
    assert "customer-26" in html
    assert "customer-50" in html
    assert "customer-25" not in html
    assert "customer-51" not in html


def test_last_orders_page_holds_the_remainder(client, busy_restaurant):
    html = client.get("/orders?page=3").text

    assert order_rows(html) == TOTAL - 2 * PAGE_SIZE
    assert 'href="?page=4"' not in html


@pytest.mark.parametrize(
    ("page", "expected_rows"),
    [
        pytest.param(999, TOTAL - 2 * PAGE_SIZE, id="past-the-end-shows-last-page"),
        pytest.param(0, PAGE_SIZE, id="zero-shows-first-page"),
        pytest.param(-3, PAGE_SIZE, id="negative-shows-first-page"),
    ],
)
def test_out_of_range_page_numbers_are_clamped(
    client, busy_restaurant, page, expected_rows
):
    response = client.get(f"/orders?page={page}")

    assert response.status_code == 200
    assert order_rows(response.text) == expected_rows


# --- the restaurant pages ---


def test_restaurants_page_shows_the_real_total_but_only_one_page_of_rows(
    client, make_restaurant
):
    for n in range(1, TOTAL + 1):
        make_restaurant(name=f"Restaurant {n:02d}")

    html = client.get("/restaurants").text

    assert badge_total(html) == TOTAL
    assert restaurant_rows(html) == PAGE_SIZE
    assert 'href="?page=2"' in html


def test_restaurant_detail_pages_its_orders(client, busy_restaurant):
    html = client.get(f"/restaurants/{busy_restaurant}").text

    assert badge_total(html) == TOTAL
    assert order_rows(html) == PAGE_SIZE
    assert 'href="?page=2"' in html

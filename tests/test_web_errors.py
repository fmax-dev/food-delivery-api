def is_html(response) -> bool:
    return "text/html" in response.headers["content-type"]


def is_json(response) -> bool:
    return "application/json" in response.headers["content-type"]


def test_missing_restaurant_page_is_an_html_404(client):
    response = client.get("/restaurants/9999")

    assert response.status_code == 404
    assert is_html(response)
    assert "Restaurant not found" in response.text
    assert 'class="site-header"' in response.text  # still wrapped in the site layout


def test_unknown_url_is_an_html_404(client):
    response = client.get("/no-such-page")

    assert response.status_code == 404
    assert is_html(response)


def test_malformed_restaurant_id_is_an_html_error_page(client):
    response = client.get("/restaurants/abc")

    assert response.status_code == 422
    assert is_html(response)


def test_api_not_found_stays_json(client):
    response = client.get("/api/restaurant/9999")

    assert response.status_code == 404
    assert is_json(response)
    assert response.json() == {"detail": "Restaurant doesn't exist!"}


def test_api_validation_errors_stay_json(client):
    response = client.get("/api/restaurant/abc")

    assert response.status_code == 422
    assert is_json(response)
    assert isinstance(response.json()["detail"], list)

import pytest


@pytest.mark.parametrize("url", ["/api/order", "/api/restaurant"])
def test_list_endpoint_answers_without_any_query_parameters(client, url):
    response = client.get(url)

    assert response.status_code == 200
    assert response.json() == []

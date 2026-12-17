import time

import pytest
import requests
import responses

from nwsl_data.client import (
    BASE_URL,
    TOKEN_URL,
    AccessDenied,
    AuthenticationError,
    ImpectClient,
    ImpectError,
    NotFound,
)

URL = f"{BASE_URL}/iterations"


@pytest.fixture(autouse=True)
def sleeps(monkeypatch):
    """Record each time.sleep duration instead of actually waiting."""
    recorded = []
    monkeypatch.setattr(time, "sleep", recorded.append)
    return recorded


@pytest.fixture
def client():
    # min_interval=0 turns off throttling, so `sleeps` only sees retry backoff
    return ImpectClient("user", "pass", min_interval=0)


def login_calls():
    return [c for c in responses.calls if c.request.url == TOKEN_URL]


def data_calls():
    return [c for c in responses.calls if c.request.method == "GET"]


@responses.activate
def test_token_is_fetched_once_and_reused(client):
    responses.add(responses.POST, TOKEN_URL, json={"access_token": "abc"})
    responses.add(responses.GET, f"{BASE_URL}/iterations", json={"data": [{"id": 1}]})
    responses.add(responses.GET, f"{BASE_URL}/iterations/1/matches", json={"data": [{"id": 10}]})

    assert client.get("iterations") == [{"id": 1}]
    assert client.get("iterations/1/matches") == [{"id": 10}]

    assert len(login_calls()) == 1
    # Both data requests carried the token from that single login
    assert [c.request.headers["Authorization"] for c in data_calls()] == ["Bearer abc"] * 2


@responses.activate
def test_bad_login_raises_authentication_error(client):
    responses.add(responses.POST, TOKEN_URL, status=401)

    # AuthenticationError and AccessDenied are sibling classes, so this
    # fails if a bad login is ever reported as a permissions problem
    with pytest.raises(AuthenticationError):
        client.get("iterations")

    # Login failed, so no data request should have been sent
    assert all(c.request.method == "POST" for c in responses.calls)


@responses.activate
def test_retries_after_429_then_succeeds(client, sleeps):
    responses.add(responses.POST, TOKEN_URL, json={"access_token": "abc"})
    # Registered responses for the same URL are served in order
    responses.add(responses.GET, URL, status=429)
    responses.add(responses.GET, URL, json={"data": [{"id": 1}]})

    assert client.get("iterations") == [{"id": 1}]
    assert len(data_calls()) == 2
    assert sleeps == [1]  # one backoff of 2**0 seconds


@responses.activate
def test_gives_up_after_max_retries_of_429(client, sleeps):
    responses.add(responses.POST, TOKEN_URL, json={"access_token": "abc"})
    # The last registered response repeats, so every GET gets a 429
    responses.add(responses.GET, URL, status=429)

    with pytest.raises(ImpectError, match="429"):
        client.get("iterations")

    # 1 first try + 5 retries (max_retries=5), backing off between each
    assert len(data_calls()) == 6
    assert sleeps == [1, 2, 4, 8, 16]


@responses.activate
def test_expired_token_logs_in_again_and_retries(client):
    responses.add(responses.POST, TOKEN_URL, json={"access_token": "old"})
    responses.add(responses.POST, TOKEN_URL, json={"access_token": "new"})
    responses.add(responses.GET, URL, status=401)
    responses.add(responses.GET, URL, json={"data": [{"id": 1}]})

    assert client.get("iterations") == [{"id": 1}]
    assert len(login_calls()) == 2
    assert [c.request.headers["Authorization"] for c in data_calls()] == [
        "Bearer old",
        "Bearer new",
    ]


@pytest.mark.parametrize(
    ("status", "error"),
    [(403, AccessDenied), (404, NotFound)],
)
@responses.activate
def test_403_and_404_raise_without_retrying(client, sleeps, status, error):
    responses.add(responses.POST, TOKEN_URL, json={"access_token": "abc"})
    responses.add(responses.GET, URL, status=status)

    with pytest.raises(error):
        client.get("iterations")

    # Retrying can't fix a missing resource or a missing licence
    assert len(data_calls()) == 1
    assert sleeps == []


@responses.activate
def test_429_waits_exactly_retry_after_seconds(client, sleeps):
    responses.add(responses.POST, TOKEN_URL, json={"access_token": "abc"})
    responses.add(responses.GET, URL, status=429, headers={"Retry-After": "3"})
    responses.add(responses.GET, URL, json={"data": [{"id": 1}]})

    assert client.get("iterations") == [{"id": 1}]
    # IMPECT's rule: wait the server's Retry-After, not our own backoff
    assert sleeps == [3]


@responses.activate
def test_second_401_raises_instead_of_looping(client):
    responses.add(responses.POST, TOKEN_URL, json={"access_token": "abc"})
    # Every GET returns 401, even after logging in again
    responses.add(responses.GET, URL, status=401)

    with pytest.raises(ImpectError, match="401"):
        client.get("iterations")

    # One login at the start plus one re-login, then it gives up
    assert len(login_calls()) == 2
    assert len(data_calls()) == 2


@responses.activate
def test_retries_after_503_then_succeeds(client, sleeps):
    responses.add(responses.POST, TOKEN_URL, json={"access_token": "abc"})
    responses.add(responses.GET, URL, status=503)
    responses.add(responses.GET, URL, json={"data": [{"id": 1}]})

    assert client.get("iterations") == [{"id": 1}]
    assert len(data_calls()) == 2
    assert sleeps == [1]


@responses.activate
def test_retries_after_dropped_connection_then_succeeds(client, sleeps):
    responses.add(responses.POST, TOKEN_URL, json={"access_token": "abc"})
    # Passing an exception as the body makes the request raise it
    responses.add(responses.GET, URL, body=requests.ConnectionError())
    responses.add(responses.GET, URL, json={"data": [{"id": 1}]})

    assert client.get("iterations") == [{"id": 1}]
    assert len(data_calls()) == 2
    assert sleeps == [1]

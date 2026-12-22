from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.config import get_auth_settings
from app.db import get_engine
from app.main import app, create_app


ROOT = Path(__file__).resolve().parents[1]
OWNER = "experiment-test-owner"
PASSWORD = "local-test-password"
EXPERIMENT = {
    "dataset": "test-cell-tracks",
    "model": "GraphSAGE",
    "seed": 11,
    "window_start": 26,
    "horizon": 50,
    "cells": 4,
    "ade_px": 43.42,
    "fde_px": 81.897,
    "graph_mode": "dynamic",
}


def disconnect():
    get_engine().dispose()
    get_engine.cache_clear()


@pytest.fixture
def migrated_database(tmp_path, monkeypatch):
    database_url = f"sqlite:///{tmp_path / 'experiments.sqlite'}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("APP_USERNAME", OWNER)
    monkeypatch.setenv("APP_PASSWORD", PASSWORD)
    monkeypatch.setenv("JWT_SECRET", "test-only-signing-key-for-experiment-tests")
    monkeypatch.setenv("ACCESS_TOKEN_MINUTES", "10")
    get_engine.cache_clear()
    get_auth_settings.cache_clear()
    try:
        command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
        yield
    finally:
        disconnect()
        get_auth_settings.cache_clear()


@pytest.fixture
def client(migrated_database):
    with TestClient(app) as api:
        yield api


def authorization(client, username=OWNER):
    response = client.post("/auth/token", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def post_experiment(client, headers, **values):
    data = {**EXPERIMENT, **values}
    response = client.post("/experiments", json=data, headers=headers)
    assert response.status_code == 201, response.text
    result = response.json()
    for key, value in data.items():
        assert result[key] == value
    return result


def test_info_and_openapi(client):
    response = client.get("/info")
    assert response.status_code == 200
    assert response.json()["name"] == "Living Tissue Dynamics"
    assert response.json()["scenario"] == "experiment-registry"
    assert client.get("/docs").status_code == 200
    spec = client.get("/openapi.json").json()["paths"]["/experiments"]["post"]
    assert spec["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    assert spec["responses"]["201"]["content"]["application/json"]["schema"]["$ref"]


def test_create_and_read_experiment(client):
    headers = authorization(client)
    record = post_experiment(client, headers)
    assert record["owner"] == OWNER
    assert isinstance(record["id"], int)
    response = client.get(f"/experiments/{record['id']}", headers=headers)
    assert response.status_code == 200
    assert response.json() == record


def test_invalid_experiment_returns_422_without_writing(client):
    headers = authorization(client)
    invalid = {**EXPERIMENT, "horizon": 0}
    assert client.post("/experiments", json=invalid, headers=headers).status_code == 422
    assert client.get("/experiments", headers=headers).json() == []


def test_pagination_filters_before_slicing(client):
    headers = authorization(client)
    matching_ids = []
    for seed, model in enumerate(["MLP", "GraphSAGE", "MLP", "GraphSAGE", "GraphSAGE"]):
        record = post_experiment(client, headers, model=model, seed=seed)
        if model == "GraphSAGE":
            matching_ids.append(record["id"])

    def page(offset, model="GraphSAGE"):
        response = client.get(
            "/experiments", params={"model": model, "limit": 2, "offset": offset}, headers=headers
        )
        assert response.status_code == 200
        return [row["id"] for row in response.json()]

    assert page(0) == matching_ids[:2]
    assert page(2) == matching_ids[2:]
    assert page(4) == []
    assert page(0, model="NoMatchingModel") == []


@pytest.mark.parametrize("params", [{"limit": 0}, {"limit": -2}, {"offset": -1}])
def test_invalid_pagination(client, params):
    assert client.get("/experiments", params=params, headers=authorization(client)).status_code == 422


def test_unauthorized_changes_and_restart(migrated_database):
    with TestClient(create_app()) as first:
        headers = authorization(first)
        record = post_experiment(first, headers)
        url = f"/experiments/{record['id']}"
        for invalid_headers in [{}, {"Authorization": "Bearer invalid"}]:
            denied_create = first.post("/experiments", json=EXPERIMENT, headers=invalid_headers)
            denied_delete = first.delete(url, headers=invalid_headers)
            assert denied_create.status_code == denied_delete.status_code == 401
            assert first.get("/experiments", headers=headers).json() == [record]

    disconnect()
    with TestClient(create_app()) as restarted:
        headers = authorization(restarted)
        assert restarted.get(url, headers=headers).json() == record
        deleted = restarted.delete(url, headers=headers)
        assert deleted.status_code == 204
        assert deleted.content == b""

    disconnect()
    with TestClient(create_app()) as after_delete:
        headers = authorization(after_delete)
        assert after_delete.get("/experiments", headers=headers).json() == []
        assert after_delete.get(url, headers=headers).status_code == 404
        assert after_delete.delete(url, headers=headers).status_code == 404


def test_authenticated_nonowner_cannot_delete(migrated_database, monkeypatch):
    with TestClient(create_app()) as first:
        record = post_experiment(first, authorization(first))
        url = f"/experiments/{record['id']}"

    # Эмулируем смену настроенного пользователя, сохраняя ту же базу.
    monkeypatch.setenv("APP_USERNAME", "another-test-user")
    get_auth_settings.cache_clear()
    with TestClient(create_app()) as other:
        rejected = other.delete(url, headers=authorization(other, "another-test-user"))
        assert rejected.status_code == 403

    monkeypatch.setenv("APP_USERNAME", OWNER)
    get_auth_settings.cache_clear()
    with TestClient(create_app()) as owner:
        result = owner.get(url, headers=authorization(owner))
        assert result.status_code == 200
        assert result.json() == record


def test_archive_import_is_idempotent_and_read_only(client):
    from sqlalchemy.orm import Session
    from app.seed import load_archive

    with Session(get_engine()) as session, session.begin():
        assert load_archive(session) == 45
    with Session(get_engine()) as session, session.begin():
        assert load_archive(session) == 0
    records = client.get("/experiments", params={"model": "No noise", "limit": 100}).json()
    assert len(records) == 9
    first = records[0]
    assert first["dataset"] == "Fluo-N2DH-SIM+"
    assert (first["seed"], first["window_start"], first["ade_px"], first["fde_px"]) == (11, 26, 43.42, 81.897)
    url = f"/experiments/{first['id']}"
    assert client.delete(url, headers=authorization(client)).status_code == 403
    assert client.get(url).json() == first


def test_validation_response_omits_submitted_credentials(client):
    response = client.post("/auth/token", json={"username": "", "password": "example-private-value"})
    assert response.status_code == 422
    assert all("input" not in issue for issue in response.json()["detail"])
    assert "example-private-value" not in response.text

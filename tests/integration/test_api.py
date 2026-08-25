import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_registry
from app.core.db import get_session
from app.main import app


@pytest_asyncio.fixture
async def client(session, registry):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_registry] = lambda: registry
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def test_end_to_end_distribution_flow(client):
    territory_id = (await client.post("/territories", json={"name": "emea"})).json()["id"]
    a = (await client.post("/nodes", json={"name": "a", "territory_id": territory_id})).json()
    b = (await client.post("/nodes", json={"name": "b", "territory_id": territory_id})).json()

    resp = await client.post(
        "/opportunities",
        json={
            "external_id": "SF-1",
            "territory_id": territory_id,
            "predicted_class": "WON",
            "revenue": "1000.00",
            "commission_rate": "0.1",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "DISTRIBUTED"
    assert body["commission"] == "100.00"
    assert body["assigned_node_id"] == a["id"]

    check = (await client.get("/admin/consistency-check")).json()
    assert check["consistent"] is True, check["drift"]


async def test_ingestion_without_revenue_stays_pooled(client):
    territory_id = (await client.post("/territories", json={"name": "apac"})).json()["id"]
    await client.post("/nodes", json={"name": "a", "territory_id": territory_id})

    body = (
        await client.post(
            "/opportunities",
            json={
                "external_id": "SF-NOQUOTE",
                "territory_id": territory_id,
                "predicted_class": "WON",
            },
        )
    ).json()

    # Null Amount from Salesforce is a valid unquoted state, not bad data.
    assert body["status"] == "POOLED"
    assert body["revenue"] is None
    assert body["assigned_node_id"] is None


async def test_ingestion_is_idempotent_on_external_id(client):
    territory_id = (await client.post("/territories", json={"name": "amer"})).json()["id"]
    await client.post("/nodes", json={"name": "a", "territory_id": territory_id})
    payload = {
        "external_id": "SF-DUP",
        "territory_id": territory_id,
        "predicted_class": "WON",
        "revenue": "1000.00",
        "commission_rate": "0.1",
    }

    first = (await client.post("/opportunities", json=payload)).json()
    second = (await client.post("/opportunities", json=payload)).json()

    assert first["id"] == second["id"]
    node = (await client.get(f"/nodes/{first['assigned_node_id']}")).json()
    assert node["gained_commission_won"] == "100.00"  # not double-counted


async def test_revenue_without_rate_is_rejected(client):
    territory_id = (await client.post("/territories", json={"name": "eu"})).json()["id"]
    resp = await client.post(
        "/opportunities",
        json={
            "external_id": "SF-BAD",
            "territory_id": territory_id,
            "predicted_class": "WON",
            "revenue": "1000.00",
        },
    )
    assert resp.status_code == 422


async def test_distribution_to_empty_territory_returns_409(client):
    territory_id = (await client.post("/territories", json={"name": "empty"})).json()["id"]
    resp = await client.post(
        "/opportunities",
        json={
            "external_id": "SF-ORPHAN",
            "territory_id": territory_id,
            "predicted_class": "WON",
            "revenue": "1000.00",
            "commission_rate": "0.1",
        },
    )
    assert resp.status_code == 409


async def test_node_deletion_endpoint_reports_reassignments(client):
    territory_id = (await client.post("/territories", json={"name": "japan"})).json()["id"]
    a = (await client.post("/nodes", json={"name": "a", "territory_id": territory_id})).json()
    b = (await client.post("/nodes", json={"name": "b", "territory_id": territory_id})).json()
    opp = (
        await client.post(
            "/opportunities",
            json={
                "external_id": "SF-M",
                "territory_id": territory_id,
                "predicted_class": "WON",
                "revenue": "1000.00",
                "commission_rate": "0.1",
            },
        )
    ).json()

    result = (await client.delete(f"/nodes/{a['id']}")).json()

    assert result["reassigned_opportunity_ids"] == [opp["id"]]
    moved = (await client.get(f"/opportunities/{opp['id']}")).json()
    assert moved["assigned_node_id"] == b["id"]
    assert (await client.delete(f"/nodes/{a['id']}")).status_code == 409

    check = (await client.get("/admin/consistency-check")).json()
    assert check["consistent"] is True, check["drift"]


async def test_predicted_class_flip_endpoint(client):
    territory_id = (await client.post("/territories", json={"name": "latam"})).json()["id"]
    a = (await client.post("/nodes", json={"name": "a", "territory_id": territory_id})).json()
    opp = (
        await client.post(
            "/opportunities",
            json={
                "external_id": "SF-F",
                "territory_id": territory_id,
                "predicted_class": "WON",
                "revenue": "1000.00",
                "commission_rate": "0.1",
            },
        )
    ).json()

    flipped = (
        await client.patch(
            f"/opportunities/{opp['id']}/predicted-class",
            json={"predicted_class": "LOST"},
        )
    ).json()

    assert flipped["predicted_class"] == "LOST"
    node = (await client.get(f"/nodes/{a['id']}")).json()
    assert node["gained_commission_won"] == "0.00"
    assert node["gained_commission_lost"] == "100.00"

    check = (await client.get("/admin/consistency-check")).json()
    assert check["consistent"] is True, check["drift"]


async def test_unknown_ids_return_404(client):
    missing = "00000000-0000-0000-0000-000000000000"
    assert (await client.get(f"/nodes/{missing}")).status_code == 404
    assert (await client.get(f"/opportunities/{missing}")).status_code == 404
    assert (await client.get(f"/territories/{missing}")).status_code == 404


async def test_admin_login_and_dashboard(client):
    login = await client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin"}
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "admin"

    dashboard = await client.get(
        "/api/dashboard", headers={"Authorization": f"Bearer {token}"}
    )
    assert dashboard.status_code == 200
    assert "territories" in dashboard.json()
    assert "reps" in dashboard.json()


async def test_register_rep_login_and_access_scope(client):
    login = await client.post(
        "/api/auth/login", json={"username": "admin", "password": "admin"}
    )
    token = login.json()["access_token"]
    territory_id = (await client.post("/territories", json={"name": "auth-scope"})).json()[
        "id"
    ]

    created = await client.post(
        "/api/auth/register",
        headers={"Authorization": f"Bearer {token}"},
        json={"rep_name": "Scope Rep", "territory_id": territory_id},
    )
    assert created.status_code == 200
    payload = created.json()

    rep_login = await client.post(
        "/api/auth/login",
        json={"username": payload["username"], "password": payload["generated_password"]},
    )
    assert rep_login.status_code == 200
    rep_token = rep_login.json()["access_token"]

    own = await client.get(
        f"/api/reps/{payload['rep_id']}/dashboard",
        headers={"Authorization": f"Bearer {rep_token}"},
    )
    assert own.status_code == 200

    other_territory = (
        await client.post("/territories", json={"name": "other-scope"})
    ).json()["id"]
    other = await client.post(
        "/api/auth/register",
        headers={"Authorization": f"Bearer {token}"},
        json={"rep_name": "Other Rep", "territory_id": other_territory},
    )
    other_rep_id = other.json()["rep_id"]

    forbidden = await client.get(
        f"/api/reps/{other_rep_id}/dashboard",
        headers={"Authorization": f"Bearer {rep_token}"},
    )
    assert forbidden.status_code == 403

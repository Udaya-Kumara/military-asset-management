import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from extensions import db
from models.base import Base
from models.user import User


@pytest.fixture()
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    with app.app_context():
        a, b = Base(name="A", location="x"), Base(name="B", location="y")
        db.session.add_all([a, b])
        db.session.commit()
        for name, role, base in [("adm", "Admin", None), ("cmd", "Base Commander", a.id),
                                 ("log", "Logistics Officer", a.id), ("cmdb", "Base Commander", b.id)]:
            db.session.add(User(username=name, role=role, base_id=base,
                                password=generate_password_hash("password1")))
        db.session.commit()
    return app.test_client()


def auth(client, name):
    r = client.post("/api/login", json={"username": name, "password": "password1"})
    return {"Authorization": "Bearer " + r.get_json()["access_token"]}


def make_asset(client, qty=10, base_id=1):
    r = client.post("/api/assets", headers=auth(client, "adm"),
                    json={"name": "Rifle", "equipment_type": "Weapon", "quantity": qty, "base_id": base_id})
    assert r.status_code == 201
    return r.get_json()["id"]


def test_login_and_bad_body(client):
    assert client.post("/api/login", json={"username": "adm", "password": "x"}).status_code == 401
    assert client.post("/api/login").status_code == 400


def test_roles_enforced(client):
    r = client.post("/api/assets", headers=auth(client, "cmd"),
                    json={"name": "x", "equipment_type": "y", "base_id": 1})
    assert r.status_code == 403


def test_purchase_validates_and_updates_stock(client):
    aid = make_asset(client)
    h = auth(client, "log")
    assert client.post("/api/purchases", headers=h, json={"asset_id": aid, "quantity": -5}).status_code == 400
    assert client.post("/api/purchases", headers=h, json={"asset_id": aid, "quantity": 5}).status_code == 201
    assert client.get("/api/assets", headers=h).get_json()[0]["quantity"] == 15


def test_other_base_blocked(client):
    aid = make_asset(client)
    r = client.post("/api/expenditures", headers=auth(client, "cmdb"),
                    json={"asset_id": aid, "quantity": 1, "reason": "x"})
    assert r.status_code == 403


def test_transfer_and_dashboard(client):
    aid = make_asset(client, qty=10)
    h = auth(client, "log")
    assert client.post("/api/transfers", headers=h, json={"asset_id": aid, "to_base_id": 2, "quantity": 20}).status_code == 400
    assert client.post("/api/transfers", headers=h, json={"asset_id": aid, "to_base_id": 2, "quantity": 4}).status_code == 201
    a = client.get("/api/dashboard?base_id=1", headers=auth(client, "adm")).get_json()
    b = client.get("/api/dashboard?base_id=2", headers=auth(client, "adm")).get_json()
    assert (a["transfer_out"], a["closing_balance"], a["opening_balance"]) == (4, 6, 10)
    assert (b["transfer_in"], b["closing_balance"], b["opening_balance"]) == (4, 4, 0)


def test_assignment_checks_user_and_stock(client):
    aid = make_asset(client, qty=3)
    h = auth(client, "cmd")
    assert client.post("/api/assignments", headers=h, json={"asset_id": aid, "user_id": 999, "quantity": 1}).status_code == 404
    assert client.post("/api/assignments", headers=h, json={"asset_id": aid, "user_id": 3, "quantity": 9}).status_code == 400
    assert client.post("/api/assignments", headers=h, json={"asset_id": aid, "user_id": 3, "quantity": 2}).status_code == 201


def stock(client):
    return client.get("/api/assets", headers=auth(client, "adm")).get_json()[0]["quantity"]


def test_void_purchase_reverses_stock(client):
    aid = make_asset(client, qty=10)
    pid = client.post("/api/purchases", headers=auth(client, "log"), json={"asset_id": aid, "quantity": 5}).get_json()["id"]
    assert stock(client) == 15
    adm = auth(client, "adm")
    assert client.post("/api/purchases/%d/void" % pid, headers=adm, json={"reason": "typo"}).status_code == 200
    assert stock(client) == 10
    assert client.post("/api/purchases/%d/void" % pid, headers=adm, json={"reason": "again"}).status_code == 409


def test_void_blocked_if_stock_used_and_admin_only(client):
    aid = make_asset(client, qty=10)
    pid = client.post("/api/purchases", headers=auth(client, "log"), json={"asset_id": aid, "quantity": 5}).get_json()["id"]
    client.post("/api/expenditures", headers=auth(client, "cmd"), json={"asset_id": aid, "quantity": 12, "reason": "use"})
    assert client.post("/api/purchases/%d/void" % pid, headers=auth(client, "adm"), json={"reason": "x"}).status_code == 400
    assert client.post("/api/purchases/%d/void" % pid, headers=auth(client, "log"), json={"reason": "x"}).status_code == 403


def test_dashboard_ignores_voided(client):
    aid = make_asset(client, qty=10)
    pid = client.post("/api/purchases", headers=auth(client, "log"), json={"asset_id": aid, "quantity": 5}).get_json()["id"]
    client.post("/api/purchases/%d/void" % pid, headers=auth(client, "adm"), json={"reason": "typo"})
    d = client.get("/api/dashboard", headers=auth(client, "adm")).get_json()
    assert (d["purchases"], d["opening_balance"], d["closing_balance"]) == (0, 10, 10)


def test_change_password(client):
    h = auth(client, "log")
    assert client.post("/api/change-password", headers=h, json={"current_password": "nope", "new_password": "newpass123"}).status_code == 403
    assert client.post("/api/change-password", headers=h, json={"current_password": "password1", "new_password": "newpass123"}).status_code == 200
    assert client.post("/api/login", json={"username": "log", "password": "newpass123"}).status_code == 200


def test_login_rate_limit(client):
    for _ in range(5):
        assert client.post("/api/login", json={"username": "ghost", "password": "x"}).status_code == 401
    assert client.post("/api/login", json={"username": "ghost", "password": "x"}).status_code == 429


def test_pagination_headers(client):
    adm = auth(client, "adm")
    for i in range(3):
        client.post("/api/assets", headers=adm, json={"name": "Item%d" % i, "equipment_type": "T", "base_id": 1})
    r = client.get("/api/assets?page=1&per_page=2", headers=adm)
    assert len(r.get_json()) == 2 and r.headers["X-Total-Count"] == "3"
    assert len(client.get("/api/assets?page=2&per_page=2", headers=adm).get_json()) == 1
    assert len(client.get("/api/assets", headers=adm).get_json()) == 3  # no params: everything


def test_password_reset_flow(client, monkeypatch):
    sent = []
    monkeypatch.setattr("routes.reset.send_mail", lambda to, subject, body: sent.append((to, body)))
    r = client.post("/api/users", headers=auth(client, "adm"),
                    json={"username": "zed", "password": "password1", "role": "Admin", "email": "Zed@Example.com"})
    assert r.status_code == 201
    assert client.post("/api/forgot-password", json={"identifier": "nobody"}).status_code == 200
    assert sent == []  # unknown account: same reply, no email
    assert client.post("/api/forgot-password", json={"identifier": "zed@example.com"}).status_code == 200
    to, mail_body = sent[0]
    token = mail_body.split("#reset=")[1].split()[0]
    assert to == "zed@example.com"
    assert client.post("/api/reset-password", json={"token": token, "new_password": "short"}).status_code == 400
    assert client.post("/api/reset-password", json={"token": token, "new_password": "brandnew99"}).status_code == 200
    assert client.post("/api/login", json={"username": "zed", "password": "brandnew99"}).status_code == 200
    assert client.post("/api/reset-password", json={"token": token, "new_password": "another999"}).status_code == 400  # single use


def test_security_headers(client):
    r = client.get("/")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]

import os
from datetime import date, timedelta

# Use isolated SQLite test database before importing app modules
os.environ["DATABASE_URL"] = "sqlite:///./test_camp_catering.db"
os.environ["APP_ENV"] = "test"

import pytest
from fastapi.testclient import TestClient

from app.db.session import Base, SessionLocal, engine
from app.db.seed import seed_all
from app.main import app


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_all(db)
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists("test_camp_catering.db"):
        os.remove("test_camp_catering.db")


client = TestClient(app)


def _login(email: str, password: str = "password123") -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()


def _auth_headers(email: str, password: str = "password123") -> dict:
    tokens = _login(email, password)
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def test_auth_refresh_and_readable_422_error():
    # Verify readable 422 string detail from centralized exception handler
    bad = client.post("/api/v1/auth/login", json={})
    assert bad.status_code == 422
    assert isinstance(bad.json()["detail"], str)
    assert "Email" in bad.json()["detail"]

    tokens = _login("employee@mining.co.id")
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "employee@mining.co.id"

    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert rotated.status_code == 200
    # Old token should now fail
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert reused.status_code == 401


def test_seeder_idempotency():
    db = SessionLocal()
    try:
        seed_all(db)
        seed_all(db)
    finally:
        db.close()
    headers = _auth_headers("admin@mining.co.id")
    rooms = client.get("/api/v1/masters/rooms", headers=headers)
    assert rooms.status_code == 200
    assert rooms.json()["total"] == 8


def test_mess_booking_capacity_checkin_and_checkout():
    emp_h = _auth_headers("employee@mining.co.id")
    camp_h = _auth_headers("camp.admin@mining.co.id")

    # Find single-bed room A-101
    rooms = client.get("/api/v1/masters/rooms", params={"search": "A-101"}, headers=camp_h).json()["items"]
    assert len(rooms) == 1
    room_a101 = rooms[0]
    assert room_a101["bed_capacity"] == 1

    arr = (date.today() + timedelta(days=5)).isoformat()
    out = (date.today() + timedelta(days=10)).isoformat()

    # Employee creates mess booking
    r1 = client.post(
        "/api/v1/mess",
        headers=emp_h,
        json={
            "preferred_room_type": "SINGLE",
            "purpose": "ROSTER_ON",
            "arrival_date": arr,
            "arrival_time": "09:15",
            "checkout_date": out,
            "checkout_time": "11:00",
            "notes": "Arriving on morning charter",
        },
    )
    assert r1.status_code == 201, r1.text
    b1 = r1.json()
    assert b1["status"] == "PENDING"

    # Employee cannot approve own booking
    forbid = client.post(f"/api/v1/mess/{b1['id']}/approve", headers=emp_h, json={"room_id": room_a101["id"]})
    assert forbid.status_code == 403

    # Camp Admin approves & assigns A-101
    app1 = client.post(
        f"/api/v1/mess/{b1['id']}/approve",
        headers=camp_h,
        json={"room_id": room_a101["id"], "admin_notes": "Assigned A-101"},
    )
    assert app1.status_code == 200, app1.text
    assert app1.json()["status"] == "APPROVED"

    # Second booking overlapping same dates cannot be assigned to full 1-bed A-101
    mech_h = _auth_headers("mechanic@mining.co.id")
    r2 = client.post(
        "/api/v1/mess",
        headers=mech_h,
        json={
            "preferred_room_type": "SINGLE",
            "purpose": "ROSTER_ON",
            "arrival_date": arr,
            "arrival_time": "10:00",
            "checkout_date": out,
            "checkout_time": "12:00",
        },
    )
    assert r2.status_code == 201
    b2 = r2.json()
    conflict = client.post(
        f"/api/v1/mess/{b2['id']}/approve",
        headers=camp_h,
        json={"room_id": room_a101["id"]},
    )
    assert conflict.status_code == 409

    # Check-in & Check-out b1
    ci = client.post(f"/api/v1/mess/{b1['id']}/check-in", headers=camp_h, json={})
    assert ci.status_code == 200
    assert ci.json()["status"] == "CHECKED_IN"

    co = client.post(f"/api/v1/mess/{b1['id']}/check-out", headers=camp_h, json={})
    assert co.status_code == 200
    assert co.json()["status"] == "CHECKED_OUT"


def test_catering_shift_meal_booking_duplicate_guard_and_kitchen_export():
    emp_h = _auth_headers("employee@mining.co.id")
    camp_h = _auth_headers("camp.admin@mining.co.id")

    cps = client.get("/api/v1/masters/catering-points", headers=emp_h).json()["items"]
    pit_cp = cps[0]
    target_date = (date.today() + timedelta(days=3)).isoformat()

    res = client.post(
        "/api/v1/catering",
        headers=emp_h,
        json={
            "meal_date": target_date,
            "booking_time": "06:30",
            "shift": "SHIFT_2",
            "meal_slot": "SUPPER",
            "menu_type": "HALAL_SPECIAL",
            "quantity": 1,
            "catering_point_id": pit_cp["id"],
            "notes": "No chili",
        },
    )
    assert res.status_code == 201, res.text
    order = res.json()

    # Duplicate personal booking for same date/shift/slot is rejected with 409
    dup = client.post(
        "/api/v1/catering",
        headers=emp_h,
        json={
            "meal_date": target_date,
            "booking_time": "06:45",
            "shift": "SHIFT_2",
            "meal_slot": "SUPPER",
            "menu_type": "REGULAR",
            "quantity": 1,
            "catering_point_id": pit_cp["id"],
        },
    )
    assert dup.status_code == 409

    # Camp Admin confirms & delivers
    conf = client.patch(
        f"/api/v1/catering/{order['id']}/status",
        headers=camp_h,
        json={"status": "CONFIRMED", "kitchen_notes": "Packed in thermal box"},
    )
    assert conf.status_code == 200
    assert conf.json()["status"] == "CONFIRMED"

    summary = client.get("/api/v1/catering/kitchen-summary", params={"meal_date": target_date}, headers=camp_h)
    assert summary.status_code == 200
    assert summary.json()["total_boxes"] >= 1

    csv_res = client.get("/api/v1/catering/export", params={"meal_date": target_date}, headers=camp_h)
    assert csv_res.status_code == 200
    assert "Order Number" in csv_res.text


def test_light_vehicle_lifecycle_odometer_validation_and_return():
    emp_h = _auth_headers("employee@mining.co.id")
    disp_h = _auth_headers("fleet.dispatch@mining.co.id")

    # Find AVAILABLE vehicle LV-02
    vehs = client.get("/api/v1/masters/vehicles", params={"search": "LV-02"}, headers=disp_h).json()["items"]
    lv02 = vehs[0]
    assert lv02["status"] == "AVAILABLE"
    start_odo = lv02["current_odometer"]

    use_d = (date.today() + timedelta(days=2)).isoformat()
    create_res = client.post(
        "/api/v1/vehicles",
        headers=emp_h,
        json={
            "vehicle_id": lv02["id"],
            "usage_date": use_d,
            "start_time": "07:30",
            "expected_return_date": use_d,
            "expected_return_time": "16:00",
            "destination": "Pit South Exploration",
            "purpose": "Geology core sampling transport",
            "passenger_count": 3,
            "driver_name": "Andi Pratama",
        },
    )
    assert create_res.status_code == 201, create_res.text
    vb = create_res.json()

    # Approve
    ap = client.post(
        f"/api/v1/vehicles/{vb['id']}/approve",
        headers=disp_h,
        json={"vehicle_id": lv02["id"], "dispatcher_notes": "Check 4WD engagement"},
    )
    assert ap.status_code == 200
    assert ap.json()["status"] == "APPROVED"

    # Dispatch with invalid lower odometer rejected
    bad_disp = client.post(
        f"/api/v1/vehicles/{vb['id']}/dispatch",
        headers=disp_h,
        json={"odometer_start": start_odo - 10, "fuel_out_pct": 85},
    )
    assert bad_disp.status_code == 400

    # Valid dispatch
    disp = client.post(
        f"/api/v1/vehicles/{vb['id']}/dispatch",
        headers=disp_h,
        json={"odometer_start": start_odo + 5, "fuel_out_pct": 85},
    )
    assert disp.status_code == 200
    assert disp.json()["status"] == "DISPATCHED"

    # Return with odometer_end < odometer_start rejected
    bad_ret = client.post(
        f"/api/v1/vehicles/{vb['id']}/return",
        headers=disp_h,
        json={"odometer_end": start_odo, "fuel_in_pct": 60, "return_condition": "GOOD"},
    )
    assert bad_ret.status_code == 400

    # Valid return updates vehicle odometer & sets status back to AVAILABLE
    ret = client.post(
        f"/api/v1/vehicles/{vb['id']}/return",
        headers=disp_h,
        json={"odometer_end": start_odo + 65, "fuel_in_pct": 65, "return_condition": "GOOD"},
    )
    assert ret.status_code == 200
    assert ret.json()["distance_km"] == 60.0
    assert ret.json()["status"] == "RETURNED"

    lv02_after = client.get("/api/v1/masters/vehicles", params={"search": "LV-02"}, headers=disp_h).json()["items"][0]
    assert lv02_after["status"] == "AVAILABLE"
    assert lv02_after["current_odometer"] == start_odo + 65


def test_admin_edit_user_change_password_and_analytics():
    admin_h = _auth_headers("admin@mining.co.id")
    # Analytics overview
    ov = client.get("/api/v1/analytics/overview", headers=admin_h)
    assert ov.status_code == 200
    data = ov.json()
    assert data["kpis"]["total_beds"] > 0
    assert data["kpis"]["lv_total"] >= 5

    # Edit user + change password revokes old refresh token
    emp_tokens = _login("mechanic@mining.co.id")
    users = client.get("/api/v1/users", params={"search": "mechanic@mining.co.id"}, headers=admin_h).json()["items"]
    target = users[0]

    upd = client.patch(
        f"/api/v1/users/{target['id']}",
        headers=admin_h,
        json={"full_name": "Rizky Ramadhan Sr.", "password": "newpassword123"},
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Rizky Ramadhan Sr."

    # Old refresh token revoked
    revoked = client.post("/api/v1/auth/refresh", json={"refresh_token": emp_tokens["refresh_token"]})
    assert revoked.status_code == 401

    # New password works
    new_login = _login("mechanic@mining.co.id", "newpassword123")
    assert "access_token" in new_login

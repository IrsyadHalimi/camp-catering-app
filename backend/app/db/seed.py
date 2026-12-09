from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    CampBlock,
    CateringPoint,
    Department,
    LightVehicle,
    MealBooking,
    MessBooking,
    MessRoom,
    Permission,
    Role,
    RolePermission,
    Site,
    User,
    UserRole,
    VehicleBooking,
)

PERMISSIONS = [
    ("*", "Full System Administrator access"),
    ("dashboard:view", "View Camp, Catering & LV analytics dashboard"),
    ("mess:book", "Submit mess room booking requests for site arrival"),
    ("mess:view_all", "View all mess room bookings across site"),
    ("mess:manage", "Approve mess bookings, assign rooms, check-in & check-out"),
    ("catering:book", "Book shift meal boxes"),
    ("catering:view_all", "View all shift meal box orders and kitchen prep summary"),
    ("catering:manage", "Confirm, deliver, and manage daily shift catering orders"),
    ("vehicle:book", "Submit Light Vehicle (LV) borrowing requests"),
    ("vehicle:view_all", "View all Light Vehicle bookings"),
    ("vehicle:manage", "Approve, dispatch, and record returns for Light Vehicles"),
    ("master:manage", "Manage sites, camp blocks, rooms, catering points & LV fleet"),
    ("rbac:manage", "Manage users, passwords, dynamic roles & permissions"),
]

ROLES = {
    "ADMIN": {
        "name": "System Administrator",
        "description": "Full access to all camp, catering, fleet, user, and RBAC settings",
        "permissions": ["*"],
    },
    "HRGA_MANAGER": {
        "name": "HRGA Manager",
        "description": "Oversight of mess occupancy, shift catering, LV fleet, and staff accounts",
        "permissions": [
            "dashboard:view",
            "mess:book",
            "mess:view_all",
            "mess:manage",
            "catering:book",
            "catering:view_all",
            "catering:manage",
            "vehicle:book",
            "vehicle:view_all",
            "vehicle:manage",
            "master:manage",
            "rbac:manage",
        ],
    },
    "CAMP_ADMIN": {
        "name": "Camp & Catering Officer",
        "description": "Manages mess room allocations, guest check-in/out, and shift meal boxes",
        "permissions": [
            "dashboard:view",
            "mess:book",
            "mess:view_all",
            "mess:manage",
            "catering:book",
            "catering:view_all",
            "catering:manage",
            "vehicle:book",
            "master:manage",
        ],
    },
    "FLEET_DISPATCHER": {
        "name": "LV Fleet Dispatcher",
        "description": "Manages Light Vehicle (LV) availability, approvals, dispatch & returns",
        "permissions": [
            "dashboard:view",
            "mess:book",
            "catering:book",
            "vehicle:book",
            "vehicle:view_all",
            "vehicle:manage",
            "master:manage",
        ],
    },
    "EMPLOYEE": {
        "name": "Site Employee",
        "description": "Requests mess rooms on site arrival, shift meal boxes, and LV trips",
        "permissions": ["mess:book", "catering:book", "vehicle:book"],
    },
}


def seed_all(db: Session) -> None:
    # 1. Permissions
    perm_map: dict[str, Permission] = {}
    for code, desc in PERMISSIONS:
        perm = db.query(Permission).filter(Permission.code == code).first()
        if not perm:
            perm = Permission(code=code, description=desc)
            db.add(perm)
            db.flush()
        perm_map[code] = perm

    # 2. Roles & RolePermissions
    role_map: dict[str, Role] = {}
    for code, cfg in ROLES.items():
        role = db.query(Role).filter(Role.code == code).first()
        if not role:
            role = Role(code=code, name=cfg["name"], description=cfg["description"], is_system=True)
            db.add(role)
            db.flush()
        role_map[code] = role
        for pcode in cfg["permissions"]:
            perm = perm_map[pcode]
            exists = (
                db.query(RolePermission)
                .filter(RolePermission.role_id == role.id, RolePermission.permission_id == perm.id)
                .first()
            )
            if not exists:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    # 3. Sites & Departments
    sites_data = [
        ("SITE-KTN", "Pit Kutai North", "East Kalimantan"),
        ("SITE-SGT", "Sangatta Base Camp", "East Kalimantan"),
    ]
    site_map: dict[str, Site] = {}
    for code, name, region in sites_data:
        obj = db.query(Site).filter(Site.code == code).first()
        if not obj:
            obj = Site(code=code, name=name, region=region)
            db.add(obj)
            db.flush()
        site_map[code] = obj

    depts_data = [
        ("OPS", "Mining Operations"),
        ("MNT", "Plant & Maintenance"),
        ("HSE", "Health Safety & Environment"),
        ("HRGA", "HR & General Affairs"),
    ]
    dept_map: dict[str, Department] = {}
    for code, name in depts_data:
        obj = db.query(Department).filter(Department.code == code).first()
        if not obj:
            obj = Department(code=code, name=name)
            db.add(obj)
            db.flush()
        dept_map[code] = obj

    # 4. Users
    default_pw = hash_password("password123")
    users_data = [
        ("ADM-001", "System Administrator", "admin@mining.co.id", "0811-500-001", "SITE-KTN", "HRGA", "ADMIN"),
        ("HRGA-001", "Hendra Wijaya", "hrga@mining.co.id", "0811-500-002", "SITE-KTN", "HRGA", "HRGA_MANAGER"),
        ("CMP-001", "Siti Rahmawati", "camp.admin@mining.co.id", "0811-500-003", "SITE-KTN", "HRGA", "CAMP_ADMIN"),
        ("FLT-001", "Budi Santoso", "fleet.dispatch@mining.co.id", "0811-500-004", "SITE-KTN", "HRGA", "FLEET_DISPATCHER"),
        ("EMP-101", "Andi Pratama", "employee@mining.co.id", "0811-500-005", "SITE-KTN", "OPS", "EMPLOYEE"),
        ("EMP-102", "Rizky Ramadhan", "mechanic@mining.co.id", "0811-500-006", "SITE-KTN", "MNT", "EMPLOYEE"),
    ]
    user_map: dict[str, User] = {}
    for emp_code, full_name, email, phone, s_code, d_code, r_code in users_data:
        u = db.query(User).filter(User.email == email).first()
        if not u:
            u = User(
                employee_code=emp_code,
                full_name=full_name,
                email=email,
                phone=phone,
                password_hash=default_pw,
                site_id=site_map[s_code].id,
                department_id=dept_map[d_code].id,
                is_active=True,
            )
            db.add(u)
            db.flush()
        user_map[email] = u
        role = role_map[r_code]
        if not db.query(UserRole).filter(UserRole.user_id == u.id, UserRole.role_id == role.id).first():
            db.add(UserRole(user_id=u.id, role_id=role.id, scope_site_id=u.site_id))

    # 5. Camp Blocks & Mess Rooms
    blocks_data = [
        ("BLK-A", "Block A — Senior Staff Mess", "SITE-KTN", "STAFF", "Single & VIP rooms with private bathroom and Wi-Fi"),
        ("BLK-B", "Block B — Operator & Crew Mess", "SITE-KTN", "ALL", "2-bed and 4-bed roster rooms near dining hall"),
        ("BLK-C", "Block C — Visitor & Contractor Mess", "SITE-KTN", "VISITOR", "Short-stay rooms for site visitors and trainers"),
    ]
    block_map: dict[str, CampBlock] = {}
    for code, name, s_code, group, desc in blocks_data:
        b = db.query(CampBlock).filter(CampBlock.code == code).first()
        if not b:
            b = CampBlock(
                code=code,
                name=name,
                site_id=site_map[s_code].id,
                occupancy_group=group,
                description=desc,
            )
            db.add(b)
            db.flush()
        block_map[code] = b

    rooms_data = [
        ("A-101", "BLK-A", "SINGLE", 1, "Floor 1", "AC, En-suite Bath, Desk, Wi-Fi"),
        ("A-102", "BLK-A", "VIP", 1, "Floor 1", "AC, En-suite Bath, TV, Mini Fridge, Wi-Fi"),
        ("A-103", "BLK-A", "SINGLE", 1, "Floor 2", "AC, En-suite Bath, Desk, Wi-Fi"),
        ("B-201", "BLK-B", "SHARED_2", 2, "Floor 1", "AC, 2 Single Beds, Locker, Wi-Fi"),
        ("B-202", "BLK-B", "SHARED_2", 2, "Floor 1", "AC, 2 Single Beds, Locker, Wi-Fi"),
        ("B-203", "BLK-B", "SHARED_4", 4, "Floor 2", "AC, 4 Beds, Individual Lockers"),
        ("C-301", "BLK-C", "SHARED_2", 2, "Floor 1", "AC, 2 Beds, Visitor Kit"),
        ("C-302", "BLK-C", "SINGLE", 1, "Floor 1", "AC, En-suite Bath, Work Desk"),
    ]
    room_map: dict[str, MessRoom] = {}
    for r_no, b_code, r_type, cap, floor, fac in rooms_data:
        b = block_map[b_code]
        r = db.query(MessRoom).filter(MessRoom.block_id == b.id, MessRoom.room_number == r_no).first()
        if not r:
            r = MessRoom(
                room_number=r_no,
                block_id=b.id,
                room_type=r_type,
                bed_capacity=cap,
                floor=floor,
                status="AVAILABLE",
                facilities=fac,
            )
            db.add(r)
            db.flush()
        room_map[r_no] = r

    # 6. Catering Drop Points
    cp_data = [
        ("CP-DINING", "Main Camp Dining Hall", "SITE-KTN", "Central mess dining hall & pickup counter"),
        ("CP-PIT-N", "Pit North Crew Shelter", "SITE-KTN", "Active pit shift meal box delivery point"),
        ("CP-WS01", "Main Workshop Bay", "SITE-KTN", "Heavy equipment workshop meal drop point"),
        ("CP-OFFICE", "Site Admin Office", "SITE-KTN", "Site management & HRGA office"),
    ]
    cp_map: dict[str, CateringPoint] = {}
    for code, name, s_code, desc in cp_data:
        cp = db.query(CateringPoint).filter(CateringPoint.code == code).first()
        if not cp:
            cp = CateringPoint(code=code, name=name, site_id=site_map[s_code].id, description=desc)
            db.add(cp)
            db.flush()
        cp_map[code] = cp

    # 7. Light Vehicles (LV)
    lv_data = [
        ("LV-01", "KT 8801 AB", "Toyota Hilux 4x4 DC", "DOUBLE_CABIN", 5, "SITE-KTN", 45200.0, 90, "AVAILABLE"),
        ("LV-02", "KT 8802 AB", "Mitsubishi Triton 4x4 DC", "DOUBLE_CABIN", 5, "SITE-KTN", 38450.0, 85, "AVAILABLE"),
        ("LV-03", "KT 8803 AB", "Toyota Fortuner 4x4", "SUV_4X4", 7, "SITE-KTN", 22100.0, 100, "AVAILABLE"),
        ("LV-04", "KT 8804 AB", "Isuzu Elf Crew Bus", "MINIBUS", 16, "SITE-KTN", 61800.0, 75, "AVAILABLE"),
        ("LV-05", "KT 8805 AB", "Toyota Hilux 4x4 DC", "DOUBLE_CABIN", 5, "SITE-KTN", 52900.0, 60, "IN_USE"),
    ]
    lv_map: dict[str, LightVehicle] = {}
    for u_code, plate, model, vtype, seats, s_code, odo, fuel, st in lv_data:
        v = db.query(LightVehicle).filter(LightVehicle.unit_code == u_code).first()
        if not v:
            v = LightVehicle(
                unit_code=u_code,
                plate_number=plate,
                brand_model=model,
                vehicle_type=vtype,
                seat_capacity=seats,
                site_id=site_map[s_code].id,
                current_odometer=odo,
                fuel_level_pct=fuel,
                status=st,
            )
            db.add(v)
            db.flush()
        lv_map[u_code] = v

    # 8. Seed Sample Operational Records (idempotent via unique booking/order numbers)
    today = date.today()
    now = datetime.now(timezone.utc)
    emp1 = user_map["employee@mining.co.id"]
    emp2 = user_map["mechanic@mining.co.id"]
    camp_adm = user_map["camp.admin@mining.co.id"]
    dispatcher = user_map["fleet.dispatch@mining.co.id"]
    hrga = user_map["hrga@mining.co.id"]
    site_ktn = site_map["SITE-KTN"]

    mess_samples = [
        (
            "MESS-SEED-0001",
            emp1.id,
            emp1.id,
            room_map["B-201"].id,
            "SHARED_2",
            "ROSTER_ON",
            today - timedelta(days=2),
            "08:30",
            today + timedelta(days=12),
            "12:00",
            "CHECKED_IN",
            camp_adm.id,
            now - timedelta(days=2),
            "On-site roster rotation 14 days",
            "Key handed over at reception.",
        ),
        (
            "MESS-SEED-0002",
            emp2.id,
            emp2.id,
            room_map["B-202"].id,
            "SHARED_2",
            "ROSTER_ON",
            today + timedelta(days=1),
            "14:00",
            today + timedelta(days=15),
            "10:00",
            "APPROVED",
            camp_adm.id,
            None,
            "Arriving via afternoon site bus",
            "Room B-202 bed 1 reserved.",
        ),
        (
            "MESS-SEED-0003",
            hrga.id,
            hrga.id,
            None,
            "SINGLE",
            "SITE_VISIT",
            today + timedelta(days=2),
            "09:00",
            today + timedelta(days=5),
            "15:00",
            "PENDING",
            None,
            None,
            "Monthly HRGA camp audit visit",
            None,
        ),
    ]
    for (
        b_no, e_id, req_id, r_id, pref, purp, arr_d, arr_t, out_d, out_t,
        st, app_id, ci_at, notes, adm_notes,
    ) in mess_samples:
        if not db.query(MessBooking).filter(MessBooking.booking_number == b_no).first():
            db.add(
                MessBooking(
                    booking_number=b_no,
                    employee_id=e_id,
                    requested_by_id=req_id,
                    site_id=site_ktn.id,
                    room_id=r_id,
                    preferred_room_type=pref,
                    purpose=purp,
                    arrival_date=arr_d,
                    arrival_time=arr_t,
                    checkout_date=out_d,
                    checkout_time=out_t,
                    status=st,
                    approved_by_id=app_id,
                    checked_in_at=ci_at,
                    notes=notes,
                    admin_notes=adm_notes,
                )
            )

    meal_samples = [
        ("MEAL-SEED-0001", emp1.id, today, "05:30", "SHIFT_1", "BREAKFAST", "REGULAR", 1, cp_map["CP-DINING"], "CONFIRMED"),
        ("MEAL-SEED-0002", emp1.id, today, "10:00", "SHIFT_1", "LUNCH", "REGULAR", 1, cp_map["CP-PIT-N"], "CONFIRMED"),
        ("MEAL-SEED-0003", emp2.id, today, "10:15", "SHIFT_1", "LUNCH", "EXTRA_PORTION", 6, cp_map["CP-WS01"], "BOOKED"),
        ("MEAL-SEED-0004", emp2.id, today, "17:00", "SHIFT_2", "DINNER", "HALAL_SPECIAL", 4, cp_map["CP-WS01"], "BOOKED"),
        ("MEAL-SEED-0005", hrga.id, today + timedelta(days=1), "08:00", "SHIFT_1", "LUNCH", "LOW_SUGAR", 1, cp_map["CP-OFFICE"], "BOOKED"),
    ]
    for o_no, e_id, m_date, b_time, shift, slot, menu, qty, cp, st in meal_samples:
        if not db.query(MealBooking).filter(MealBooking.order_number == o_no).first():
            db.add(
                MealBooking(
                    order_number=o_no,
                    employee_id=e_id,
                    requested_by_id=e_id,
                    site_id=site_ktn.id,
                    meal_date=m_date,
                    booking_time=b_time,
                    shift=shift,
                    meal_slot=slot,
                    menu_type=menu,
                    quantity=qty,
                    catering_point_id=cp.id,
                    delivery_location=cp.name,
                    status=st,
                )
            )

    lv_samples = [
        (
            "LV-SEED-0001",
            emp1.id,
            lv_map["LV-05"].id,
            today,
            "07:30",
            today,
            "16:30",
            "Pit North Dewatering Station",
            "Routine pit inspection and pump check",
            3,
            "Andi Pratama",
            "DISPATCHED",
            dispatcher.id,
            52900.0,
            None,
            None,
            70,
            None,
            now - timedelta(hours=3),
            None,
            None,
        ),
        (
            "LV-SEED-0002",
            emp2.id,
            lv_map["LV-01"].id,
            today + timedelta(days=1),
            "08:00",
            today + timedelta(days=1),
            "15:00",
            "Sangatta Warehouse & Vendor Yard",
            "Collect hydraulic spare parts",
            2,
            "Rizky Ramadhan",
            "PENDING",
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
        ),
        (
            "LV-SEED-0003",
            hrga.id,
            lv_map["LV-03"].id,
            today - timedelta(days=1),
            "09:00",
            today - timedelta(days=1),
            "14:00",
            "Airport Shuttle Pickup",
            "Pick up visiting safety auditor",
            4,
            "Budi Santoso",
            "RETURNED",
            dispatcher.id,
            21985.0,
            22100.0,
            115.0,
            100,
            80,
            now - timedelta(days=1, hours=5),
            now - timedelta(days=1),
            "GOOD",
        ),
    ]
    for (
        b_no, req_id, v_id, u_date, s_time, ret_d, ret_t, dest, purp, pax, drv,
        st, app_id, odo_s, odo_e, dist, f_out, f_in, disp_at, ret_at, cond,
    ) in lv_samples:
        if not db.query(VehicleBooking).filter(VehicleBooking.booking_number == b_no).first():
            db.add(
                VehicleBooking(
                    booking_number=b_no,
                    requester_id=req_id,
                    site_id=site_ktn.id,
                    vehicle_id=v_id,
                    usage_date=u_date,
                    start_time=s_time,
                    expected_return_date=ret_d,
                    expected_return_time=ret_t,
                    destination=dest,
                    purpose=purp,
                    passenger_count=pax,
                    driver_name=drv,
                    status=st,
                    approved_by_id=app_id,
                    odometer_start=odo_s,
                    odometer_end=odo_e,
                    distance_km=dist,
                    fuel_out_pct=f_out,
                    fuel_in_pct=f_in,
                    dispatched_at=disp_at,
                    returned_at=ret_at,
                    return_condition=cond,
                )
            )

    db.commit()


if __name__ == "__main__":
    session = SessionLocal()
    try:
        seed_all(session)
        print("CampFlow seed completed successfully.")
    finally:
        session.close()

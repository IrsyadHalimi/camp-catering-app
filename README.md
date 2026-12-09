# CampFlow — Mining Mess, Catering & Light Vehicle Management System

Full-stack mining camp & site services management application built with **FastAPI + PostgreSQL + SQLAlchemy/Alembic + React 19 + Vite + Tailwind CSS v4 (Clarity Grid)**.

## Modules
1. **Mess Room Booking & Check-In**: Book mess rooms for employees arriving on site (roster rotation, new hire, site visit, training), real-time bed occupancy & overlap protection, room assignment, check-in, and check-out.
2. **Shift Meal Box Catering**: Book Shift 1 (Day) & Shift 2 (Night) meal boxes across Breakfast, Lunch, Dinner, and Night Supper with dietary/menu options, crew batch orders, delivery drop points, daily Kitchen Prep Summary, and CSV export.
3. **Light Vehicle (LV) Borrowing & Dispatch**: Request operational 4x4 LVs / crew buses, Fleet Dispatcher approval & overlap prevention, dispatch with starting odometer & fuel %, return with ending odometer (auto-calculated trip distance KM) and vehicle condition check.
4. **Dynamic RBAC & User Management**: Role & permission matrix, Admin user creation, editing, and password reset (with session revocation).
5. **Centralized Error Handling & Toastr**: Readable FastAPI validation/conflict/server error responses paired with Clarity Grid Toastr notifications and React `ErrorBoundary`.

## Quick Start

### 1. Backend (FastAPI — Port 8000)
```powershell
cd D:\newprojects\camp-catering-app\backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite — Port 5176)
```powershell
cd D:\newprojects\camp-catering-app\frontend
npm.cmd run dev
```

Open `http://localhost:5176` in your browser.

## Demo Accounts (Password: `password123`)
| Role | Email |
| :--- | :--- |
| System Administrator | `admin@mining.co.id` |
| HRGA Manager | `hrga@mining.co.id` |
| Camp & Catering Officer | `camp.admin@mining.co.id` |
| LV Fleet Dispatcher | `fleet.dispatch@mining.co.id` |
| Site Employee | `employee@mining.co.id` |
| Site Employee (Mechanic) | `mechanic@mining.co.id` |

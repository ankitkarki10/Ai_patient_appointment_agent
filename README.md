# AI Patient Appointment Agent Backend

This repository contains the backend for an AI-powered patient appointment agent built with FastAPI, SQLAlchemy, PostgreSQL, JWT authentication, Alembic, and LangGraph.

## What has been implemented so far

### Core backend foundation
- FastAPI application entrypoint with health check
- Environment-based configuration via Pydantic settings
- Async SQLAlchemy database session setup
- Alembic migration scaffold
- Docker and Docker Compose configuration

### Authentication and users
- JWT access and refresh token generation
- Password hashing using bcrypt
- User registration, login, refresh, and profile endpoints
- Role-aware token claims

### Domain models and APIs
- Patients CRUD endpoints
- Doctors CRUD endpoints
- Departments CRUD endpoints
- Doctor schedules CRUD endpoints
- Availability slots CRUD endpoints
- Appointments creation and listing with double-booking protection
- Medical records CRUD endpoints
- Prescriptions CRUD endpoints
- Conversations save/history endpoints
- Admin audit log listing endpoint
- AI chat endpoint with a LangGraph workflow scaffold

### Production polish
- Request logging middleware
- Global exception handling
- Role-based authorization helpers

## Testing

Run tests with:

```bash
pytest -q
```

## Run locally

```bash
uvicorn app.main:app --reload
```

## Docker

```bash
docker compose up --build
```


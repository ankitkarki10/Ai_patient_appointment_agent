from datetime import date, time, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models import AvailabilitySlot, Base, Department, Doctor, DoctorSchedule, Role, User
from app.agents.nlu import _fallback_understanding
from app.tools.ai_tools import check_availability, search_departments, search_doctors


def test_specialist_request_routes_to_doctor_search() -> None:
    assert _fallback_understanding("Find me a cardiologist").intent == "search_doctor"


@pytest.mark.asyncio
async def test_search_doctors_uses_real_department_and_specialization_data() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        role = Role(id=uuid4(), name="doctor")
        cardiology = Department(id=uuid4(), name="Cardiology", description="Heart care")
        dermatology = Department(id=uuid4(), name="Dermatology", description="Skin care")
        session.add_all([role, cardiology, dermatology])
        await session.flush()

        cardiologist_user = User(
            id=uuid4(), role_id=role.id, first_name="Asha", last_name="Shah", email="asha@example.com",
            phone="1000000000", password_hash="hash",
        )
        dermatologist_user = User(
            id=uuid4(), role_id=role.id, first_name="Ben", last_name="Lee", email="ben@example.com",
            phone="2000000000", password_hash="hash",
        )
        session.add_all([cardiologist_user, dermatologist_user])
        await session.flush()
        session.add_all(
            [
                Doctor(
                    id=uuid4(), user_id=cardiologist_user.id, department_id=cardiology.id,
                    license_number="CARD-1", specialization="Cardiologist", experience_years=12, consultation_fee=800,
                ),
                Doctor(
                    id=uuid4(), user_id=dermatologist_user.id, department_id=dermatology.id,
                    license_number="DERM-1", specialization="Dermatologist", experience_years=8, consultation_fee=600,
                ),
            ]
        )
        await session.commit()

        cardiology_results = await search_doctors("Show me doctors in the cardiology department", session)
        assert [doctor["name"] for doctor in cardiology_results["results"]] == ["Asha Shah"]
        assert cardiology_results["results"][0]["department"] == "Cardiology"
        assert cardiology_results["results"][0]["experience_years"] == 12

        skin_results = await search_doctors("I need a skin specialist", session)
        assert [doctor["name"] for doctor in skin_results["results"]] == ["Ben Lee"]
        assert skin_results["results"][0]["specialization"] == "Dermatologist"

        no_match = await search_doctors("Find me a nephrologist", session)
        assert no_match["results"] == []

        all_departments = await search_departments("What departments are available?", session)
        assert [department["name"] for department in all_departments["results"]] == ["Cardiology", "Dermatology"]
        assert [department["name"] for department in (await search_departments("cardiology department", session))["results"]] == ["Cardiology"]


@pytest.mark.asyncio
async def test_check_availability_returns_only_matching_unbooked_slots() -> None:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        role = Role(id=uuid4(), name="doctor")
        department = Department(id=uuid4(), name="Cardiology")
        session.add_all([role, department])
        await session.flush()
        user = User(
            id=uuid4(), role_id=role.id, first_name="Asha", last_name="Shah", email="asha@example.com",
            phone="1000000000", password_hash="hash",
        )
        session.add(user)
        await session.flush()
        doctor = Doctor(
            id=uuid4(), user_id=user.id, department_id=department.id, license_number="CARD-2",
            specialization="Cardiologist", experience_years=12, consultation_fee=800,
        )
        session.add(doctor)
        await session.flush()
        schedule = DoctorSchedule(id=uuid4(), doctor_id=doctor.id, day_of_week="monday", start_time=time(9), end_time=time(17))
        session.add(schedule)
        await session.flush()
        requested_date = date.today() + timedelta(days=2)
        available = AvailabilitySlot(
            id=uuid4(), schedule_id=schedule.id, appointment_date=requested_date,
            start_time=time(10), end_time=time(11), is_booked=False,
        )
        booked = AvailabilitySlot(
            id=uuid4(), schedule_id=schedule.id, appointment_date=requested_date,
            start_time=time(14), end_time=time(15), is_booked=True,
        )
        session.add_all([available, booked])
        await session.commit()

        slots = await check_availability(str(doctor.id), requested_date.isoformat(), session, start_time="10:00")
        assert [slot["id"] for slot in slots["available_slots"]] == [str(available.id)]
        assert (await check_availability(str(doctor.id), requested_date.isoformat(), session, start_time="14:00"))["available_slots"] == []

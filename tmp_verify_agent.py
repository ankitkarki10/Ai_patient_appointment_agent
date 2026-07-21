import asyncio
from datetime import date, time
from uuid import uuid4

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.agents.graph import build_graph
from app.models import Appointment, AvailabilitySlot, Base, Department, Doctor, DoctorSchedule, Patient, Role, User


async def main() -> None:
    engine = create_async_engine('sqlite+aiosqlite:///:memory:')
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        role = Role(name='patient')
        session.add(role)
        await session.flush()

        patient_user = User(id=uuid4(), role_id=role.id, first_name='Jane', last_name='Doe', email='jane@example.com', phone='1234', password_hash='hashed')
        session.add(patient_user)
        await session.flush()

        patient = Patient(id=uuid4(), user_id=patient_user.id)
        session.add(patient)
        await session.flush()

        doctor_user = User(id=uuid4(), role_id=role.id, first_name='Dr', last_name='Smith', email='doctor@example.com', phone='5678', password_hash='hashed')
        session.add(doctor_user)
        await session.flush()

        department = Department(id=uuid4(), name='General')
        session.add(department)
        await session.flush()

        doctor = Doctor(id=uuid4(), user_id=doctor_user.id, department_id=department.id, license_number='LIC-1', specialization='General', experience_years=5, consultation_fee=100)
        session.add(doctor)
        await session.flush()

        schedule = DoctorSchedule(id=uuid4(), doctor_id=doctor.id, day_of_week='monday', start_time=time(9), end_time=time(17))
        session.add(schedule)
        await session.flush()

        slot = AvailabilitySlot(id=uuid4(), schedule_id=schedule.id, appointment_date=date(2030, 1, 1), start_time=time(10), end_time=time(11), is_booked=False)
        session.add(slot)
        await session.commit()

        workflow = build_graph()
        app = workflow.compile()
        result = await app.ainvoke({'message': 'Book an appointment with Dr. Smith on 2030-01-01 for a checkup', 'session': session, 'patient_id': patient.id})

        print(result['response'])
        print(result['appointment_id'])
        appointment = await session.get(Appointment, result['appointment_id'])
        print(appointment.status if appointment else None)


asyncio.run(main())

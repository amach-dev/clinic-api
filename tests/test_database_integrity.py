from datetime import date, time
from decimal import Decimal

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlalchemy.exc import IntegrityError

from app.enums import AppointmentStatus, Gender
from app.models.appointment import Appointment
from app.models.billing import Billing
from app.models.doctor import Doctor
from app.models.doctor_time_off import DoctorTimeOff
from app.models.patient import Patient
from app.models.visit import Visit
from app.repositories.appointment_repository import AppointmentRepository
from app.repositories.patient_repository import PatientRepository
from app.routers.patients import delete_patient
from app.services.patient_service import PatientService


def create_doctor_and_patient(db_session):
    doctor = Doctor(
        full_name="Test Doctor",
        specialization="General Medicine",
    )
    patient = Patient(
        first_name="Test",
        last_name="Patient",
        birth_date=date(1990, 1, 1),
        gender=Gender.MALE,
    )

    db_session.add_all([doctor, patient])
    db_session.flush()
    return doctor, patient


def create_appointment(db_session, doctor, patient):
    appointment = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        appointment_date=date(2030, 1, 16),
        appointment_time=time(10, 0),
    )
    db_session.add(appointment)
    db_session.flush()
    return appointment


def test_new_appointment_defaults_to_scheduled(db_session):
    doctor, patient = create_doctor_and_patient(db_session)
    appointment = create_appointment(db_session, doctor, patient)

    assert appointment.status == AppointmentStatus.SCHEDULED


def test_appointment_repository_detects_only_scheduled_conflicts(db_session):
    doctor, patient = create_doctor_and_patient(db_session)
    appointment = create_appointment(db_session, doctor, patient)
    repository = AppointmentRepository(db_session)

    assert repository.has_scheduled_conflict(
        doctor_id=doctor.id,
        appointment_date=appointment.appointment_date,
        appointment_time=appointment.appointment_time,
    ) is True

    appointment.status = AppointmentStatus.CANCELLED
    db_session.flush()

    assert repository.has_scheduled_conflict(
        doctor_id=doctor.id,
        appointment_date=appointment.appointment_date,
        appointment_time=appointment.appointment_time,
    ) is False


def test_database_allows_only_one_visit_per_appointment(db_session):
    doctor, patient = create_doctor_and_patient(db_session)
    appointment = create_appointment(db_session, doctor, patient)

    db_session.add(
        Visit(appointment_id=appointment.id, diagnosis="Initial diagnosis")
    )
    db_session.flush()

    db_session.add(
        Visit(appointment_id=appointment.id, diagnosis="Duplicate visit")
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_database_allows_only_one_billing_record_per_visit(db_session):
    doctor, patient = create_doctor_and_patient(db_session)
    appointment = create_appointment(db_session, doctor, patient)
    visit = Visit(
        appointment_id=appointment.id,
        diagnosis="Initial diagnosis",
    )
    db_session.add(visit)
    db_session.flush()

    db_session.add(Billing(visit_id=visit.id, amount=Decimal("150.00")))
    db_session.flush()

    db_session.add(Billing(visit_id=visit.id, amount=Decimal("150.00")))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_database_prevents_deleting_patient_with_appointments(db_session):
    doctor, patient = create_doctor_and_patient(db_session)
    create_appointment(db_session, doctor, patient)

    db_session.delete(patient)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_database_rejects_invalid_doctor_time_off_period(db_session):
    doctor, _patient = create_doctor_and_patient(db_session)
    time_off = DoctorTimeOff(
        doctor_id=doctor.id,
        start_at=date(2030, 1, 20),
        end_at=date(2030, 1, 19),
    )
    db_session.add(time_off)

    with pytest.raises(IntegrityError):
        db_session.flush()


def test_patient_delete_returns_conflict_and_preserves_patient(db_session):
    doctor, patient = create_doctor_and_patient(db_session)
    appointment = create_appointment(db_session, doctor, patient)
    patient_id = patient.id
    appointment_id = appointment.id

    # Persist the pre-existing records before the repository starts its own
    # delete transaction. Otherwise its rollback would also undo this test's
    # uncommitted fixture setup, making the patient appear to have vanished.
    db_session.commit()

    service = PatientService(PatientRepository(db_session))

    with pytest.raises(HTTPException) as exc_info:
        delete_patient(
            patient_id=patient_id,
            background_tasks=BackgroundTasks(),
            service=service,
        )

    assert exc_info.value.status_code == 409
    assert exc_info.value.detail == (
        "Cannot delete patient because related appointments or medical records exist"
    )
    assert db_session.get(Patient, patient_id) is not None
    assert db_session.get(Appointment, appointment_id) is not None


def test_patient_delete_returns_no_content_when_patient_is_unlinked(db_session):
    _doctor, patient = create_doctor_and_patient(db_session)
    patient_id = patient.id
    service = PatientService(PatientRepository(db_session))

    response = delete_patient(
        patient_id=patient_id,
        background_tasks=BackgroundTasks(),
        service=service,
    )

    assert response.status_code == 204
    assert db_session.get(Patient, patient_id) is None


def test_patient_delete_returns_not_found_for_missing_patient(db_session):
    service = PatientService(PatientRepository(db_session))

    with pytest.raises(HTTPException) as exc_info:
        delete_patient(
            patient_id=999,
            background_tasks=BackgroundTasks(),
            service=service,
        )

    assert exc_info.value.status_code == 404

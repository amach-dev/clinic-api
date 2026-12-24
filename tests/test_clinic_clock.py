from datetime import date, datetime, time, timezone

import pytest

import app.core.clinic_time as clinic_time_module
import app.repositories.doctor_repository as doctor_repository_module
import app.repositories.patient_repository as patient_repository_module
from app.enums import Gender
from app.models.appointment import Appointment
from app.models.doctor import Doctor
from app.models.doctor_time_off import DoctorTimeOff
from app.models.patient import Patient
from app.repositories.doctor_repository import DoctorRepository
from app.repositories.patient_repository import PatientRepository


class FrozenUTCDateTime(datetime):
    """A UTC clock that crosses midnight in the Algeria clinic timezone."""

    @classmethod
    def now(cls, tz=None):
        instant = cls(2030, 1, 15, 23, 30, tzinfo=timezone.utc)
        return instant.replace(tzinfo=None) if tz is None else instant.astimezone(tz)


@pytest.fixture
def clinic_clock_after_midnight_in_algeria(monkeypatch):
    monkeypatch.setattr(
        clinic_time_module,
        "datetime",
        FrozenUTCDateTime,
    )
    monkeypatch.setattr(
        doctor_repository_module,
        "datetime",
        FrozenUTCDateTime,
        raising=False,
    )
    monkeypatch.setattr(
        patient_repository_module,
        "datetime",
        FrozenUTCDateTime,
        raising=False,
    )


def create_doctor_and_patient(db_session):
    doctor = Doctor(
        full_name="Clock Test Doctor",
        specialization="General Medicine",
    )
    patient = Patient(
        first_name="Clock",
        last_name="Test",
        birth_date=date(1990, 1, 1),
        gender=Gender.MALE,
    )
    db_session.add_all([doctor, patient])
    db_session.flush()
    return doctor, patient


def test_clinic_now_uses_algeria_date_across_utc_midnight(
    clinic_clock_after_midnight_in_algeria,
):
    assert clinic_time_module.clinic_now() == datetime(2030, 1, 16, 0, 30)


def test_doctor_leave_and_upcoming_checks_use_clinic_date(
    db_session,
    clinic_clock_after_midnight_in_algeria,
):
    doctor, patient = create_doctor_and_patient(db_session)
    db_session.add_all(
        [
            DoctorTimeOff(
                doctor_id=doctor.id,
                start_at=date(2030, 1, 16),
                end_at=date(2030, 1, 16),
            ),
            Appointment(
                patient_id=patient.id,
                doctor_id=doctor.id,
                appointment_date=date(2030, 1, 15),
                appointment_time=time(23, 45),
            ),
        ]
    )
    db_session.flush()

    repository = DoctorRepository(db_session)
    doctor_with_leave = repository.get_by_id_with_leave(doctor.id)

    assert doctor_with_leave is not None
    assert doctor_with_leave[1] is True
    assert repository.has_upcoming_scheduled_appointments(doctor.id) is False
    profile = repository.get_profile(doctor.id)
    assert profile is not None
    assert profile["statistics"]["next_appointment"] is None


def test_patient_next_appointment_uses_clinic_date(
    db_session,
    clinic_clock_after_midnight_in_algeria,
):
    doctor, patient = create_doctor_and_patient(db_session)
    db_session.add(
        Appointment(
            patient_id=patient.id,
            doctor_id=doctor.id,
            appointment_date=date(2030, 1, 15),
            appointment_time=time(23, 45),
        )
    )
    db_session.flush()

    profile = PatientRepository(db_session).get_profile(
        patient.id,
        include_billing=False,
    )

    assert profile is not None
    assert profile["statistics"]["next_appointment"] is None

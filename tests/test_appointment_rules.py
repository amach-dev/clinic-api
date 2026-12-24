from datetime import date, datetime, time

import pytest
from pydantic import ValidationError

import app.services.appointment_service as appointment_service_module
from app.enums import AppointmentStatus
from app.schemas.appointment import AppointmentCreate, AppointmentUpdate
from app.services.appointment_service import (
    AppointmentInPastError,
    AppointmentService,
    OutsideWorkingHoursError,
)


class FrozenDateTime(datetime):
    """Fixed clinic clock to make date/time boundary tests deterministic."""

    @classmethod
    def now(cls, tz=None):
        return cls(2030, 1, 15, 12, 0, 0, tzinfo=tz)


@pytest.fixture
def frozen_clinic_clock(monkeypatch):
    monkeypatch.setattr(
        appointment_service_module,
        "datetime",
        FrozenDateTime,
    )


def validate_schedule(appointment_date: date, appointment_time: time) -> None:
    AppointmentService._validate_schedule(
        appointment_date=appointment_date,
        appointment_time=appointment_time,
        working_start=time(9, 0),
        working_end=time(17, 0),
    )


def test_rejects_appointment_on_a_past_date(frozen_clinic_clock):
    with pytest.raises(AppointmentInPastError):
        validate_schedule(date(2030, 1, 14), time(10, 0))


@pytest.mark.parametrize("appointment_time", [time(11, 59), time(12, 0)])
def test_rejects_same_day_appointment_at_or_before_current_time(
    frozen_clinic_clock,
    appointment_time,
):
    with pytest.raises(AppointmentInPastError):
        validate_schedule(date(2030, 1, 15), appointment_time)


def test_accepts_future_same_day_appointment(frozen_clinic_clock):
    validate_schedule(date(2030, 1, 15), time(12, 1))


@pytest.mark.parametrize("appointment_time", [time(8, 59), time(17, 0)])
def test_rejects_appointment_outside_working_hours(
    frozen_clinic_clock,
    appointment_time,
):
    with pytest.raises(OutsideWorkingHoursError):
        validate_schedule(date(2030, 1, 16), appointment_time)


@pytest.mark.parametrize("appointment_time", [time(9, 0), time(16, 59)])
def test_accepts_appointment_inside_working_hours(
    frozen_clinic_clock,
    appointment_time,
):
    validate_schedule(date(2030, 1, 16), appointment_time)


def test_appointment_update_rejects_empty_payload():
    with pytest.raises(ValidationError):
        AppointmentUpdate.model_validate({})


@pytest.mark.parametrize(
    "payload",
    [
        {"doctor_id": None},
        {"appointment_date": None},
        {"appointment_time": None},
    ],
)
def test_appointment_update_rejects_null_schedule_fields(payload):
    with pytest.raises(ValidationError):
        AppointmentUpdate.model_validate(payload)


def test_appointment_update_allows_clearing_optional_text_fields():
    update = AppointmentUpdate.model_validate(
        {"reason": None, "notes": None}
    )

    assert update.reason is None
    assert update.notes is None


def test_appointment_create_requires_positive_patient_and_doctor_ids():
    valid_payload = {
        "patient_id": 1,
        "doctor_id": 1,
        "appointment_date": date(2030, 1, 16),
        "appointment_time": time(10, 0),
    }

    assert AppointmentCreate.model_validate(valid_payload)

    with pytest.raises(ValidationError):
        AppointmentCreate.model_validate({**valid_payload, "patient_id": 0})

    with pytest.raises(ValidationError):
        AppointmentCreate.model_validate({**valid_payload, "doctor_id": -1})


def test_appointment_status_enum_values_remain_stable():
    assert AppointmentStatus.SCHEDULED.value == "Scheduled"
    assert AppointmentStatus.COMPLETED.value == "Completed"
    assert AppointmentStatus.CANCELLED.value == "Cancelled"
    assert AppointmentStatus.NO_SHOW.value == "No Show"

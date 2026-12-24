from decimal import Decimal
from datetime import date

from sqlalchemy import select, func, or_, and_, exists
from sqlalchemy.orm import Session
from app.core.clinic_time import clinic_now

from app.models.doctor import Doctor
from app.models.doctor_time_off import DoctorTimeOff
from app.models.appointment import Appointment
from app.models.billing import Billing
from app.models.visit import Visit
from app.models.patient import Patient
from app.enums import AppointmentStatus, BillingStatus


class DoctorRepository:

    def __init__(self, db: Session):
        self.db = db

    def create(self, doctor_data: dict) -> Doctor:

        doctor = Doctor(**doctor_data)

        self.db.add(doctor)
        self.db.flush()

        return doctor

    def get_by_id(self, doctor_id: int) -> Doctor | None:

        return self.db.get(Doctor, doctor_id)

    @staticmethod
    def _is_on_leave_expression(as_of_date: date | None = None):
        target_date = as_of_date if as_of_date is not None else clinic_now().date()

        return exists().where(
            DoctorTimeOff.doctor_id == Doctor.id,
            DoctorTimeOff.start_at <= target_date,
            DoctorTimeOff.end_at >= target_date,
        )

    def get_by_id_with_leave(
        self,
        doctor_id: int,
    ) -> tuple[Doctor, bool] | None:

        statement = (
            select(
                Doctor,
                self._is_on_leave_expression().label("is_on_leave"),
            )
            .where(Doctor.id == doctor_id)
        )

        row = self.db.execute(statement).one_or_none()

        if row is None:
            return None

        return row[0], row[1]

    def get_profile(self, doctor_id: int) -> dict | None:
        doctor_data = self.get_by_id_with_leave(doctor_id)

        if doctor_data is None:
            return None

        now = clinic_now()

        appointments_count = self.db.scalar(
            select(func.count(Appointment.id)).where(
                Appointment.doctor_id == doctor_id
            )
        ) or 0

        visit_stats = self.db.execute(
            select(
                func.count(Visit.id),
                func.max(Visit.created_at),
            )
            .join(
                Appointment,
                Visit.appointment_id == Appointment.id
            )
            .where(Appointment.doctor_id == doctor_id)
        ).one()

        next_appointment = self.db.scalar(
            select(Appointment)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.status == AppointmentStatus.SCHEDULED,
                or_(
                    Appointment.appointment_date > now.date(),
                    and_(
                        Appointment.appointment_date == now.date(),
                        Appointment.appointment_time >= now.time().replace(
                            microsecond=0
                        ),
                    ),
                ),
            )
            .order_by(
                Appointment.appointment_date.asc(),
                Appointment.appointment_time.asc(),
            )
            .limit(1)
        )

        balance = self.db.scalar(
            select(
                func.coalesce(
                    func.sum(Billing.amount),
                    Decimal("0.00"),
                )
            )
            .select_from(Billing)
            .join(
                Visit,
                Billing.visit_id == Visit.id
            )
            .join(
                Appointment,
                Visit.appointment_id == Appointment.id
            )
            .where(
                Appointment.doctor_id == doctor_id,
                Billing.status == BillingStatus.UNPAID,
            )
        ) or Decimal("0.00")

        visit_rows = self.db.execute(
            select(
                Visit,
                Appointment.appointment_date,
                Appointment.reason,
                Appointment.patient_id,
                Patient.first_name,
                Patient.last_name,
            )
            .join(
                Appointment,
                Visit.appointment_id == Appointment.id
            )
            .join(
                Patient,
                Appointment.patient_id == Patient.id
            )
            .where(Appointment.doctor_id == doctor_id)
            .order_by(
                Visit.created_at.desc(),
                Visit.id.desc(),
            )
        ).all()

        visits = [
            {
                "id": visit.id,
                "appointment_id": visit.appointment_id,
                "appointment_date": appointment_date,
                "reason": appointment_reason,
                "patient_id": patient_id,
                "patient_name": f"{patient_first_name} {patient_last_name}".strip(),
                "diagnosis": visit.diagnosis,
                "notes": visit.notes,
                "created_at": visit.created_at,
            }
            for visit, appointment_date, appointment_reason, patient_id, patient_first_name, patient_last_name in visit_rows
        ]

        billing_rows = self.db.execute(
            select(
                Billing,
                Appointment.appointment_date,
                Appointment.reason,
                Appointment.patient_id,
                Patient.first_name,
                Patient.last_name,
            )
            .join(
                Visit,
                Billing.visit_id == Visit.id
            )
            .join(
                Appointment,
                Visit.appointment_id == Appointment.id
            )
            .join(
                Patient,
                Appointment.patient_id == Patient.id
            )
            .where(Appointment.doctor_id == doctor_id)
            .order_by(
                Billing.created_at.desc(),
                Billing.id.desc(),
            )
        ).all()

        billings = [
            {
                "id": billing.id,
                "visit_id": billing.visit_id,
                "appointment_date": appointment_date,
                "reason": appointment_reason,
                "patient_id": patient_id,
                "patient_name": f"{patient_first_name} {patient_last_name}".strip(),
                "amount": billing.amount,
                "status": billing.status,
                "created_at": billing.created_at,
                "paid_at": billing.paid_at,
            }
            for billing, appointment_date, appointment_reason, patient_id, patient_first_name, patient_last_name in billing_rows
        ]

        return {
            "doctor": doctor_data,
            "statistics": {
                "appointments_count": appointments_count,
                "visits_count": visit_stats[0] or 0,
                "last_visit_at": visit_stats[1],
                "next_appointment": next_appointment,
                "balance": balance,
            },
            "visits": visits,
            "billings": billings,
        }

    def get_by_id_for_update(
        self,
        doctor_id: int
    ) -> Doctor | None:

        statement = (
            select(Doctor)
            .where(Doctor.id == doctor_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.db.scalar(statement)

    def get_by_ids_for_update(
        self,
        doctor_ids: list[int | None],
    ) -> dict[int, Doctor]:
        """Lock doctor rows in deterministic ID order."""
        normalized_ids = sorted(
            {doctor_id for doctor_id in doctor_ids if doctor_id is not None}
        )
        locked_doctors: dict[int, Doctor] = {}

        for doctor_id in normalized_ids:
            doctor = self.get_by_id_for_update(doctor_id)
            if doctor is not None:
                locked_doctors[doctor_id] = doctor

        return locked_doctors

    def get_by_user_id(self, user_id: int) -> Doctor | None:

        statement = select(Doctor).where(
            Doctor.user_id == user_id
        )

        return self.db.scalar(statement)

    def get_all(
        self,
        page: int,
        limit: int,
        search: str | None = None,
        specialization: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[tuple[Doctor, bool]], int]:

        filters = []

        if search and search.strip():

            search_term = f"%{search.strip()}%"

            filters.append(
                or_(
                    Doctor.full_name.ilike(search_term),
                    Doctor.specialization.ilike(search_term),
                    Doctor.phone.ilike(search_term),
                )
            )

        if specialization:
            filters.append(
                Doctor.specialization == specialization
            )

        if is_active is not None:
            filters.append(
                Doctor.is_active == is_active
            )

        count_statement = (
            select(func.count(Doctor.id))
            .where(*filters)
        )

        total_count = self.db.scalar(count_statement) or 0

        statement = (
            select(
                Doctor,
                self._is_on_leave_expression().label("is_on_leave"),
            )
            .where(*filters)
            .order_by(
                Doctor.full_name.asc(),
                Doctor.id.asc(),
            )
            .offset((page - 1) * limit)
            .limit(limit)
        )

        rows = list(self.db.execute(statement).all())

        return [(row[0], row[1]) for row in rows], total_count

    
    def get_options(
            self,
            search: str | None = None,
            specialization: str | None = None,
            limit: int = 50,
            appointment_date: date | None = None,
        ) -> list[dict]:

            is_on_leave = self._is_on_leave_expression(appointment_date)

            statement = select(
                Doctor.id,
                Doctor.full_name,
                Doctor.specialization,
                is_on_leave.label("is_on_leave"),
            ).where(
                Doctor.is_active.is_(True),
            )

            # When an appointment date is provided,
            # exclude doctors who are on leave on that date.
            if appointment_date is not None:
                statement = statement.where(~is_on_leave)

            if search and search.strip():

                search_term = f"%{search.strip()}%"

                statement = statement.where(
                    or_(
                        Doctor.full_name.ilike(search_term),
                        Doctor.specialization.ilike(search_term),
                    )
                )

            if specialization:
                statement = statement.where(
                    Doctor.specialization == specialization
                )

            statement = (
                statement
                .order_by(
                    Doctor.full_name.asc(),
                    Doctor.id.asc(),
                )
                .limit(limit)
            )

            return [
                dict(row)
                for row in self.db.execute(statement).mappings().all()
            ]


    def update_fields(
        self,
        doctor: Doctor,
        update_data: dict,
    ) -> Doctor:

        for field, value in update_data.items():
            setattr(doctor, field, value)

        self.db.flush()

        return doctor

    def has_appointments(self, doctor_id: int) -> bool:

        statement = (
            select(Appointment.id)
            .where(Appointment.doctor_id == doctor_id)
            .limit(1)
        )

        return self.db.scalar(statement) is not None

    def deactivate(self, doctor: Doctor) -> Doctor:

        doctor.is_active = False

        self.db.flush()

        return doctor
    
    def has_upcoming_scheduled_appointments(
        self,
        doctor_id: int
    ) -> bool:

        now = clinic_now()

        statement = (
            select(Appointment.id)
            .where(
                Appointment.doctor_id == doctor_id,
                Appointment.status == AppointmentStatus.SCHEDULED,
                or_(
                    Appointment.appointment_date > now.date(),
                    and_(
                        Appointment.appointment_date == now.date(),
                        Appointment.appointment_time >= (
                            now.time().replace(microsecond=0)
                        )
                    )
                )
            )
            .limit(1)
        )

        return self.db.scalar(statement) is not None
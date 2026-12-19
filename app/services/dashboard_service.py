from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import (
    DashboardActivity,
    DashboardAppointment,
    DashboardDoctor,
    DashboardSummaryResponse,
)


class DashboardService:
    def __init__(self, repository: DashboardRepository):
        self.repository = repository

    def get_summary(
        self,
        *,
        include_payments: bool = True,
        include_registered: bool = True,
    ) -> DashboardSummaryResponse:
        appointments = self.repository.get_today_appointments()

        return DashboardSummaryResponse(
            stats=self.repository.get_stats(),
            today_appointments=[
                DashboardAppointment(
                    id=appointment["id"],
                    patient_id=appointment["patient_id"],
                    appointment_time=appointment["appointment_time"],
                    status=appointment["status"],
                    first_name=appointment["first_name"],
                    last_name=appointment["last_name"],
                    doctor=(
                        DashboardDoctor(
                            id=appointment["doctor_id"],
                            full_name=appointment["doctor_full_name"],
                            specialization=appointment[
                                "doctor_specialization"
                            ],
                        )
                        if appointment["doctor_id"] is not None
                        else None
                    ),
                )
                for appointment in appointments
            ],
            recent_activity=[
                DashboardActivity.model_validate(activity)
                for activity in self.repository.get_recent_activities(
                    include_payments=include_payments,
                    include_registered=include_registered,
                )
            ],
        )

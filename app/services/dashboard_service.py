from app.repositories.dashboard_repository import DashboardRepository
from app.schemas.dashboard import (
    DashboardActivity,
    DashboardSummaryResponse,
)


class DashboardService:
    def __init__(self, repository: DashboardRepository):
        self.repository = repository

    def get_summary(self) -> DashboardSummaryResponse:
        return DashboardSummaryResponse(
            stats=self.repository.get_stats(),
            today_appointments=self.repository.get_today_appointments(),
            recent_activity=[
                DashboardActivity.model_validate(activity)
                for activity in self.repository.get_recent_activities()
            ],
        )

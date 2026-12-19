from datetime import date, datetime, time, timedelta
from decimal import Decimal

from app.repositories.report_repository import ReportRepository
from app.schemas.report import (
    AppointmentsReport,
    CountComparison,
    DailyRevenue,
    DoctorPerformance,
    FinancialSummary,
    PatientAnalysisReport,
    PeriodAppointments,
    ReportSummaryResponse,
    RevenueReport,
)


class ReportService:
    def __init__(self, repository: ReportRepository):
        self.repository = repository

    def get_summary(
        self,
        start_date: date,
        end_date: date,
    ) -> ReportSummaryResponse:
        if start_date >= end_date:
            raise ValueError("start_date must be earlier than end_date")

        period_duration = end_date - start_date
        previous_start_date = start_date - period_duration
        previous_end_date = start_date

        previous_start = self._midnight(previous_start_date)
        current_start = self._midnight(start_date)
        current_end = self._midnight(end_date)

        current_patients, previous_patients = self.repository.get_patient_counts(
            previous_start,
            current_start,
            current_end,
        )
        patient_analysis_as_of = min(
            end_date - timedelta(days=1),
            datetime.now().date(),
        )
        patient_analysis_data = self.repository.get_patient_analysis(
            current_start,
            current_end,
            patient_analysis_as_of,
        )
        appointment_data = self.repository.get_appointment_summary(
            previous_start_date,
            start_date,
            end_date,
        )
        current_visits, previous_visits = self.repository.get_visit_counts(
            previous_start,
            current_start,
            current_end,
        )
        doctor_rows = self.repository.get_doctor_performance(
            start_date,
            end_date,
        )
        daily_revenue_rows = self.repository.get_daily_revenue(
            previous_start,
            current_end,
        )
        financial_as_of = min(current_end, datetime.now())
        financial_data = self.repository.get_financial_summary(
            current_start,
            current_end,
            financial_as_of,
        )

        previous_revenue = sum(
            (
                amount
                for paid_date, amount in daily_revenue_rows
                if previous_start_date <= paid_date < start_date
            ),
            Decimal("0.00"),
        )
        current_revenue_rows = [
            DailyRevenue(date=paid_date, amount=amount)
            for paid_date, amount in daily_revenue_rows
            if start_date <= paid_date < end_date
        ]
        current_revenue = sum(
            (row.amount for row in current_revenue_rows),
            Decimal("0.00"),
        )

        return ReportSummaryResponse(
            start_date=start_date,
            end_date=end_date,
            previous_start_date=previous_start_date,
            previous_end_date=previous_end_date,
            patients=self._count_comparison(
                current_patients,
                previous_patients,
            ),
            patient_analysis=PatientAnalysisReport(**patient_analysis_data),
            appointments=AppointmentsReport(
                current=self._period_appointments(appointment_data, "current"),
                previous=self._period_appointments(
                    appointment_data,
                    "previous",
                ),
                change_percentage=self._change_percentage(
                    appointment_data["current_total"],
                    appointment_data["previous_total"],
                ),
                change_status=self._change_status(
                    appointment_data["current_total"],
                    appointment_data["previous_total"],
                ),
            ),
            visits=self._count_comparison(
                current_visits,
                previous_visits,
            ),
            doctor_performance=self._doctor_performance(doctor_rows),
            revenue=RevenueReport(
                current_amount=current_revenue,
                previous_amount=previous_revenue,
                change_percentage=self._change_percentage(
                    current_revenue,
                    previous_revenue,
                ),
                change_status=self._change_status(
                    current_revenue,
                    previous_revenue,
                ),
                daily_revenue=current_revenue_rows,
            ),
            financial_summary=FinancialSummary(**financial_data),
        )

    @staticmethod
    def _midnight(value: date) -> datetime:
        return datetime.combine(value, time.min)

    @classmethod
    def _count_comparison(cls, current: int, previous: int) -> CountComparison:
        return CountComparison(
            current=current,
            previous=previous,
            change_percentage=cls._change_percentage(current, previous),
            change_status=cls._change_status(current, previous),
        )

    @staticmethod
    def _period_appointments(
        data: dict[str, int],
        period: str,
    ) -> PeriodAppointments:
        return PeriodAppointments(
            total=data[f"{period}_total"],
            scheduled=data[f"{period}_scheduled"],
            completed=data[f"{period}_completed"],
            cancelled=data[f"{period}_cancelled"],
            no_show=data[f"{period}_no_show"],
        )

    @classmethod
    def _doctor_performance(
        cls,
        rows: list[dict[str, int | str]],
    ) -> list[DoctorPerformance]:
        performance = []

        for row in rows:
            completed = int(row["completed"])
            finalized = (
                completed
                + int(row["cancelled"])
                + int(row["no_show"])
            )
            completion_rate = (
                (Decimal(completed) / Decimal(finalized) * Decimal("100")).quantize(
                    Decimal("0.01")
                )
                if finalized
                else None
            )

            performance.append(
                DoctorPerformance(
                    doctor_id=int(row["doctor_id"]),
                    doctor_name=str(row["doctor_name"]),
                    total_appointments=int(row["total_appointments"]),
                    scheduled=int(row["scheduled"]),
                    completed=completed,
                    cancelled=int(row["cancelled"]),
                    no_show=int(row["no_show"]),
                    completion_rate=completion_rate,
                )
            )

        return performance

    @staticmethod
    def _change_percentage(
        current: int | Decimal,
        previous: int | Decimal,
    ) -> Decimal | None:
        if previous == 0:
            return Decimal("0.00") if current == 0 else None
        change = (
            (Decimal(current) - Decimal(previous))
            / Decimal(previous)
            * Decimal("100")
        )
        return change.quantize(Decimal("0.01"))

    @staticmethod
    def _change_status(
        current: int | Decimal,
        previous: int | Decimal,
    ) -> str:
        if current > previous:
            return "increased"
        if current < previous:
            return "decreased"
        return "unchanged"

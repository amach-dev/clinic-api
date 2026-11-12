from enum import Enum


class Gender(str, Enum):
    MALE = "M"
    FEMALE = "F"

class AppointmentStatus(str, Enum):
    SCHEDULED = "Scheduled"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"
    NO_SHOW = "No Show"

class BillingStatus(str, Enum):
    PAID = "paid"
    UNPAID = "unpaid"
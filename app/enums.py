from enum import Enum


class RealtimeEvent(str, Enum):
    APPOINTMENTS_CREATED = "appointments.created"
    APPOINTMENTS_UPDATED = "appointments.updated"
    APPOINTMENTS_DELETED = "appointments.deleted"
    BACKUPS_CREATED = "backups.created"
    BACKUPS_DELETED = "backups.deleted"
    BILLINGS_CREATED = "billings.created"
    BILLINGS_UPDATED = "billings.updated"
    BILLINGS_PAY = "billings.pay"
    LAB_ORDERS_CREATED = "lab_orders.created"
    LAB_ORDERS_UPDATED = "lab_orders.updated"
    NOTIFICATIONS_CREATED = "notifications.created"
    NOTIFICATIONS_UPDATED = "notifications.updated"
    NOTIFICATIONS_READ_ALL = "notifications.read_all"
    PATIENTS_CREATED = "patients.created"
    PATIENTS_UPDATED = "patients.updated"
    PATIENTS_DELETED = "patients.deleted"
    PRESCRIPTIONS_CREATED = "prescriptions.created"
    PRESCRIPTIONS_UPDATED = "prescriptions.updated"
    SETTINGS_UPDATED = "settings.updated"
    USERS_CREATED = "users.created"
    USERS_UPDATED = "users.updated"
    USERS_PERMISSIONS_UPDATED = "users.permissions_updated"
    VISITS_CREATED = "visits.created"
    VISITS_UPDATED = "visits.updated"


class RealtimeEntity(str, Enum):
    APPOINTMENTS = "appointments"
    BACKUPS = "backups"
    BILLINGS = "billings"
    LAB_ORDERS = "lab_orders"
    NOTIFICATIONS = "notifications"
    PATIENTS = "patients"
    PRESCRIPTIONS = "prescriptions"
    SETTINGS = "settings"
    USERS = "users"
    VISITS = "visits"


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
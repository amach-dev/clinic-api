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
    DOCTORS_UPDATED = "doctors.updated"
    DOCTOR_TIME_OFFS_UPDATED = "doctor_time_offs.updated"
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
    DOCTORS = "doctors"
    DOCTOR_TIME_OFFS = "doctor_time_offs"
    VISITS = "visits"


class PermissionKey(str, Enum):
    PATIENTS_VIEW = "patients.view"
    PATIENTS_CREATE = "patients.create"
    PATIENTS_EDIT = "patients.edit"
    PATIENTS_DELETE = "patients.delete"
    APPOINTMENTS_VIEW = "appointments.view"
    APPOINTMENTS_CREATE = "appointments.create"
    APPOINTMENTS_EDIT = "appointments.edit"
    APPOINTMENTS_DELETE = "appointments.delete"
    VISITS_VIEW = "visits.view"
    VISITS_CREATE = "visits.create"
    VISITS_EDIT = "visits.edit"
    PRESCRIPTIONS_VIEW = "prescriptions.view"
    PRESCRIPTIONS_EDIT = "prescriptions.edit"
    PRESCRIPTIONS_PRINT = "prescriptions.print"
    LAB_ORDERS_VIEW = "labOrders.view"
    LAB_ORDERS_EDIT = "labOrders.edit"
    LAB_ORDERS_PRINT = "labOrders.print"
    BILLING_VIEW = "billing.view"
    BILLING_EDIT = "billing.edit"
    BILLING_PAY = "billing.pay"
    REPORTS_VIEW = "reports.view"
    USERS_VIEW = "users.view"
    USERS_CREATE = "users.create"
    USERS_EDIT = "users.edit"
    USERS_DEACTIVATE = "users.deactivate"
    DOCTORS_VIEW = "doctors.view"
    DOCTORS_CREATE = "doctors.create"
    DOCTORS_EDIT = "doctors.edit"
    DOCTOR_TIME_OFF_VIEW = "doctor_time_off.view"
    DOCTOR_TIME_OFF_CREATE = "doctor_time_off.create"
    DOCTOR_TIME_OFF_EDIT = "doctor_time_off.edit"
    DOCTOR_TIME_OFF_DELETE = "doctor_time_off.delete"
    PERMISSIONS_MANAGE = "permissions.manage"
    NOTIFICATIONS_VIEW = "notifications.view"
    SETTINGS_MANAGE = "settings.manage"


PERMISSIONS = [permission.value for permission in PermissionKey]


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
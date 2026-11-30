ROLES = [
    "Admin",
    "Doctor",
    "Receptionist",
]

PERMISSIONS = [
    # Patients
    "patients.view",
    "patients.create",
    "patients.edit",
    "patients.delete",

    # Appointments
    "appointments.view",
    "appointments.create",
    "appointments.edit",
    "appointments.delete",

    # Visits
    "visits.view",
    "visits.create",
    "visits.edit",


    # Prescriptions
    "prescriptions.view",
    "prescriptions.edit",
    "prescriptions.print",

    # Lab orders
    "labOrders.view",
    "labOrders.edit",
    "labOrders.print",

    # Billing
    "billing.view",
    "billing.edit",
    "billing.pay",

    # Reports
    "reports.view",

    # Users and permissions
    "users.view",
    "users.create",
    "users.edit",
    "users.deactivate",
    "permissions.manage",

    # Notifications
    "notifications.view",
    # Settings
    "settings.manage",
]

ROLE_PERMISSIONS = {
    "Admin": PERMISSIONS,

    "Doctor": [
        # Patients
        "patients.view",

        # Appointments
        "appointments.view",
        "appointments.edit",

        # Visits
        "visits.view",
        "visits.create",
        "visits.edit",

        # Prescriptions
        "prescriptions.view",
        "prescriptions.edit",
        "prescriptions.print",

        # Lab orders
        "labOrders.view",
        "labOrders.edit",
        "labOrders.print",
    ],

    "Receptionist": [
        # Patients
        "patients.view",
        "patients.create",
        "patients.edit",

        # Appointments
        "appointments.view",
        "appointments.create",
        "appointments.edit",

        # Billing
        "billing.view",
        "billing.pay",
    ],
}
ROLE_PERMISSIONS_VERSION = 1

SETTINGS = {
    "working_start": "08:00",
    "working_end": "17:00",
    "clinic_name": "",
    "clinic_logo": "",
    "clinic_phone": "",
    "clinic_phone2": "",
    "clinic_slogan": "",
    "doctor_name": "",
    "doctor_specialty": "",
    "clinic_address": "",
}
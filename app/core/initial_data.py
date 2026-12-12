from app.enums import PERMISSIONS, PermissionKey


ROLES = [
    "Admin",
    "Doctor",
    "Receptionist",
]

ROLE_PERMISSIONS = {
    "Admin": PERMISSIONS,

    "Doctor": [
        PermissionKey.PATIENTS_VIEW.value,
        PermissionKey.APPOINTMENTS_VIEW.value,
        PermissionKey.APPOINTMENTS_EDIT.value,
        PermissionKey.VISITS_VIEW.value,
        PermissionKey.VISITS_CREATE.value,
        PermissionKey.VISITS_EDIT.value,
        PermissionKey.PRESCRIPTIONS_VIEW.value,
        PermissionKey.PRESCRIPTIONS_EDIT.value,
        PermissionKey.PRESCRIPTIONS_PRINT.value,
        PermissionKey.LAB_ORDERS_VIEW.value,
        PermissionKey.LAB_ORDERS_EDIT.value,
        PermissionKey.LAB_ORDERS_PRINT.value,
    ],

    "Receptionist": [
        PermissionKey.PATIENTS_VIEW.value,
        PermissionKey.PATIENTS_CREATE.value,
        PermissionKey.PATIENTS_EDIT.value,
        PermissionKey.APPOINTMENTS_VIEW.value,
        PermissionKey.APPOINTMENTS_CREATE.value,
        PermissionKey.APPOINTMENTS_EDIT.value,
        PermissionKey.BILLING_VIEW.value,
        PermissionKey.BILLING_PAY.value,
        PermissionKey.DOCTORS_VIEW.value,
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
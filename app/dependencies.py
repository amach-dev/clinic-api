from typing import Annotated

from fastapi import Depends, Query, HTTPException, status
from sqlalchemy.orm import Session
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_access_token
from app.models.user import User
from app.db.database import get_db
from app.repositories.patient_repository import PatientRepository
from app.services.patient_service import PatientService
from app.repositories.appointment_repository import AppointmentRepository
from app.services.appointment_service import AppointmentService
from app.services.appointment_realtime_service import AppointmentRealtimeService
from app.repositories.setting_repository import SettingRepository
from app.services.setting_service import SettingService
from app.repositories.visit_repository import VisitRepository
from app.services.visit_service import VisitService
from app.repositories.prescription_repository import PrescriptionRepository
from app.services.prescription_service import PrescriptionService
from app.repositories.lab_order_repository import LabOrderRepository
from app.services.lab_order_service import LabOrderService
from app.repositories.billing_repository import BillingRepository
from app.services.billing_service import BillingService
from app.services.billing_realtime_service import BillingRealtimeService
from app.services.appointment_completion_service import AppointmentCompletionService
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.repositories.role_repository import RoleRepository
from app.services.setup_service import SetupService
from app.services.permission_service import PermissionService
from app.repositories.dashboard_repository import DashboardRepository
from app.services.dashboard_service import DashboardService
from app.repositories.report_repository import ReportRepository
from app.services.report_service import ReportService
from app.repositories.permission_repository import PermissionRepository
from app.services.user_service import UserService
from app.services.role_service import RoleService
from app.repositories.auth_session_repository import AuthSessionRepository
from app.services.refresh_token_service import RefreshTokenService
from app.repositories.notification_repository import NotificationRepository
from app.services.notification_service import NotificationService
from app.services.backup_service import BackupService
from app.repositories.doctor_repository import DoctorRepository
from app.services.doctor_service import DoctorService
from app.repositories.doctor_time_off_repository import (
    DoctorTimeOffRepository
)
from app.services.doctor_time_off_service import (
    DoctorTimeOffService
)



bearer_scheme = HTTPBearer(auto_error=False)





def get_notification_repository(
    db: Annotated[Session, Depends(get_db)]
) -> NotificationRepository:
    return NotificationRepository(db)


def get_billing_realtime_service(
    notification_repository: Annotated[
        NotificationRepository,
        Depends(get_notification_repository),
    ],
) -> BillingRealtimeService:
    return BillingRealtimeService(notification_repository)


def get_appointment_realtime_service(
    notification_repository: Annotated[
        NotificationRepository,
        Depends(get_notification_repository),
    ],
) -> AppointmentRealtimeService:
    return AppointmentRealtimeService(notification_repository)


def get_notification_service(
    db: Annotated[Session, Depends(get_db)]
) -> NotificationService:
    return NotificationService(db)

def get_backup_service(
    db: Annotated[Session, Depends(get_db)],
    notification_service: Annotated[
        NotificationService,
        Depends(get_notification_service),
    ],
) -> BackupService:

    return BackupService(
        db=db,
        notification_service=notification_service,
    )
    
def get_dashboard_repository(
    db: Annotated[Session, Depends(get_db)]
) -> DashboardRepository:
    return DashboardRepository(db)


def get_dashboard_service(
    repository: Annotated[
        DashboardRepository,
        Depends(get_dashboard_repository)
    ]
) -> DashboardService:
    return DashboardService(repository)


def get_report_repository(
    db: Annotated[Session, Depends(get_db)]
) -> ReportRepository:
    return ReportRepository(db)


def get_report_service(
    repository: Annotated[
        ReportRepository,
        Depends(get_report_repository)
    ]
) -> ReportService:
    return ReportService(repository)


def get_permission_repository(
    db: Annotated[Session, Depends(get_db)]
) -> PermissionRepository:
    return PermissionRepository(db)


def get_user_repository(
    db: Annotated[Session, Depends(get_db)]
) -> UserRepository:
    return UserRepository(db)


def get_role_repository(
    db: Annotated[Session, Depends(get_db)]
) -> RoleRepository:
    return RoleRepository(db)


def get_permission_service(
    repository: Annotated[
        UserRepository,
        Depends(get_user_repository)
    ],
    permission_repository: Annotated[
        PermissionRepository,
        Depends(get_permission_repository)
    ],
) -> PermissionService:
    return PermissionService(repository, permission_repository)

def get_auth_session_repository(
    db: Annotated[Session, Depends(get_db)]
) -> AuthSessionRepository:

    return AuthSessionRepository(db)

def get_refresh_token_service(
    db: Annotated[Session, Depends(get_db)],

    session_repository: Annotated[
        AuthSessionRepository,
        Depends(get_auth_session_repository)
    ],

    user_repository: Annotated[
        UserRepository,
        Depends(get_user_repository)
    ],
) -> RefreshTokenService:

    return RefreshTokenService(
        db=db,
        session_repository=session_repository,
        user_repository=user_repository,
    )

def get_user_service(
    db: Annotated[Session, Depends(get_db)],
    user_repository: Annotated[
        UserRepository,
        Depends(get_user_repository)
    ],
    role_repository: Annotated[
        RoleRepository,
        Depends(get_role_repository)
    ],
    permission_repository: Annotated[
        PermissionRepository,
        Depends(get_permission_repository)
    ],
    permission_service: Annotated[
        PermissionService,
        Depends(get_permission_service)
    ],
    refresh_token_service: Annotated[
        RefreshTokenService,
        Depends(get_refresh_token_service)
    ],
) -> UserService:

    return UserService(
        db=db,
        user_repository=user_repository,
        role_repository=role_repository,
        permission_repository=permission_repository,
        permission_service=permission_service,
        refresh_token_service=refresh_token_service,
    )


def get_role_service(
    role_repository: Annotated[
        RoleRepository,
        Depends(get_role_repository)
    ],
) -> RoleService:
    return RoleService(
        role_repository=role_repository,
    )




def get_patient_repository(
    db: Annotated[Session, Depends(get_db)]
) -> PatientRepository:

    return PatientRepository(db)


def get_doctor_repository(
    db: Annotated[Session, Depends(get_db)]
) -> DoctorRepository:

    return DoctorRepository(db)


def get_doctor_time_off_repository(
    db: Annotated[Session, Depends(get_db)]
) -> DoctorTimeOffRepository:

    return DoctorTimeOffRepository(db)

def get_patient_service(
    repository: Annotated[
        PatientRepository,
        Depends(get_patient_repository)
    ],
) -> PatientService:

    return PatientService(repository)


def get_setting_repository(
    db: Annotated[Session, Depends(get_db)]
) -> SettingRepository:

    return SettingRepository(db)


def get_setting_service(
    repository: Annotated[
        SettingRepository,
        Depends(get_setting_repository)
    ],
    db: Annotated[Session, Depends(get_db)]
) -> SettingService:

    return SettingService(repository, db)


def get_appointment_repository(
    db: Annotated[Session, Depends(get_db)]
) -> AppointmentRepository:

    return AppointmentRepository(db)


def get_appointment_service(
    appointment_repository: Annotated[
        AppointmentRepository,
        Depends(get_appointment_repository)
    ],

    patient_repository: Annotated[
        PatientRepository,
        Depends(get_patient_repository)
    ],

    setting_repository: Annotated[
        SettingRepository,
        Depends(get_setting_repository)
    ],

    doctor_repository: Annotated[
        DoctorRepository,
        Depends(get_doctor_repository)
    ],

    doctor_time_off_repository: Annotated[
        DoctorTimeOffRepository,
        Depends(get_doctor_time_off_repository)
    ],

) -> AppointmentService:

    return AppointmentService(
        appointment_repository=appointment_repository,
        patient_repository=patient_repository,
        setting_repository=setting_repository,
        doctor_repository=doctor_repository,
        doctor_time_off_repository=doctor_time_off_repository,
    )

def get_pagination(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100)
) -> dict:

    return {
        "page": page,
        "limit": limit,
        "skip": (page - 1) * limit,
    }


def get_visit_repository(
    db: Annotated[Session, Depends(get_db)]
) -> VisitRepository:

    return VisitRepository(db)


def get_visit_service(
    repository: Annotated[
        VisitRepository,
        Depends(get_visit_repository)
    ]
) -> VisitService:

    return VisitService(repository)


def get_prescription_repository(
    db: Annotated[Session, Depends(get_db)]
) -> PrescriptionRepository:

    return PrescriptionRepository(db)


def get_prescription_service(
    repository: Annotated[
        PrescriptionRepository,
        Depends(get_prescription_repository)
    ]
) -> PrescriptionService:

    return PrescriptionService(repository)


def get_lab_order_repository(
    db: Annotated[Session, Depends(get_db)]
) -> LabOrderRepository:

    return LabOrderRepository(db)


def get_lab_order_service(
    repository: Annotated[
        LabOrderRepository,
        Depends(get_lab_order_repository)
    ]
) -> LabOrderService:

    return LabOrderService(repository)

def get_billing_repository(
    db: Annotated[Session, Depends(get_db)]
) -> BillingRepository:

    return BillingRepository(db)


def get_billing_service(
    repository: Annotated[
        BillingRepository,
        Depends(get_billing_repository)
    ],
) -> BillingService:

    return BillingService(repository)


def get_appointment_completion_service(
    db: Annotated[Session, Depends(get_db)],

    appointment_repository: Annotated[
        AppointmentRepository,
        Depends(get_appointment_repository)
    ],

    visit_repository: Annotated[
        VisitRepository,
        Depends(get_visit_repository)
    ],

    prescription_repository: Annotated[
        PrescriptionRepository,
        Depends(get_prescription_repository)
    ],

    lab_order_repository: Annotated[
        LabOrderRepository,
        Depends(get_lab_order_repository)
    ],

    billing_repository: Annotated[
        BillingRepository,
        Depends(get_billing_repository)
    ],

) -> AppointmentCompletionService:

    return AppointmentCompletionService(
        db=db,
        appointment_repository=appointment_repository,
        visit_repository=visit_repository,
        prescription_repository=prescription_repository,
        lab_order_repository=lab_order_repository,
        billing_repository=billing_repository,
    )




    

def get_auth_service(
    repository: Annotated[
        UserRepository,
        Depends(get_user_repository)
    ],

    refresh_token_service: Annotated[
        RefreshTokenService,
        Depends(get_refresh_token_service)
    ],
) -> AuthService:

    return AuthService(
        repository=repository,
        refresh_token_service=refresh_token_service,
    )

def get_setup_service(
    db: Annotated[Session, Depends(get_db)]
) -> SetupService:
    user_repository = UserRepository(db)
    role_repository = RoleRepository(db)

    return SetupService(
        db=db,
        user_repository=user_repository,
        role_repository=role_repository,
    )


    
def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme)
    ],
    repository: Annotated[
        UserRepository,
        Depends(get_user_repository)
    ],
) -> User:

    # Ensure token exists
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Decode and validate JWT
    payload = decode_access_token(credentials.credentials)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Extract user ID from token
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Retrieve user from database
    user = repository.get_by_id(user_id)

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_permission(permission_key: str):

    def permission_checker(
        current_user: Annotated[
            User,
            Depends(get_current_user)
        ],
        service: Annotated[
            PermissionService,
            Depends(get_permission_service)
        ],
    ) -> User:

        allowed = service.has_permission(
            user_id=current_user.id,
            role_id=current_user.role_id,
            permission_key=permission_key,
        )

        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission required: {permission_key}",
            )

        return current_user

    return permission_checker


def get_doctor_service(
    doctor_repository: Annotated[
        DoctorRepository,
        Depends(get_doctor_repository)
    ],

    user_repository: Annotated[
        UserRepository,
        Depends(get_user_repository)
    ],

) -> DoctorService:

    return DoctorService(
        doctor_repository=doctor_repository,
        user_repository=user_repository,
    )

def get_doctor_time_off_service(
    doctor_repository: Annotated[
        DoctorRepository,
        Depends(get_doctor_repository)
    ],

    time_off_repository: Annotated[
        DoctorTimeOffRepository,
        Depends(get_doctor_time_off_repository)
    ],

) -> DoctorTimeOffService:

    return DoctorTimeOffService(
        doctor_repository=doctor_repository,
        time_off_repository=time_off_repository,
    )
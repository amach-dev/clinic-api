from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.initial_data import (
    ROLES,
    ROLE_PERMISSIONS,
    ROLE_PERMISSIONS_VERSION,
    SETTINGS,
)
from app.enums import PERMISSIONS

from app.models.role import Role
from app.models.permission import Permission
from app.models.setting import Setting
from app.models.system_metadata import SystemMetadata


RBAC_VERSION_KEY = "rbac_defaults_version"


def seed_initial_data(db: Session) -> None:

    with db.begin():

        # 1. Create missing roles
        for role_name in ROLES:
            role = db.scalar(
                select(Role).where(Role.name == role_name)
            )

            if role is None:
                db.add(Role(name=role_name))

        db.flush()

        # 2. Create missing permissions
        for permission_key in PERMISSIONS:
            permission = db.scalar(
                select(Permission).where(
                    Permission.key == permission_key
                )
            )

            if permission is None:
                db.add(Permission(key=permission_key))

        db.flush()

        # 3. Create missing settings without overwriting existing values
        existing_setting_keys = set(
            db.scalars(
                select(Setting.key).where(
                    Setting.key.in_(SETTINGS)
                )
            ).all()
        )

        for key, value in SETTINGS.items():
            if key not in existing_setting_keys:
                db.add(Setting(key=key, value=value))

        db.flush()

        # 4. Lock Admin role to serialize initialization
        admin_role = db.scalar(
            select(Role)
            .where(Role.name == "Admin")
            .with_for_update()
        )

        if admin_role is None:
            raise RuntimeError("Admin role is missing")

        roles = db.scalars(select(Role)).all()
        permissions = db.scalars(select(Permission)).all()

        roles_by_name = {
            role.name: role
            for role in roles
        }

        permissions_by_key = {
            permission.key: permission
            for permission in permissions
        }



        db.flush()

        # 5. Check current RBAC defaults version
        version_record = db.get(
            SystemMetadata,
            RBAC_VERSION_KEY
        )

        try:
            current_version = (
                int(version_record.value)
                if version_record is not None
                else 0
            )
        except ValueError as exc:
            raise RuntimeError(
                "Invalid RBAC defaults version"
            ) from exc

        # Already initialized
        if current_version >= ROLE_PERMISSIONS_VERSION:
            return

        # 6. Load roles and permissions
        # 7. Validate default configuration
        if set(ROLE_PERMISSIONS.keys()) != set(ROLES):
            raise RuntimeError(
                "ROLE_PERMISSIONS must define every role"
            )

        # 8. Apply default permissions
        for role_name, permission_keys in ROLE_PERMISSIONS.items():

            role = roles_by_name.get(role_name)

            if role is None:
                raise RuntimeError(
                    f"Role not found: {role_name}"
                )

            missing_permissions = (
                set(permission_keys)
                - set(permissions_by_key.keys())
            )

            if missing_permissions:
                raise RuntimeError(
                    f"Unknown permissions for {role_name}: "
                    f"{sorted(missing_permissions)}"
                )

            role.permissions = [
                permissions_by_key[key]
                for key in permission_keys
            ]

        # 9. Save initialization version
        if version_record is None:
            version_record = SystemMetadata(
                key=RBAC_VERSION_KEY,
                value=str(ROLE_PERMISSIONS_VERSION),
            )
            db.add(version_record)
        else:
            version_record.value = str(
                ROLE_PERMISSIONS_VERSION
            )

        db.flush()
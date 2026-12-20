from datetime import time

from sqlalchemy.orm import Session

from app.repositories.setting_repository import SettingRepository


class DuplicateSettingKeyError(Exception):
    pass


class SettingNotFoundError(Exception):
    pass


class InvalidSettingValueError(Exception):
    pass


class SettingService:

    def __init__(self, repository: SettingRepository, db: Session):
        self.repository = repository
        self.db = db

    def get_settings(self):
        return self.repository.get_all()

    def get_setting(self, key: str):
        return self.repository.get_by_key(key)

    def update_setting(self, key: str, value: str):
        try:
            return self.update_many([(key, value)])[0]
        except SettingNotFoundError:
            return None

    def update_many(self, settings: list[tuple[str, str]]):
        seen_keys: set[str] = set()
        duplicate_keys: set[str] = set()

        for key, _ in settings:
            if key in seen_keys:
                duplicate_keys.add(key)
            seen_keys.add(key)

        if duplicate_keys:
            duplicate_list = ", ".join(sorted(duplicate_keys))
            raise DuplicateSettingKeyError(
                f"Duplicate setting keys: {duplicate_list}"
            )

        try:
            values = dict(settings)

            if "clinic_name" in values:
                clinic_name = values["clinic_name"].strip()

                if not clinic_name:
                    raise InvalidSettingValueError(
                        "Clinic name cannot be empty"
                    )

                values["clinic_name"] = clinic_name

            working_hour_keys = {
                "working_start",
                "working_end",
            }

            if working_hour_keys.intersection(values):
                current_hours = self.repository.get_working_hours_for_update()
                effective_hours = {
                    **current_hours,
                    **{
                        key: values[key]
                        for key in working_hour_keys
                        if key in values
                    },
                }

                try:
                    working_start = time.fromisoformat(
                        effective_hours["working_start"].strip()
                    )
                    working_end = time.fromisoformat(
                        effective_hours["working_end"].strip()
                    )
                except (KeyError, ValueError, AttributeError) as exc:
                    raise InvalidSettingValueError(
                        "Clinic working hours must contain valid opening and closing times"
                    ) from exc

                if (
                    working_start.tzinfo is not None
                    or working_end.tzinfo is not None
                    or working_start >= working_end
                ):
                    raise InvalidSettingValueError(
                        "Opening time must be earlier than closing time"
                    )

            updated_settings, missing_keys = self.repository.update_many(
                values
            )

            if missing_keys:
                missing_list = ", ".join(missing_keys)
                raise SettingNotFoundError(
                    f"Settings not found: {missing_list}"
                )

            self.db.commit()

            for setting in updated_settings:
                self.db.refresh(setting)

        except Exception:
            self.db.rollback()
            raise

        return updated_settings
from sqlalchemy.orm import Session

from app.repositories.setting_repository import SettingRepository


class DuplicateSettingKeyError(Exception):
    pass


class SettingNotFoundError(Exception):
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
            updated_settings, missing_keys = self.repository.update_many(
                dict(settings)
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
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.setting import Setting


class SettingRepository:

    def __init__(self, db: Session):
        self.db = db

    def get_all(self) -> list[Setting]:

        statement = select(Setting).order_by(Setting.id)

        return list(self.db.scalars(statement).all())

    def get_by_key(self, key: str) -> Setting | None:

        statement = select(Setting).where(
            Setting.key == key
        )

        return self.db.scalar(statement)

    def update_value(
        self,
        key: str,
        value: str
    ) -> Setting | None:

        settings, missing_keys = self.update_many({key: value})

        if missing_keys:
            return None

        return settings[0]

    def update_many(
        self,
        values: dict[str, str]
    ) -> tuple[list[Setting], list[str]]:

        if not values:
            return [], []

        statement = (
            select(Setting)
            .where(Setting.key.in_(values))
            .order_by(Setting.id)
        )
        existing_settings = list(self.db.scalars(statement).all())
        settings_by_key = {
            setting.key: setting
            for setting in existing_settings
        }
        missing_keys = [
            key
            for key in values
            if key not in settings_by_key
        ]

        if missing_keys:
            return [], missing_keys

        for key, value in values.items():
            settings_by_key[key].value = value

        return [
            settings_by_key[key]
            for key in values
        ], []
    
    def get_working_hours_for_update(self) -> dict[str, str]:

        statement = (
            select(Setting)
            .where(
                Setting.key.in_([
                    "working_start",
                    "working_end",
                ])
            )
            .order_by(Setting.key)
            .with_for_update()
        )

        settings = self.db.scalars(statement).all()

        return {
            setting.key: setting.value
            for setting in settings
        }
        
    def get_working_hours(self) -> dict[str, str]:

        statement = (
            select(Setting)
            .where(
                Setting.key.in_([
                    "working_start",
                    "working_end",
                ])
            )
            .order_by(Setting.key)
        )

        settings = self.db.scalars(statement).all()

        return {
            setting.key: setting.value
            for setting in settings
        }
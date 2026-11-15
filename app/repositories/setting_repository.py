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

        setting = self.get_by_key(key)

        if setting is None:
            return None

        try:
            setting.value = value

            self.db.commit()
            self.db.refresh(setting)

        except Exception:
            self.db.rollback()
            raise

        return setting
    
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
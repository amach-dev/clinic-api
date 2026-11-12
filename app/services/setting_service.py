from app.repositories.setting_repository import SettingRepository


class SettingService:

    def __init__(self, repository: SettingRepository):
        self.repository = repository

    def get_settings(self):
        return self.repository.get_all()

    def get_setting(self, key: str):
        return self.repository.get_by_key(key)

    def update_setting(self, key: str, value: str):
        return self.repository.update_value(key, value)
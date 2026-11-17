from pydantic import BaseModel, ConfigDict


class SettingResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    key: str
    value: str


class SettingUpdate(BaseModel):

    value: str


class SettingUpdateItem(BaseModel):

    key: str
    value: str


class SettingUpdateMany(BaseModel):

    settings: list[SettingUpdateItem]
from pydantic import BaseModel


class PermissionCategory(BaseModel):
    module: str
    permissions: list[str]


class PermissionCatalogResponse(BaseModel):
    categories: list[PermissionCategory]

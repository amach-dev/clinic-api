from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class UserCreate(BaseModel):
    user_name: str = Field(min_length=1, max_length=100)
    display_name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(default=None, min_length=10, max_length=10)
    password: str = Field(min_length=8, max_length=128)
    role_id: int = Field(gt=0)
    is_active: bool = True

    @field_validator("user_name", "display_name")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")
        return value


class UserUpdate(BaseModel):
    user_name: str | None = Field(default=None, min_length=1, max_length=100)
    display_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )
    phone: str | None = Field(
        default=None,
        min_length=10,
        max_length=10,
    )
    role_id: int | None = Field(default=None, gt=0)

    @field_validator("user_name", "display_name")
    @classmethod
    def validate_text(cls, value: str | None) -> str | None:
        if value is None:
            return value

        value = value.strip()
        if not value:
            raise ValueError("This field cannot be empty")

        return value

    @model_validator(mode="after")
    def validate_update(self) -> "UserUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        for field in ("user_name", "display_name", "role_id"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        return self


class UserPasswordUpdate(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


class UserStatusUpdate(BaseModel):
    is_active: bool


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_name: str
    display_name: str
    phone: str | None
    role_id: int
    role_name: str
    is_active: bool
    password_updated_at: datetime | None
    created_at: datetime
    updated_at: datetime | None


class UserListResponse(BaseModel):
    items: list[UserResponse]
    total_count: int
    page: int
    limit: int


class UserOptionResponse(BaseModel):
    id: int
    user_name: str
    display_name: str


class UserPermissionOverrideUpdate(BaseModel):
    permission_key: str = Field(min_length=1, max_length=150)
    is_allowed: bool


class UserPermissionsUpdate(BaseModel):
    overrides: list[UserPermissionOverrideUpdate]


class UserPermissionState(BaseModel):
    permission_key: str
    is_allowed: bool | None
    state: Literal["Allow", "Deny", "Inherit"]


class UserPermissionsResponse(BaseModel):
    user_id: int
    role_permissions: list[str]
    overrides: list[UserPermissionState]
    effective_permissions: list[str]
    
    
    
class UserProfileUpdate(BaseModel):
    user_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    display_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )

    phone: str | None = Field(
        default=None,
        min_length=10,
        max_length=10,
    )

    @field_validator("user_name", "display_name")
    @classmethod
    def validate_text(cls, value: str | None) -> str | None:
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty")

        return value

    @model_validator(mode="after")
    def validate_update(self) -> "UserProfileUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        for field in ("user_name", "display_name"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        return self
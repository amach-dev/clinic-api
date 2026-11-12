from pydantic import BaseModel, Field, field_validator


class LoginRequest(BaseModel):

    user_name: str = Field(
        min_length=1,
        max_length=100
    )

    password: str = Field(
        min_length=1,
        max_length=128
    )


class TokenResponse(BaseModel):

    access_token: str

    token_type: str = "bearer"




class SetupRequest(BaseModel):
    user_name: str = Field(min_length=1, max_length=100)
    display_name: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("user_name", "display_name")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("This field cannot be empty")

        return value


class SetupResponse(BaseModel):
    message: str


class CurrentUserResponse(BaseModel):
    id: int
    user_name: str
    display_name: str
    role_name: str
    permissions: list[str]
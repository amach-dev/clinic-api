from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)


class LabOrderCreate(BaseModel):

    visit_id: int = Field(gt=0)

    test_name: str = Field(
        min_length=1,
        max_length=255
    )

    instructions: str | None = None


class LabOrderUpdate(BaseModel):

    test_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=255
    )

    instructions: str | None = None

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")

        if (
            "test_name" in self.model_fields_set
            and self.test_name is None
        ):
            raise ValueError("Test name cannot be null")

        return self


class LabOrderResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: int
    visit_id: int
    test_name: str
    instructions: str | None
    created_at: datetime
    updated_at: datetime | None
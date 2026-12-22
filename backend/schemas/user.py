
from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    ConfigDict
)

from backend.models.user import UserRole
from pydantic import SecretStr, field_validator

class UserCreate(BaseModel):

    model_config = ConfigDict(extra="forbid")

    email: EmailStr

    full_name: str = Field(
        min_length=2,
        max_length=150
    )

    password: SecretStr = Field(
        min_length=15,
        max_length=128
    )

    @field_validator("full_name", mode="before")
    @classmethod
    def normalize_full_name(cls, value):

        if isinstance(value, str):
            return value.strip()

        return value


class UserResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True
    )
    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    organization_id: int

class UserLogin(BaseModel):

    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: SecretStr = Field(
        min_length=1,
        max_length=128
    )

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int

class RefreshTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    refresh_token: SecretStr = Field(
        min_length=1,
        max_length=256
    )
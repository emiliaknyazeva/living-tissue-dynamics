import os
from functools import lru_cache

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class AuthSettings(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    username: str = Field(min_length=1)
    password: SecretStr = Field(min_length=1)
    jwt_secret: SecretStr = Field(min_length=32)
    token_minutes: int = Field(default=60, gt=0)


@lru_cache(maxsize=1)
def get_auth_settings() -> AuthSettings:
    return AuthSettings.model_validate({
        "username": os.getenv("APP_USERNAME"),
        "password": os.getenv("APP_PASSWORD"),
        "jwt_secret": os.getenv("JWT_SECRET"),
        "token_minutes": os.getenv("ACCESS_TOKEN_MINUTES", "60"),
    })

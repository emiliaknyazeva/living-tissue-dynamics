from typing import Literal

from pydantic import BaseModel, Field, SecretStr


class TokenRequest(BaseModel):
    username: str = Field(min_length=1)
    password: SecretStr = Field(min_length=1)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"

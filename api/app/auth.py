from datetime import datetime, timedelta, timezone
from secrets import compare_digest
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import SecretStr

from .config import AuthSettings, get_auth_settings

ALGORITHM = "HS256"
bearer = HTTPBearer(auto_error=False, bearerFormat="JWT", description="Токен из POST /auth/token")
AuthConfig = Annotated[AuthSettings, Depends(get_auth_settings)]


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Требуется действительная авторизация",
        headers={"WWW-Authenticate": "Bearer"},
    )


def issue_token(username: str, password: SecretStr, settings: AuthSettings) -> str:
    username_ok = compare_digest(username.encode(), settings.username.encode())
    password_ok = compare_digest(
        password.get_secret_value().encode(), settings.password.get_secret_value().encode()
    )
    if not (username_ok and password_ok):
        raise unauthorized()

    now = datetime.now(timezone.utc)
    claims = {"sub": settings.username, "iat": now, "exp": now + timedelta(minutes=settings.token_minutes)}
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    settings: AuthConfig,
) -> str:
    if credentials is None:
        raise unauthorized()
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        raise unauthorized() from None
    if claims["sub"] != settings.username:
        raise unauthorized()
    return settings.username


CurrentUser = Annotated[str, Depends(current_user)]

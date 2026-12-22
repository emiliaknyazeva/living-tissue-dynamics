from fastapi import APIRouter

from .auth import AuthConfig, issue_token
from .auth_schemas import TokenRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["Авторизация"])


@router.post("/token", response_model=TokenResponse, summary="Получить токен доступа")
def login(body: TokenRequest, settings: AuthConfig) -> TokenResponse:
    return TokenResponse(access_token=issue_token(body.username, body.password, settings))

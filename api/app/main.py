from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from . import auth_routes, experiments
from .config import get_auth_settings


class ServiceInfo(BaseModel):
    name: str
    scenario: str
    description: str
    version: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_auth_settings()
    yield


def create_app() -> FastAPI:
    application = FastAPI(
        title="Living Tissue Dynamics",
        version="1.0.0",
        description="Конфигурации экспериментов по прогнозу движения клеток и ошибки ADE/FDE в пикселях.",
        lifespan=lifespan,
    )

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Поля input и ctx могут содержать пароль или неконечное число.
        errors = [{key: issue[key] for key in ("type", "loc", "msg")} for issue in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    @application.get("/info", response_model=ServiceInfo, tags=["Сервис"], summary="Описание сервиса")
    def info() -> ServiceInfo:
        return ServiceInfo(
            name=application.title,
            scenario="experiment-registry",
            description="Реестр экспериментов по прогнозированию траекторий клеток.",
            version=application.version,
        )

    application.include_router(auth_routes.router)
    application.include_router(experiments.router)
    return application


app = create_app()

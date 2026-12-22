from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from sqlalchemy.orm import Session

from . import experiment_service as service
from .auth import CurrentUser
from .db import get_session
from .models import Experiment
from .schemas import ExperimentCreate, ExperimentRead


router = APIRouter(prefix="/experiments", tags=["Эксперименты"])
DatabaseSession = Annotated[Session, Depends(get_session)]
ExperimentID = Annotated[int, Path(gt=0, le=2_147_483_647)]
missing = {404: {"description": "Эксперимент не найден"}}
auth_required = {401: {"description": "Требуется действительный Bearer-токен"}}


@router.get("", response_model=list[ExperimentRead], summary="Получить страницу экспериментов")
def list_experiments(
    session: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
    model: Annotated[str | None, Query(max_length=120, pattern=r"^[^\x00]*$", description="Точное название варианта модели")] = None,
) -> list[Experiment]:
    return service.list_experiments(session, model, limit, offset)


@router.get("/{experiment_id}", response_model=ExperimentRead, responses=missing, summary="Получить результат прогона")
def get_experiment(experiment_id: ExperimentID, session: DatabaseSession) -> Experiment:
    try:
        return service.get_experiment(session, experiment_id)
    except service.ExperimentNotFound:
        raise HTTPException(404, "Эксперимент не найден") from None


@router.post("", response_model=ExperimentRead, status_code=status.HTTP_201_CREATED,
             responses=auth_required, summary="Сохранить конфигурацию и метрики прогона")
def create_experiment(data: ExperimentCreate, user: CurrentUser, session: DatabaseSession) -> Experiment:
    return service.create_experiment(session, data, user)


@router.delete("/{experiment_id}", response_class=Response, status_code=status.HTTP_204_NO_CONTENT,
               responses={**missing, **auth_required, 403: {"description": "Архивная или чужая запись"}},
               summary="Удалить собственный эксперимент")
def delete_experiment(experiment_id: ExperimentID, user: CurrentUser, session: DatabaseSession) -> Response:
    try:
        service.delete_experiment(session, experiment_id, user)
    except service.ExperimentNotFound:
        raise HTTPException(404, "Эксперимент не найден") from None
    except service.ExperimentDeleteForbidden:
        raise HTTPException(403, "Недостаточно прав на удаление этого эксперимента") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)

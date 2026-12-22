from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Experiment
from .schemas import ExperimentCreate


class ExperimentNotFound(Exception):
    pass


class ExperimentDeleteForbidden(Exception):
    pass


def list_experiments(session: Session, model: str | None, limit: int, offset: int) -> list[Experiment]:
    query = select(Experiment)
    if model is not None:
        query = query.where(Experiment.model == model)
    return list(session.scalars(query.order_by(Experiment.id).offset(offset).limit(limit)))


def get_experiment(session: Session, experiment_id: int) -> Experiment:
    experiment = session.get(Experiment, experiment_id)
    if experiment is None:
        raise ExperimentNotFound
    return experiment


def create_experiment(session: Session, data: ExperimentCreate, owner: str) -> Experiment:
    experiment = Experiment(**data.model_dump(), owner=owner)
    session.add(experiment)
    session.commit()
    return experiment


def delete_experiment(session: Session, experiment_id: int, owner: str) -> None:
    query = select(Experiment).where(Experiment.id == experiment_id).with_for_update()
    experiment = session.scalar(query)
    if experiment is None:
        raise ExperimentNotFound
    if experiment.source_key is not None or experiment.owner != owner:
        raise ExperimentDeleteForbidden
    session.delete(experiment)
    session.commit()

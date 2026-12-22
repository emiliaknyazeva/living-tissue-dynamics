"""Загрузить опубликованные результаты экспериментов из ноутбука проекта."""
import csv
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from .db import get_engine
from .models import Experiment

DATA = Path(__file__).parent / "data" / "rollouts.csv"


def load_archive(session: Session) -> int:
    """Загрузить снимок экспериментов; уникальный ключ защищает от повторного импорта."""
    with DATA.open(encoding="utf-8", newline="") as stream:
        rows = []
        for row in csv.DictReader(stream):
            key = f"eda-v1:{row['model']}:{row['seed']}:{row['window_start']}"
            rows.append({
                "source_key": key,
                "owner": "project-archive",
                "dataset": "Fluo-N2DH-SIM+",
                "model": row["model"],
                "seed": int(row["seed"]),
                "window_start": int(row["window_start"]),
                "horizon": 50,
                "cells": int(row["cells"]),
                "ade_px": float(row["ade_px"]),
                "fde_px": float(row["fde_px"]),
                "graph_mode": "dynamic",
            })
    dialect = session.get_bind().dialect.name
    insert = {"postgresql": pg_insert, "sqlite": sqlite_insert}[dialect]
    stmt = insert(Experiment).values(rows).on_conflict_do_nothing(index_elements=["source_key"])
    return len(session.scalars(stmt.returning(Experiment.id)).all())


if __name__ == "__main__":
    with Session(get_engine()) as session, session.begin():
        count = load_archive(session)
    print(f"Добавлено экспериментов: {count}")

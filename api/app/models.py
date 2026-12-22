from sqlalchemy import CheckConstraint, Float, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Experiment(Base):
    __tablename__ = "experiments"
    __table_args__ = (
        CheckConstraint("seed >= 0 AND window_start >= 0", name="ck_experiments_seed_window"),
        CheckConstraint("horizon > 0 AND cells > 0", name="ck_experiments_horizon_cells"),
        CheckConstraint("ade_px >= 0 AND fde_px >= 0", name="ck_experiments_errors"),
        CheckConstraint("graph_mode IN ('dynamic','fixed','oracle')", name="ck_experiments_graph_mode"),
        UniqueConstraint("source_key", name="uq_experiments_source_key"),
        Index("ix_experiments_model_id", "model", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset: Mapped[str] = mapped_column(String(120))
    model: Mapped[str] = mapped_column(String(120))
    seed: Mapped[int]
    window_start: Mapped[int]
    horizon: Mapped[int]
    cells: Mapped[int]
    graph_mode: Mapped[str] = mapped_column(String(12), default="dynamic")
    ade_px: Mapped[float] = mapped_column(Float)
    fde_px: Mapped[float] = mapped_column(Float)
    owner: Mapped[str] = mapped_column(Text)
    source_key: Mapped[str | None] = mapped_column(String(200))

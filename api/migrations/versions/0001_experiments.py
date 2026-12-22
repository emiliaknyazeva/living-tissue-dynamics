"""Create the experiment registry."""

from alembic import op
import sqlalchemy as sa


revision = "0001_experiments"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "experiments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("dataset", sa.String(120), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("window_start", sa.Integer(), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("cells", sa.Integer(), nullable=False),
        sa.Column("graph_mode", sa.String(12), nullable=False),
        sa.Column("ade_px", sa.Float(), nullable=False),
        sa.Column("fde_px", sa.Float(), nullable=False),
        sa.Column("owner", sa.Text(), nullable=False),
        sa.Column("source_key", sa.String(200), nullable=True),
        sa.CheckConstraint("seed >= 0 AND window_start >= 0", name="ck_experiments_seed_window"),
        sa.CheckConstraint("horizon > 0 AND cells > 0", name="ck_experiments_horizon_cells"),
        sa.CheckConstraint("ade_px >= 0 AND fde_px >= 0", name="ck_experiments_errors"),
        sa.CheckConstraint("graph_mode IN ('dynamic','fixed','oracle')", name="ck_experiments_graph_mode"),
        sa.UniqueConstraint("source_key", name="uq_experiments_source_key"),
    )
    op.create_index("ix_experiments_model_id", "experiments", ["model", "id"])


def downgrade() -> None:
    op.drop_table("experiments")

"""collaboration cycle sku allowlist

Revision ID: 0007_colaboracao_ciclo_skus
Revises: 0006_colaboracao_divisional
Create Date: 2026-07-09
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

from app.config import get_settings

revision = "0007_colaboracao_ciclo_skus"
down_revision = "0006_colaboracao_divisional"
branch_labels = None
depends_on = None

UUID = mssql.UNIQUEIDENTIFIER()


def _schema() -> str:
    return get_settings().db_schema or "dbo"


def upgrade() -> None:
    schema = _schema()
    op.add_column(
        "colaboracao_ciclo",
        sa.Column(
            "skus_liberados_configurados",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        schema=schema,
    )
    op.create_table(
        "colaboracao_sku_liberado",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("ciclo_id", UUID, nullable=False),
        sa.Column("codigo_sku", mssql.NVARCHAR(100), nullable=False),
        sa.Column("material", mssql.NVARCHAR(500), nullable=True),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("criado_em", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.Column("atualizado_em", mssql.DATETIME2(), nullable=True),
        sa.ForeignKeyConstraint(["ciclo_id"], [f"{schema}.colaboracao_ciclo.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ciclo_id", "codigo_sku", name="uq_colaboracao_sku_liberado"),
        schema=schema,
    )
    op.create_index(
        "ix_colaboracao_sku_liberado_ciclo",
        "colaboracao_sku_liberado",
        ["ciclo_id", "ativo"],
        schema=schema,
    )


def downgrade() -> None:
    schema = _schema()
    op.drop_index(
        "ix_colaboracao_sku_liberado_ciclo",
        table_name="colaboracao_sku_liberado",
        schema=schema,
    )
    op.drop_table("colaboracao_sku_liberado", schema=schema)
    op.drop_column("colaboracao_ciclo", "skus_liberados_configurados", schema=schema)

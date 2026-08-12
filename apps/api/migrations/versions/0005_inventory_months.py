"""inventory months operational parameters

Revision ID: 0005_inventory_months
Revises: 0004_operational_parameters
Create Date: 2026-06-12
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

from app.config import get_settings

revision = "0005_inventory_months"
down_revision = "0004_operational_parameters"
branch_labels = None
depends_on = None

UUID = mssql.UNIQUEIDENTIFIER()


def _schema() -> str:
    return get_settings().db_schema or "dbo"


def upgrade() -> None:
    schema = _schema()
    op.create_table(
        "stg_meses_estoque",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("importacao_id", UUID, nullable=False),
        sa.Column("arquivo_origem", mssql.NVARCHAR(500), nullable=False),
        sa.Column("aba_origem", mssql.NVARCHAR(255), nullable=True),
        sa.Column("linha_origem", sa.Integer(), nullable=False),
        sa.Column("divisional", mssql.NVARCHAR(255), nullable=False),
        sa.Column("canal", mssql.NVARCHAR(255), nullable=False),
        sa.Column("marca", mssql.NVARCHAR(255), nullable=False),
        sa.Column("curva", mssql.NVARCHAR(50), nullable=True),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("meses_estoque", sa.Numeric(18, 4), nullable=False),
        sa.ForeignKeyConstraint(
            ["importacao_id"], [f"{schema}.importacao_arquivo.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_table(
        "parametro_meses_estoque",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("divisional_id", UUID, nullable=False),
        sa.Column("canal_id", UUID, nullable=False),
        sa.Column("marca_id", UUID, nullable=False),
        sa.Column("curva", mssql.NVARCHAR(50), nullable=True),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("meses_estoque", sa.Numeric(18, 4), nullable=False),
        sa.Column("importacao_id", UUID, nullable=True),
        sa.ForeignKeyConstraint(
            ["divisional_id"], [f"{schema}.dim_divisional.id"]
        ),
        sa.ForeignKeyConstraint(["canal_id"], [f"{schema}.dim_canal.id"]),
        sa.ForeignKeyConstraint(["marca_id"], [f"{schema}.dim_marca.id"]),
        sa.ForeignKeyConstraint(
            ["importacao_id"], [f"{schema}.importacao_arquivo.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index(
        "ix_stg_meses_estoque_importacao",
        "stg_meses_estoque",
        ["importacao_id", "mes"],
        schema=schema,
    )
    op.create_index(
        "ix_parametro_meses_estoque_consulta",
        "parametro_meses_estoque",
        ["divisional_id", "canal_id", "marca_id", "mes"],
        schema=schema,
    )


def downgrade() -> None:
    schema = _schema()
    op.drop_index(
        "ix_parametro_meses_estoque_consulta",
        table_name="parametro_meses_estoque",
        schema=schema,
    )
    op.drop_index(
        "ix_stg_meses_estoque_importacao",
        table_name="stg_meses_estoque",
        schema=schema,
    )
    op.drop_table("parametro_meses_estoque", schema=schema)
    op.drop_table("stg_meses_estoque", schema=schema)

"""divisional collaboration cycles

Revision ID: 0006_colaboracao_divisional
Revises: 0005_inventory_months
Create Date: 2026-06-18
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

from app.config import get_settings

revision = "0006_colaboracao_divisional"
down_revision = "0005_inventory_months"
branch_labels = None
depends_on = None

UUID = mssql.UNIQUEIDENTIFIER()


def _schema() -> str:
    return get_settings().db_schema or "dbo"


def upgrade() -> None:
    schema = _schema()
    op.create_table(
        "colaboracao_ciclo",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("nome", mssql.NVARCHAR(255), nullable=False),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes_corte", sa.Integer(), nullable=False),
        sa.Column("mes_inicio_editavel", sa.Integer(), nullable=False),
        sa.Column("status", mssql.NVARCHAR(50), nullable=False, server_default=sa.text("'rascunho'")),
        sa.Column("criado_em", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.Column("atualizado_em", mssql.DATETIME2(), nullable=True),
        sa.Column("bloqueado", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.CheckConstraint("mes_corte between 1 and 12", name="ck_colaboracao_ciclo_mes_corte"),
        sa.CheckConstraint(
            "mes_inicio_editavel between 1 and 12",
            name="ck_colaboracao_ciclo_mes_inicio_editavel",
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index(
        "ix_colaboracao_ciclo_ano_status",
        "colaboracao_ciclo",
        ["ano", "status", "criado_em"],
        schema=schema,
    )

    op.create_table(
        "colaboracao_ajuste_divisional",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("cenario_id", UUID, nullable=False),
        sa.Column("ciclo_id", UUID, nullable=False),
        sa.Column("tipo_indicador", mssql.NVARCHAR(100), nullable=False, server_default=sa.text("'sellout'")),
        sa.Column("tipo_medida", mssql.NVARCHAR(100), nullable=False, server_default=sa.text("'qtde'")),
        sa.Column("canal", mssql.NVARCHAR(255), nullable=False),
        sa.Column("divisional", mssql.NVARCHAR(255), nullable=False),
        sa.Column("material", mssql.NVARCHAR(500), nullable=True),
        sa.Column("codigo_sku", mssql.NVARCHAR(100), nullable=False),
        sa.Column("descricao", mssql.NVARCHAR(500), nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("valor_contribuicao_comercial", sa.Numeric(18, 4), nullable=True),
        sa.Column("valor_orcamento", sa.Numeric(18, 4), nullable=True),
        sa.Column("observacao", mssql.NVARCHAR(100), nullable=True),
        sa.Column("considerar_novo_valor", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("valor_base", sa.Numeric(18, 4), nullable=True),
        sa.Column("valor_final_aplicado", sa.Numeric(18, 4), nullable=True),
        sa.Column("origem", mssql.NVARCHAR(100), nullable=True),
        sa.Column("usuario_alteracao", mssql.NVARCHAR(255), nullable=True),
        sa.Column("data_alteracao", mssql.DATETIME2(), nullable=True),
        sa.CheckConstraint("mes between 1 and 12", name="ck_colaboracao_ajuste_divisional_mes"),
        sa.ForeignKeyConstraint(["cenario_id"], [f"{schema}.cenario.id"]),
        sa.ForeignKeyConstraint(["ciclo_id"], [f"{schema}.colaboracao_ciclo.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "cenario_id",
            "ciclo_id",
            "tipo_indicador",
            "tipo_medida",
            "canal",
            "divisional",
            "codigo_sku",
            "ano",
            "mes",
            name="uq_colaboracao_ajuste_divisional_mes",
        ),
        schema=schema,
    )
    op.create_index(
        "ix_colaboracao_ajuste_divisional_lookup",
        "colaboracao_ajuste_divisional",
        ["cenario_id", "ciclo_id", "canal", "divisional", "codigo_sku", "ano", "mes"],
        schema=schema,
    )


def downgrade() -> None:
    schema = _schema()
    op.drop_index(
        "ix_colaboracao_ajuste_divisional_lookup",
        table_name="colaboracao_ajuste_divisional",
        schema=schema,
    )
    op.drop_table("colaboracao_ajuste_divisional", schema=schema)
    op.drop_index("ix_colaboracao_ciclo_ano_status", table_name="colaboracao_ciclo", schema=schema)
    op.drop_table("colaboracao_ciclo", schema=schema)

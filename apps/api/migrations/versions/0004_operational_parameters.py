"""operational budget, price, base im and phase sources

Revision ID: 0004_operational_parameters
Revises: 0003_bases_staging
Create Date: 2026-06-11
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

from app.config import get_settings

revision = "0004_operational_parameters"
down_revision = "0003_bases_staging"
branch_labels = None
depends_on = None

UUID = mssql.UNIQUEIDENTIFIER()


def _schema() -> str:
    return get_settings().db_schema or "dbo"


def upgrade() -> None:
    schema = _schema()
    op.create_table(
        "stg_base_im",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("importacao_id", UUID, nullable=False),
        sa.Column("arquivo_origem", mssql.NVARCHAR(500), nullable=False),
        sa.Column("aba_origem", mssql.NVARCHAR(255), nullable=True),
        sa.Column("linha_origem", sa.Integer(), nullable=False),
        sa.Column("codigo_sku", mssql.NVARCHAR(100), nullable=False),
        sa.Column("material", mssql.NVARCHAR(500), nullable=True),
        sa.Column("canal", mssql.NVARCHAR(255), nullable=True),
        sa.Column("marca", mssql.NVARCHAR(255), nullable=True),
        sa.Column("submarca", mssql.NVARCHAR(255), nullable=True),
        sa.Column("categoria", mssql.NVARCHAR(255), nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("valor", sa.Numeric(18, 4), nullable=True),
        sa.ForeignKeyConstraint(
            ["importacao_id"], [f"{schema}.importacao_arquivo.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_table(
        "stg_phase",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("importacao_id", UUID, nullable=False),
        sa.Column("arquivo_origem", mssql.NVARCHAR(500), nullable=False),
        sa.Column("aba_origem", mssql.NVARCHAR(255), nullable=True),
        sa.Column("linha_origem", sa.Integer(), nullable=False),
        sa.Column("marca", mssql.NVARCHAR(255), nullable=False),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("percentual", sa.Numeric(18, 8), nullable=False),
        sa.ForeignKeyConstraint(
            ["importacao_id"], [f"{schema}.importacao_arquivo.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_table(
        "stg_orcamento",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("importacao_id", UUID, nullable=False),
        sa.Column("arquivo_origem", mssql.NVARCHAR(500), nullable=False),
        sa.Column("aba_origem", mssql.NVARCHAR(255), nullable=True),
        sa.Column("linha_origem", sa.Integer(), nullable=False),
        sa.Column("nivel", mssql.NVARCHAR(50), nullable=False),
        sa.Column("nome_centro", mssql.NVARCHAR(255), nullable=True),
        sa.Column("canal", mssql.NVARCHAR(255), nullable=True),
        sa.Column("uf", mssql.NVARCHAR(2), nullable=True),
        sa.Column("rede", mssql.NVARCHAR(255), nullable=True),
        sa.Column("divisional", mssql.NVARCHAR(255), nullable=True),
        sa.Column("codigo_sku", mssql.NVARCHAR(100), nullable=False),
        sa.Column("material", mssql.NVARCHAR(500), nullable=True),
        sa.Column("marca", mssql.NVARCHAR(255), nullable=True),
        sa.Column("submarca", mssql.NVARCHAR(255), nullable=True),
        sa.Column("categoria", mssql.NVARCHAR(255), nullable=True),
        sa.Column("lancamento", mssql.NVARCHAR(100), nullable=True),
        sa.Column("classificacao", mssql.NVARCHAR(100), nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("sellin_quantidade", sa.Numeric(18, 4), nullable=True),
        sa.Column("sellin_valor_rs", sa.Numeric(18, 4), nullable=True),
        sa.Column("sellout_quantidade", sa.Numeric(18, 4), nullable=True),
        sa.Column("sellout_valor_rs", sa.Numeric(18, 4), nullable=True),
        sa.ForeignKeyConstraint(
            ["importacao_id"], [f"{schema}.importacao_arquivo.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_table(
        "stg_preco",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("importacao_id", UUID, nullable=False),
        sa.Column("arquivo_origem", mssql.NVARCHAR(500), nullable=False),
        sa.Column("aba_origem", mssql.NVARCHAR(255), nullable=True),
        sa.Column("linha_origem", sa.Integer(), nullable=False),
        sa.Column("canal", mssql.NVARCHAR(255), nullable=False),
        sa.Column("uf", mssql.NVARCHAR(2), nullable=True),
        sa.Column("rede", mssql.NVARCHAR(255), nullable=True),
        sa.Column("codigo_sku", mssql.NVARCHAR(100), nullable=False),
        sa.Column("material", mssql.NVARCHAR(500), nullable=True),
        sa.Column("marca", mssql.NVARCHAR(255), nullable=True),
        sa.Column("tipo", mssql.NVARCHAR(100), nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("preco_sellin", sa.Numeric(18, 6), nullable=True),
        sa.Column("preco_sellout", sa.Numeric(18, 6), nullable=True),
        sa.ForeignKeyConstraint(
            ["importacao_id"], [f"{schema}.importacao_arquivo.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )

    op.create_table(
        "parametro_orcamento",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("produto_id", UUID, nullable=False),
        sa.Column("rede_id", UUID, nullable=True),
        sa.Column("canal_id", UUID, nullable=True),
        sa.Column("divisional_id", UUID, nullable=True),
        sa.Column("uf_id", UUID, nullable=True),
        sa.Column("nivel", mssql.NVARCHAR(50), nullable=False),
        sa.Column("nome_centro", mssql.NVARCHAR(255), nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("sellin_quantidade", sa.Numeric(18, 4), nullable=True),
        sa.Column("sellin_valor_rs", sa.Numeric(18, 4), nullable=True),
        sa.Column("sellout_quantidade", sa.Numeric(18, 4), nullable=True),
        sa.Column("sellout_valor_rs", sa.Numeric(18, 4), nullable=True),
        sa.Column("importacao_id", UUID, nullable=True),
        sa.ForeignKeyConstraint(["produto_id"], [f"{schema}.dim_produto.id"]),
        sa.ForeignKeyConstraint(["rede_id"], [f"{schema}.dim_rede.id"]),
        sa.ForeignKeyConstraint(["canal_id"], [f"{schema}.dim_canal.id"]),
        sa.ForeignKeyConstraint(
            ["divisional_id"], [f"{schema}.dim_divisional.id"]
        ),
        sa.ForeignKeyConstraint(["uf_id"], [f"{schema}.dim_uf.id"]),
        sa.ForeignKeyConstraint(
            ["importacao_id"], [f"{schema}.importacao_arquivo.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_table(
        "parametro_preco",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("produto_id", UUID, nullable=False),
        sa.Column("rede_id", UUID, nullable=True),
        sa.Column("canal_id", UUID, nullable=False),
        sa.Column("uf_id", UUID, nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("tipo", mssql.NVARCHAR(100), nullable=True),
        sa.Column("preco_sellin", sa.Numeric(18, 6), nullable=True),
        sa.Column("preco_sellout", sa.Numeric(18, 6), nullable=True),
        sa.Column("importacao_id", UUID, nullable=True),
        sa.ForeignKeyConstraint(["produto_id"], [f"{schema}.dim_produto.id"]),
        sa.ForeignKeyConstraint(["rede_id"], [f"{schema}.dim_rede.id"]),
        sa.ForeignKeyConstraint(["canal_id"], [f"{schema}.dim_canal.id"]),
        sa.ForeignKeyConstraint(["uf_id"], [f"{schema}.dim_uf.id"]),
        sa.ForeignKeyConstraint(
            ["importacao_id"], [f"{schema}.importacao_arquivo.id"]
        ),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )

    for table in ("stg_base_im", "stg_phase", "stg_orcamento", "stg_preco"):
        op.create_index(
            f"ix_{table}_importacao",
            table,
            ["importacao_id", "ano", "mes"],
            schema=schema,
        )
    op.create_index(
        "ix_parametro_orcamento_consulta",
        "parametro_orcamento",
        ["nivel", "ano", "mes", "produto_id", "canal_id"],
        schema=schema,
    )
    op.create_index(
        "ix_parametro_preco_consulta",
        "parametro_preco",
        ["ano", "mes", "produto_id", "canal_id"],
        schema=schema,
    )
    op.create_index(
        "ix_parametro_phase_marca_ano_mes",
        "parametro_phase",
        ["marca_id", "ano", "mes"],
        schema=schema,
    )
    op.create_index(
        "ix_parametro_base_im_produto_canal_mes",
        "parametro_base_im",
        ["produto_id", "canal_id", "ano", "mes"],
        schema=schema,
    )


def downgrade() -> None:
    schema = _schema()
    op.drop_index(
        "ix_parametro_base_im_produto_canal_mes",
        table_name="parametro_base_im",
        schema=schema,
    )
    op.drop_index(
        "ix_parametro_phase_marca_ano_mes",
        table_name="parametro_phase",
        schema=schema,
    )
    op.drop_index(
        "ix_parametro_preco_consulta",
        table_name="parametro_preco",
        schema=schema,
    )
    op.drop_index(
        "ix_parametro_orcamento_consulta",
        table_name="parametro_orcamento",
        schema=schema,
    )
    for table in ("stg_preco", "stg_orcamento", "stg_phase", "stg_base_im"):
        op.drop_index(f"ix_{table}_importacao", table_name=table, schema=schema)
    op.drop_table("parametro_preco", schema=schema)
    op.drop_table("parametro_orcamento", schema=schema)
    op.drop_table("stg_preco", schema=schema)
    op.drop_table("stg_orcamento", schema=schema)
    op.drop_table("stg_phase", schema=schema)
    op.drop_table("stg_base_im", schema=schema)

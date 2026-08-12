"""bases staging, result blocks and query indexes

Revision ID: 0003_bases_staging
Revises: 0002_ajuste_div_tipo
Create Date: 2026-06-11
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

from app.config import get_settings

revision = "0003_bases_staging"
down_revision = "0002_ajuste_div_tipo"
branch_labels = None
depends_on = None

UUID = mssql.UNIQUEIDENTIFIER()
NVARCHAR_MAX = mssql.NVARCHAR(length="max")

STAGING_TABLES = (
    "stg_sellin_25_26",
    "stg_sellin_23_24",
    "stg_sellout_opl",
    "stg_sellout_redes_valor",
    "stg_sellout_redes_qtd",
    "stg_estoque_redes",
    "stg_estoque_opl",
    "stg_positivacao_sellin",
    "stg_positivacao_sellout",
    "stg_positivacao_redes",
)


def _schema() -> str:
    return get_settings().db_schema or "dbo"


def upgrade() -> None:
    schema = _schema()
    for table in STAGING_TABLES:
        op.create_table(
            table,
            sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
            sa.Column("importacao_id", UUID, nullable=False),
            sa.Column("arquivo_origem", mssql.NVARCHAR(500), nullable=False),
            sa.Column("aba_origem", mssql.NVARCHAR(255), nullable=True),
            sa.Column("linha_origem", sa.Integer(), nullable=False),
            sa.Column("ano", sa.Integer(), nullable=True),
            sa.Column("mes", sa.Integer(), nullable=True),
            sa.Column("canal", mssql.NVARCHAR(255), nullable=True),
            sa.Column("regional", mssql.NVARCHAR(255), nullable=True),
            sa.Column("divisional", mssql.NVARCHAR(255), nullable=True),
            sa.Column("uf", mssql.NVARCHAR(2), nullable=True),
            sa.Column("rede", mssql.NVARCHAR(255), nullable=True),
            sa.Column("grupo_cliente", mssql.NVARCHAR(255), nullable=True),
            sa.Column("codigo_sku", mssql.NVARCHAR(100), nullable=True),
            sa.Column("material", mssql.NVARCHAR(500), nullable=True),
            sa.Column("marca", mssql.NVARCHAR(255), nullable=True),
            sa.Column("submarca", mssql.NVARCHAR(255), nullable=True),
            sa.Column("categoria", mssql.NVARCHAR(255), nullable=True),
            sa.Column("valor_rs", sa.Numeric(18, 4), nullable=True),
            sa.Column("quantidade", sa.Numeric(18, 4), nullable=True),
            sa.Column("estoque", sa.Numeric(18, 4), nullable=True),
            sa.Column("positivacao", sa.Numeric(18, 4), nullable=True),
            sa.Column("origem", mssql.NVARCHAR(100), nullable=True),
            sa.Column("raw_json", NVARCHAR_MAX, nullable=True),
            sa.Column(
                "criado_em",
                mssql.DATETIME2(),
                nullable=False,
                server_default=sa.text("SYSUTCDATETIME()"),
            ),
            sa.ForeignKeyConstraint(
                ["importacao_id"], [f"{schema}.importacao_arquivo.id"]
            ),
            sa.PrimaryKeyConstraint("id"),
            schema=schema,
        )
        op.create_index(
            f"ix_{table}_importacao",
            table,
            ["importacao_id", "ano", "mes"],
            schema=schema,
        )

    op.add_column(
        "fato_estoque",
        sa.Column("regional_id", UUID, nullable=True),
        schema=schema,
    )
    op.add_column(
        "fato_estoque",
        sa.Column("uf_id", UUID, nullable=True),
        schema=schema,
    )
    op.create_foreign_key(
        "fk_fato_estoque_regional",
        "fato_estoque",
        "dim_regional",
        ["regional_id"],
        ["id"],
        source_schema=schema,
        referent_schema=schema,
    )
    op.create_foreign_key(
        "fk_fato_estoque_uf",
        "fato_estoque",
        "dim_uf",
        ["uf_id"],
        ["id"],
        source_schema=schema,
        referent_schema=schema,
    )
    op.add_column(
        "fato_positivacao",
        sa.Column("uf_id", UUID, nullable=True),
        schema=schema,
    )
    op.add_column(
        "fato_positivacao",
        sa.Column("origem", mssql.NVARCHAR(100), nullable=True),
        schema=schema,
    )
    op.create_foreign_key(
        "fk_fato_positivacao_uf",
        "fato_positivacao",
        "dim_uf",
        ["uf_id"],
        ["id"],
        source_schema=schema,
        referent_schema=schema,
    )
    op.add_column(
        "cenario_resultado_mensal",
        sa.Column(
            "bloco",
            mssql.NVARCHAR(100),
            nullable=False,
            server_default=sa.text("'RealFCT'"),
        ),
        schema=schema,
    )

    indexes = {
        "cenario_resultado_mensal": (
            ("ix_resultado_cenario_medida_mes", ["cenario_id", "tipo_indicador", "tipo_medida", "ano", "mes"]),
            ("ix_resultado_cenario_canal_mes", ["cenario_id", "canal_id", "ano", "mes"]),
            ("ix_resultado_cenario_divisional_mes", ["cenario_id", "divisional_id", "ano", "mes"]),
            ("ix_resultado_cenario_rede_mes", ["cenario_id", "rede_id", "ano", "mes"]),
            ("ix_resultado_cenario_produto_mes", ["cenario_id", "produto_id", "ano", "mes"]),
        ),
        "fato_sellin": (
            ("ix_sellin_canal_mes", ["canal_id", "ano", "mes"]),
            ("ix_sellin_divisional_mes", ["divisional_id", "ano", "mes"]),
            ("ix_sellin_produto_mes", ["produto_id", "ano", "mes"]),
            ("ix_sellin_rede_mes", ["rede_id", "ano", "mes"]),
            ("ix_sellin_uf_mes", ["uf_id", "ano", "mes"]),
        ),
        "fato_sellout": (
            ("ix_sellout_canal_mes", ["canal_id", "ano", "mes"]),
            ("ix_sellout_divisional_mes", ["divisional_id", "ano", "mes"]),
            ("ix_sellout_produto_mes", ["produto_id", "ano", "mes"]),
            ("ix_sellout_rede_mes", ["rede_id", "ano", "mes"]),
            ("ix_sellout_uf_mes", ["uf_id", "ano", "mes"]),
        ),
        "fato_estoque": (
            ("ix_estoque_canal_mes", ["canal_id", "ano", "mes"]),
            ("ix_estoque_produto_mes", ["produto_id", "ano", "mes"]),
            ("ix_estoque_rede_mes", ["rede_id", "ano", "mes"]),
        ),
        "fato_positivacao": (
            ("ix_positivacao_canal_mes", ["canal_id", "ano", "mes"]),
            ("ix_positivacao_divisional_mes", ["divisional_id", "ano", "mes"]),
            ("ix_positivacao_produto_mes", ["produto_id", "ano", "mes"]),
            ("ix_positivacao_rede_mes", ["rede_id", "ano", "mes"]),
        ),
    }
    for table, definitions in indexes.items():
        for name, columns in definitions:
            op.create_index(name, table, columns, schema=schema)


def downgrade() -> None:
    schema = _schema()
    index_names = (
        "ix_resultado_cenario_medida_mes",
        "ix_resultado_cenario_canal_mes",
        "ix_resultado_cenario_divisional_mes",
        "ix_resultado_cenario_rede_mes",
        "ix_resultado_cenario_produto_mes",
        "ix_sellin_canal_mes",
        "ix_sellin_divisional_mes",
        "ix_sellin_produto_mes",
        "ix_sellin_rede_mes",
        "ix_sellin_uf_mes",
        "ix_sellout_canal_mes",
        "ix_sellout_divisional_mes",
        "ix_sellout_produto_mes",
        "ix_sellout_rede_mes",
        "ix_sellout_uf_mes",
        "ix_estoque_canal_mes",
        "ix_estoque_produto_mes",
        "ix_estoque_rede_mes",
        "ix_positivacao_canal_mes",
        "ix_positivacao_divisional_mes",
        "ix_positivacao_produto_mes",
        "ix_positivacao_rede_mes",
    )
    table_for = {
        **{name: "cenario_resultado_mensal" for name in index_names[:5]},
        **{name: "fato_sellin" for name in index_names[5:10]},
        **{name: "fato_sellout" for name in index_names[10:15]},
        **{name: "fato_estoque" for name in index_names[15:18]},
        **{name: "fato_positivacao" for name in index_names[18:]},
    }
    for name in reversed(index_names):
        op.drop_index(name, table_name=table_for[name], schema=schema)
    op.drop_column("cenario_resultado_mensal", "bloco", schema=schema)
    op.drop_constraint("fk_fato_positivacao_uf", "fato_positivacao", schema=schema)
    op.drop_column("fato_positivacao", "origem", schema=schema)
    op.drop_column("fato_positivacao", "uf_id", schema=schema)
    op.drop_constraint("fk_fato_estoque_uf", "fato_estoque", schema=schema)
    op.drop_constraint("fk_fato_estoque_regional", "fato_estoque", schema=schema)
    op.drop_column("fato_estoque", "uf_id", schema=schema)
    op.drop_column("fato_estoque", "regional_id", schema=schema)
    for table in reversed(STAGING_TABLES):
        op.drop_index(f"ix_{table}_importacao", table_name=table, schema=schema)
        op.drop_table(table, schema=schema)

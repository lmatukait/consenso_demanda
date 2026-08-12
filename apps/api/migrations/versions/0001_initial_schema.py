"""initial sql server schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-05-22
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

from app.config import get_settings

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

UUID = mssql.UNIQUEIDENTIFIER()
NVARCHAR_MAX = mssql.NVARCHAR(length="max")


def _schema() -> str:
    return get_settings().db_schema or "dbo"


def upgrade() -> None:
    schema = _schema()
    op.execute(
        f"IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{schema}') "
        f"EXEC(N'CREATE SCHEMA [{schema}]')"
    )

    op.create_table(
        "usuario",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("nome", mssql.NVARCHAR(255), nullable=False),
        sa.Column("email", mssql.NVARCHAR(255), nullable=True),
        sa.Column("perfil", mssql.NVARCHAR(100), nullable=True),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("criado_em", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email", name="uq_usuario_email"),
        schema=schema,
    )

    op.create_table(
        "dim_regional",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("nome", mssql.NVARCHAR(255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nome", name="uq_dim_regional_nome"),
        schema=schema,
    )
    op.create_table(
        "dim_canal",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("nome", mssql.NVARCHAR(255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nome", name="uq_dim_canal_nome"),
        schema=schema,
    )
    op.create_table(
        "dim_marca",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("nome", mssql.NVARCHAR(255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nome", name="uq_dim_marca_nome"),
        schema=schema,
    )
    op.create_table(
        "dim_categoria",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("nome", mssql.NVARCHAR(255), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nome", name="uq_dim_categoria_nome"),
        schema=schema,
    )
    op.create_table(
        "dim_divisional",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("nome", mssql.NVARCHAR(255), nullable=False),
        sa.Column("regional_id", UUID, nullable=True),
        sa.ForeignKeyConstraint(["regional_id"], [f"{schema}.dim_regional.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nome", name="uq_dim_divisional_nome"),
        schema=schema,
    )
    op.create_table(
        "dim_uf",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("sigla", mssql.NVARCHAR(2), nullable=False),
        sa.Column("nome", mssql.NVARCHAR(100), nullable=True),
        sa.Column("regional_id", UUID, nullable=True),
        sa.ForeignKeyConstraint(["regional_id"], [f"{schema}.dim_regional.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sigla", name="uq_dim_uf_sigla"),
        schema=schema,
    )
    op.create_table(
        "dim_rede",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("nome", mssql.NVARCHAR(255), nullable=False),
        sa.Column("regional_id", UUID, nullable=True),
        sa.ForeignKeyConstraint(["regional_id"], [f"{schema}.dim_regional.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nome", name="uq_dim_rede_nome"),
        schema=schema,
    )
    op.create_table(
        "dim_produto",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("codigo_sku", mssql.NVARCHAR(100), nullable=False),
        sa.Column("material", mssql.NVARCHAR(500), nullable=True),
        sa.Column("codigo_barra_avulso", mssql.NVARCHAR(100), nullable=True),
        sa.Column("codigo_barra_display", mssql.NVARCHAR(100), nullable=True),
        sa.Column("marca_id", UUID, nullable=True),
        sa.Column("categoria_id", UUID, nullable=True),
        sa.Column("submarca", mssql.NVARCHAR(255), nullable=True),
        sa.Column("lancamento", mssql.NVARCHAR(100), nullable=True),
        sa.Column("classificacao", mssql.NVARCHAR(100), nullable=True),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.ForeignKeyConstraint(["marca_id"], [f"{schema}.dim_marca.id"]),
        sa.ForeignKeyConstraint(["categoria_id"], [f"{schema}.dim_categoria.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("codigo_sku", name="uq_dim_produto_codigo_sku"),
        schema=schema,
    )
    op.create_table(
        "dim_calendario",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("nome_mes", mssql.NVARCHAR(30), nullable=False),
        sa.Column("data_inicio", sa.Date(), nullable=False),
        sa.Column("data_fim", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ano", "mes", name="uq_dim_calendario_ano_mes"),
        schema=schema,
    )

    op.create_table(
        "importacao_arquivo",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("nome_arquivo", mssql.NVARCHAR(500), nullable=False),
        sa.Column("caminho_arquivo", NVARCHAR_MAX, nullable=True),
        sa.Column("status", mssql.NVARCHAR(50), nullable=False),
        sa.Column("iniciado_em", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.Column("finalizado_em", mssql.DATETIME2(), nullable=True),
        sa.Column("usuario", mssql.NVARCHAR(255), nullable=True),
        sa.Column("total_linhas", sa.Integer(), nullable=True),
        sa.Column("total_erros", sa.Integer(), nullable=True),
        sa.Column("mensagem", NVARCHAR_MAX, nullable=True),
        sa.CheckConstraint("status in ('pendente','processando','concluida','concluida_com_erros','erro')", name="ck_importacao_status"),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_table(
        "importacao_erro",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("importacao_id", UUID, nullable=False),
        sa.Column("aba", mssql.NVARCHAR(255), nullable=True),
        sa.Column("linha", sa.Integer(), nullable=True),
        sa.Column("coluna", mssql.NVARCHAR(255), nullable=True),
        sa.Column("mensagem", NVARCHAR_MAX, nullable=False),
        sa.Column("criado_em", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.ForeignKeyConstraint(["importacao_id"], [f"{schema}.importacao_arquivo.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )

    for table_name in ("fato_sellin", "fato_sellout"):
        op.create_table(
            table_name,
            sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
            sa.Column("produto_id", UUID, nullable=True),
            sa.Column("rede_id", UUID, nullable=True),
            sa.Column("canal_id", UUID, nullable=True),
            sa.Column("regional_id", UUID, nullable=True),
            sa.Column("divisional_id", UUID, nullable=True),
            sa.Column("uf_id", UUID, nullable=True),
            sa.Column("ano", sa.Integer(), nullable=False),
            sa.Column("mes", sa.Integer(), nullable=False),
            sa.Column("valor_rs", sa.Numeric(18, 4), nullable=True),
            sa.Column("quantidade", sa.Numeric(18, 4), nullable=True),
            sa.Column("origem_aba", mssql.NVARCHAR(255), nullable=True),
            sa.Column("importacao_id", UUID, nullable=True),
            sa.ForeignKeyConstraint(["produto_id"], [f"{schema}.dim_produto.id"]),
            sa.ForeignKeyConstraint(["rede_id"], [f"{schema}.dim_rede.id"]),
            sa.ForeignKeyConstraint(["canal_id"], [f"{schema}.dim_canal.id"]),
            sa.ForeignKeyConstraint(["regional_id"], [f"{schema}.dim_regional.id"]),
            sa.ForeignKeyConstraint(["divisional_id"], [f"{schema}.dim_divisional.id"]),
            sa.ForeignKeyConstraint(["uf_id"], [f"{schema}.dim_uf.id"]),
            sa.ForeignKeyConstraint(["importacao_id"], [f"{schema}.importacao_arquivo.id"]),
            sa.PrimaryKeyConstraint("id"),
            schema=schema,
        )
        op.create_index(f"ix_{table_name}_consulta", table_name, ["ano", "mes", "produto_id", "canal_id"], schema=schema)

    op.create_table(
        "fato_estoque",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("produto_id", UUID, nullable=True),
        sa.Column("rede_id", UUID, nullable=True),
        sa.Column("canal_id", UUID, nullable=True),
        sa.Column("divisional_id", UUID, nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("quantidade", sa.Numeric(18, 4), nullable=True),
        sa.Column("origem_aba", mssql.NVARCHAR(255), nullable=True),
        sa.Column("importacao_id", UUID, nullable=True),
        sa.ForeignKeyConstraint(["produto_id"], [f"{schema}.dim_produto.id"]),
        sa.ForeignKeyConstraint(["rede_id"], [f"{schema}.dim_rede.id"]),
        sa.ForeignKeyConstraint(["canal_id"], [f"{schema}.dim_canal.id"]),
        sa.ForeignKeyConstraint(["divisional_id"], [f"{schema}.dim_divisional.id"]),
        sa.ForeignKeyConstraint(["importacao_id"], [f"{schema}.importacao_arquivo.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index("ix_fato_estoque_consulta", "fato_estoque", ["ano", "mes", "produto_id", "canal_id"], schema=schema)

    op.create_table(
        "fato_positivacao",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("produto_id", UUID, nullable=True),
        sa.Column("rede_id", UUID, nullable=True),
        sa.Column("canal_id", UUID, nullable=True),
        sa.Column("regional_id", UUID, nullable=True),
        sa.Column("divisional_id", UUID, nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("quantidade", sa.Numeric(18, 4), nullable=True),
        sa.Column("origem_aba", mssql.NVARCHAR(255), nullable=True),
        sa.Column("importacao_id", UUID, nullable=True),
        sa.ForeignKeyConstraint(["produto_id"], [f"{schema}.dim_produto.id"]),
        sa.ForeignKeyConstraint(["rede_id"], [f"{schema}.dim_rede.id"]),
        sa.ForeignKeyConstraint(["canal_id"], [f"{schema}.dim_canal.id"]),
        sa.ForeignKeyConstraint(["regional_id"], [f"{schema}.dim_regional.id"]),
        sa.ForeignKeyConstraint(["divisional_id"], [f"{schema}.dim_divisional.id"]),
        sa.ForeignKeyConstraint(["importacao_id"], [f"{schema}.importacao_arquivo.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index("ix_fato_positivacao_consulta", "fato_positivacao", ["ano", "mes", "produto_id", "canal_id"], schema=schema)

    op.create_table(
        "parametro_phase",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("canal_id", UUID, nullable=True),
        sa.Column("divisional_id", UUID, nullable=True),
        sa.Column("marca_id", UUID, nullable=True),
        sa.Column("categoria_id", UUID, nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("percentual", sa.Numeric(18, 8), nullable=False),
        sa.Column("importacao_id", UUID, nullable=True),
        sa.ForeignKeyConstraint(["canal_id"], [f"{schema}.dim_canal.id"]),
        sa.ForeignKeyConstraint(["divisional_id"], [f"{schema}.dim_divisional.id"]),
        sa.ForeignKeyConstraint(["marca_id"], [f"{schema}.dim_marca.id"]),
        sa.ForeignKeyConstraint(["categoria_id"], [f"{schema}.dim_categoria.id"]),
        sa.ForeignKeyConstraint(["importacao_id"], [f"{schema}.importacao_arquivo.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_table(
        "parametro_base_im",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("produto_id", UUID, nullable=True),
        sa.Column("canal_id", UUID, nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("valor", sa.Numeric(18, 4), nullable=True),
        sa.Column("importacao_id", UUID, nullable=True),
        sa.ForeignKeyConstraint(["produto_id"], [f"{schema}.dim_produto.id"]),
        sa.ForeignKeyConstraint(["canal_id"], [f"{schema}.dim_canal.id"]),
        sa.ForeignKeyConstraint(["importacao_id"], [f"{schema}.importacao_arquivo.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_table(
        "de_para",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("codigo_origem", mssql.NVARCHAR(100), nullable=False),
        sa.Column("codigo_destino", mssql.NVARCHAR(100), nullable=True),
        sa.Column("material", mssql.NVARCHAR(500), nullable=True),
        sa.Column("marca", mssql.NVARCHAR(255), nullable=True),
        sa.Column("observacao", mssql.NVARCHAR(500), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )

    op.create_table(
        "cenario",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("nome", mssql.NVARCHAR(255), nullable=False),
        sa.Column("descricao", NVARCHAR_MAX, nullable=True),
        sa.Column("status", mssql.NVARCHAR(50), nullable=False, server_default=sa.text("'rascunho'")),
        sa.Column("criado_por", mssql.NVARCHAR(255), nullable=True),
        sa.Column("criado_em", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.Column("atualizado_em", mssql.DATETIME2(), nullable=True),
        sa.Column("cenario_base_id", UUID, nullable=True),
        sa.Column("bloqueado", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.CheckConstraint("status in ('rascunho','em_analise','aprovado','congelado')", name="ck_cenario_status"),
        sa.ForeignKeyConstraint(["cenario_base_id"], [f"{schema}.cenario.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_table(
        "cenario_versao",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("cenario_id", UUID, nullable=False),
        sa.Column("numero_versao", sa.Integer(), nullable=False),
        sa.Column("descricao", NVARCHAR_MAX, nullable=True),
        sa.Column("criado_por", mssql.NVARCHAR(255), nullable=True),
        sa.Column("criado_em", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.Column("metadata_json", NVARCHAR_MAX, nullable=True),
        sa.ForeignKeyConstraint(["cenario_id"], [f"{schema}.cenario.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_table(
        "cenario_ajuste_divisional",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("cenario_id", UUID, nullable=False),
        sa.Column("canal", mssql.NVARCHAR(255), nullable=False),
        sa.Column("divisional", mssql.NVARCHAR(255), nullable=False),
        sa.Column("codigo_sku", mssql.NVARCHAR(100), nullable=False),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("valor_contribuicao_comercial", sa.Numeric(18, 4), nullable=True),
        sa.Column("valor_orcamento", sa.Numeric(18, 4), nullable=True),
        sa.Column("observacao", mssql.NVARCHAR(100), nullable=True),
        sa.Column("considerar_novo_valor", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("valor_base", sa.Numeric(18, 4), nullable=True),
        sa.Column("valor_final_aplicado", sa.Numeric(18, 4), nullable=True),
        sa.Column("usuario_alteracao", mssql.NVARCHAR(255), nullable=True),
        sa.Column("data_alteracao", mssql.DATETIME2(), nullable=True),
        sa.ForeignKeyConstraint(["cenario_id"], [f"{schema}.cenario.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cenario_id", "canal", "divisional", "codigo_sku", "ano", "mes", name="uq_ajuste_divisional_chave_mes"),
        schema=schema,
    )
    op.create_index("ix_ajuste_divisional_lookup", "cenario_ajuste_divisional", ["cenario_id", "canal", "divisional", "codigo_sku", "ano", "mes"], schema=schema)
    op.create_table(
        "cenario_ajuste_rede",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("cenario_id", UUID, nullable=False),
        sa.Column("rede", mssql.NVARCHAR(255), nullable=False),
        sa.Column("codigo_sku", mssql.NVARCHAR(100), nullable=False),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("tipo_medida", mssql.NVARCHAR(100), nullable=False),
        sa.Column("valor", sa.Numeric(18, 4), nullable=True),
        sa.Column("usuario_alteracao", mssql.NVARCHAR(255), nullable=True),
        sa.Column("data_alteracao", mssql.DATETIME2(), nullable=True),
        sa.ForeignKeyConstraint(["cenario_id"], [f"{schema}.cenario.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cenario_id", "rede", "codigo_sku", "ano", "mes", "tipo_medida", name="uq_ajuste_rede_chave_mes"),
        schema=schema,
    )
    op.create_index("ix_ajuste_rede_lookup", "cenario_ajuste_rede", ["cenario_id", "rede", "codigo_sku", "ano", "mes", "tipo_medida"], schema=schema)

    op.create_table(
        "cenario_resultado_mensal",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("cenario_id", UUID, nullable=False),
        sa.Column("produto_id", UUID, nullable=True),
        sa.Column("rede_id", UUID, nullable=True),
        sa.Column("canal_id", UUID, nullable=True),
        sa.Column("regional_id", UUID, nullable=True),
        sa.Column("divisional_id", UUID, nullable=True),
        sa.Column("uf_id", UUID, nullable=True),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("tipo_indicador", mssql.NVARCHAR(100), nullable=False),
        sa.Column("tipo_medida", mssql.NVARCHAR(100), nullable=False),
        sa.Column("valor", sa.Numeric(18, 4), nullable=True),
        sa.Column("valor_base", sa.Numeric(18, 4), nullable=True),
        sa.Column("variacao_abs", sa.Numeric(18, 4), nullable=True),
        sa.Column("variacao_pct", sa.Numeric(18, 8), nullable=True),
        sa.Column("calculado_em", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.ForeignKeyConstraint(["cenario_id"], [f"{schema}.cenario.id"]),
        sa.ForeignKeyConstraint(["produto_id"], [f"{schema}.dim_produto.id"]),
        sa.ForeignKeyConstraint(["rede_id"], [f"{schema}.dim_rede.id"]),
        sa.ForeignKeyConstraint(["canal_id"], [f"{schema}.dim_canal.id"]),
        sa.ForeignKeyConstraint(["regional_id"], [f"{schema}.dim_regional.id"]),
        sa.ForeignKeyConstraint(["divisional_id"], [f"{schema}.dim_divisional.id"]),
        sa.ForeignKeyConstraint(["uf_id"], [f"{schema}.dim_uf.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index("ix_resultado_mensal_consulta", "cenario_resultado_mensal", ["cenario_id", "ano", "mes", "tipo_indicador"], schema=schema)
    op.create_table(
        "cenario_resultado_agregado",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("cenario_id", UUID, nullable=False),
        sa.Column("nivel_agregacao", mssql.NVARCHAR(100), nullable=False),
        sa.Column("chave_agregacao", mssql.NVARCHAR(500), nullable=False),
        sa.Column("ano", sa.Integer(), nullable=False),
        sa.Column("mes", sa.Integer(), nullable=False),
        sa.Column("tipo_indicador", mssql.NVARCHAR(100), nullable=False),
        sa.Column("tipo_medida", mssql.NVARCHAR(100), nullable=False),
        sa.Column("valor", sa.Numeric(18, 4), nullable=True),
        sa.Column("calculado_em", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.ForeignKeyConstraint(["cenario_id"], [f"{schema}.cenario.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index("ix_resultado_agregado_consulta", "cenario_resultado_agregado", ["cenario_id", "ano", "mes", "nivel_agregacao"], schema=schema)
    op.create_table(
        "cenario_log_alteracao",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("cenario_id", UUID, nullable=False),
        sa.Column("entidade", mssql.NVARCHAR(100), nullable=False),
        sa.Column("entidade_id", UUID, nullable=True),
        sa.Column("campo", mssql.NVARCHAR(255), nullable=False),
        sa.Column("valor_anterior", NVARCHAR_MAX, nullable=True),
        sa.Column("valor_novo", NVARCHAR_MAX, nullable=True),
        sa.Column("usuario", mssql.NVARCHAR(255), nullable=True),
        sa.Column("data_alteracao", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.ForeignKeyConstraint(["cenario_id"], [f"{schema}.cenario.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )
    op.create_index("ix_cenario_log_alteracao", "cenario_log_alteracao", ["cenario_id", "data_alteracao"], schema=schema)
    op.create_table(
        "log_auditoria",
        sa.Column("id", UUID, nullable=False, server_default=sa.text("NEWID()")),
        sa.Column("usuario_id", UUID, nullable=True),
        sa.Column("usuario_nome", mssql.NVARCHAR(255), nullable=True),
        sa.Column("entidade", mssql.NVARCHAR(100), nullable=False),
        sa.Column("entidade_id", UUID, nullable=True),
        sa.Column("acao", mssql.NVARCHAR(100), nullable=False),
        sa.Column("campo", mssql.NVARCHAR(255), nullable=True),
        sa.Column("valor_anterior", NVARCHAR_MAX, nullable=True),
        sa.Column("valor_novo", NVARCHAR_MAX, nullable=True),
        sa.Column("metadata_json", NVARCHAR_MAX, nullable=True),
        sa.Column("data_evento", mssql.DATETIME2(), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.ForeignKeyConstraint(["usuario_id"], [f"{schema}.usuario.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema=schema,
    )


def downgrade() -> None:
    schema = _schema()
    for table_name in (
        "log_auditoria",
        "cenario_log_alteracao",
        "cenario_resultado_agregado",
        "cenario_resultado_mensal",
        "cenario_ajuste_rede",
        "cenario_ajuste_divisional",
        "cenario_versao",
        "cenario",
        "de_para",
        "parametro_base_im",
        "parametro_phase",
        "fato_positivacao",
        "fato_estoque",
        "fato_sellout",
        "fato_sellin",
        "importacao_erro",
        "importacao_arquivo",
        "dim_calendario",
        "dim_produto",
        "dim_rede",
        "dim_uf",
        "dim_divisional",
        "dim_categoria",
        "dim_marca",
        "dim_canal",
        "dim_regional",
        "usuario",
    ):
        op.drop_table(table_name, schema=schema)

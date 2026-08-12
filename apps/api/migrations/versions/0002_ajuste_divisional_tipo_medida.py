"""add tipo and medida to divisional adjustments

Revision ID: 0002_ajuste_div_tipo
Revises: 0001_initial_schema
Create Date: 2026-05-22
"""
from alembic import op

from app.config import get_settings

revision = "0002_ajuste_div_tipo"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def _schema() -> str:
    return get_settings().db_schema or "dbo"


def _table(schema: str) -> str:
    safe_schema = schema.replace("]", "]]")
    return f"[{safe_schema}].[cenario_ajuste_divisional]"


def _object_name(schema: str) -> str:
    safe_schema = schema.replace("]", "]]")
    return f"[{safe_schema}].[cenario_ajuste_divisional]"


def _col_length_name(schema: str) -> str:
    safe_schema = schema.replace("'", "''")
    return f"{safe_schema}.cenario_ajuste_divisional"


def upgrade() -> None:
    schema = _schema()
    table = _table(schema)
    object_name = _object_name(schema)
    col_length_name = _col_length_name(schema)

    op.execute(
        f"""
        IF EXISTS (
            SELECT 1
            FROM sys.indexes
            WHERE [name] = N'ix_ajuste_divisional_lookup'
              AND [object_id] = OBJECT_ID(N'{object_name}')
        )
        BEGIN
            DROP INDEX [ix_ajuste_divisional_lookup] ON {table};
        END
        """
    )
    op.execute(
        f"""
        IF EXISTS (
            SELECT 1
            FROM sys.key_constraints
            WHERE [name] = N'uq_ajuste_divisional_chave_mes'
              AND [parent_object_id] = OBJECT_ID(N'{object_name}')
        )
        BEGIN
            ALTER TABLE {table} DROP CONSTRAINT [uq_ajuste_divisional_chave_mes];
        END
        """
    )

    op.execute(
        f"""
        IF COL_LENGTH(N'{col_length_name}', N'tipo_indicador') IS NULL
        BEGIN
            ALTER TABLE {table}
            ADD [tipo_indicador] nvarchar(100) NOT NULL
                CONSTRAINT [df_ajuste_divisional_tipo_indicador] DEFAULT N'sellout'
                WITH VALUES;
        END
        """
    )
    op.execute(
        f"""
        IF COL_LENGTH(N'{col_length_name}', N'tipo_medida') IS NULL
        BEGIN
            ALTER TABLE {table}
            ADD [tipo_medida] nvarchar(100) NOT NULL
                CONSTRAINT [df_ajuste_divisional_tipo_medida] DEFAULT N'qtde'
                WITH VALUES;
        END
        """
    )
    op.execute(
        f"""
        IF COL_LENGTH(N'{col_length_name}', N'material') IS NULL
        BEGIN
            ALTER TABLE {table} ADD [material] nvarchar(500) NULL;
        END
        """
    )
    op.execute(
        f"""
        IF COL_LENGTH(N'{col_length_name}', N'descricao') IS NULL
        BEGIN
            ALTER TABLE {table} ADD [descricao] nvarchar(500) NULL;
        END
        """
    )

    op.execute(
        f"""
        IF NOT EXISTS (
            SELECT 1
            FROM sys.key_constraints
            WHERE [name] = N'uq_ajuste_divisional_chave_mes'
              AND [parent_object_id] = OBJECT_ID(N'{object_name}')
        )
        BEGIN
            ALTER TABLE {table}
            ADD CONSTRAINT [uq_ajuste_divisional_chave_mes]
            UNIQUE (
                [cenario_id],
                [tipo_indicador],
                [tipo_medida],
                [canal],
                [divisional],
                [codigo_sku],
                [ano],
                [mes]
            );
        END
        """
    )
    op.execute(
        f"""
        IF NOT EXISTS (
            SELECT 1
            FROM sys.indexes
            WHERE [name] = N'ix_ajuste_divisional_lookup'
              AND [object_id] = OBJECT_ID(N'{object_name}')
        )
        BEGIN
            CREATE INDEX [ix_ajuste_divisional_lookup]
            ON {table} (
                [cenario_id],
                [tipo_indicador],
                [tipo_medida],
                [canal],
                [divisional],
                [codigo_sku],
                [ano],
                [mes]
            );
        END
        """
    )


def downgrade() -> None:
    schema = _schema()
    table = _table(schema)
    object_name = _object_name(schema)
    col_length_name = _col_length_name(schema)

    op.execute(
        f"""
        IF EXISTS (
            SELECT 1
            FROM sys.indexes
            WHERE [name] = N'ix_ajuste_divisional_lookup'
              AND [object_id] = OBJECT_ID(N'{object_name}')
        )
        BEGIN
            DROP INDEX [ix_ajuste_divisional_lookup] ON {table};
        END
        """
    )
    op.execute(
        f"""
        IF EXISTS (
            SELECT 1
            FROM sys.key_constraints
            WHERE [name] = N'uq_ajuste_divisional_chave_mes'
              AND [parent_object_id] = OBJECT_ID(N'{object_name}')
        )
        BEGIN
            ALTER TABLE {table} DROP CONSTRAINT [uq_ajuste_divisional_chave_mes];
        END
        """
    )
    for column_name in ("descricao", "material", "tipo_medida", "tipo_indicador"):
        op.execute(
            f"""
            IF COL_LENGTH(N'{col_length_name}', N'{column_name}') IS NOT NULL
            BEGIN
                DECLARE @constraint_name nvarchar(255);

                SELECT @constraint_name = dc.[name]
                FROM sys.default_constraints dc
                INNER JOIN sys.columns c
                    ON c.[object_id] = dc.[parent_object_id]
                   AND c.[column_id] = dc.[parent_column_id]
                WHERE dc.[parent_object_id] = OBJECT_ID(N'{object_name}')
                  AND c.[name] = N'{column_name}';

                IF @constraint_name IS NOT NULL
                BEGIN
                    EXEC(N'ALTER TABLE {table} DROP CONSTRAINT [' + @constraint_name + N']');
                END

                ALTER TABLE {table} DROP COLUMN [{column_name}];
            END
            """
        )
    op.execute(
        f"""
        IF NOT EXISTS (
            SELECT 1
            FROM sys.key_constraints
            WHERE [name] = N'uq_ajuste_divisional_chave_mes'
              AND [parent_object_id] = OBJECT_ID(N'{object_name}')
        )
        BEGIN
            ALTER TABLE {table}
            ADD CONSTRAINT [uq_ajuste_divisional_chave_mes]
            UNIQUE ([cenario_id], [canal], [divisional], [codigo_sku], [ano], [mes]);
        END
        """
    )
    op.execute(
        f"""
        IF NOT EXISTS (
            SELECT 1
            FROM sys.indexes
            WHERE [name] = N'ix_ajuste_divisional_lookup'
              AND [object_id] = OBJECT_ID(N'{object_name}')
        )
        BEGIN
            CREATE INDEX [ix_ajuste_divisional_lookup]
            ON {table} ([cenario_id], [canal], [divisional], [codigo_sku], [ano], [mes]);
        END
        """
    )

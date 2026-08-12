import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects import mssql
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

UUID_PK = mssql.UNIQUEIDENTIFIER
NVARCHAR_MAX = mssql.NVARCHAR(length="max")


def guid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID_PK, primary_key=True, server_default=text("NEWID()"))


class Usuario(Base):
    __tablename__ = "usuario"

    id: Mapped[uuid.UUID] = guid_pk()
    nome: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    email: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True, unique=True)
    perfil: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))
    criado_em = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))


class LogAuditoria(Base):
    __tablename__ = "log_auditoria"

    id: Mapped[uuid.UUID] = guid_pk()
    usuario_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID_PK, ForeignKey("usuario.id"), nullable=True
    )
    usuario_nome: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    entidade: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    entidade_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, nullable=True)
    acao: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    campo: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    valor_anterior: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)
    valor_novo: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)
    data_evento = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))


class DimRegional(Base):
    __tablename__ = "dim_regional"

    id: Mapped[uuid.UUID] = guid_pk()
    nome: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False, unique=True)


class DimCanal(Base):
    __tablename__ = "dim_canal"

    id: Mapped[uuid.UUID] = guid_pk()
    nome: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False, unique=True)


class DimDivisional(Base):
    __tablename__ = "dim_divisional"

    id: Mapped[uuid.UUID] = guid_pk()
    nome: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False, unique=True)
    regional_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID_PK, ForeignKey("dim_regional.id"), nullable=True
    )


class DimUf(Base):
    __tablename__ = "dim_uf"

    id: Mapped[uuid.UUID] = guid_pk()
    sigla: Mapped[str] = mapped_column(mssql.NVARCHAR(2), nullable=False, unique=True)
    nome: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    regional_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID_PK, ForeignKey("dim_regional.id"), nullable=True
    )


class DimRede(Base):
    __tablename__ = "dim_rede"

    id: Mapped[uuid.UUID] = guid_pk()
    nome: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False, unique=True)
    regional_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID_PK, ForeignKey("dim_regional.id"), nullable=True
    )


class DimMarca(Base):
    __tablename__ = "dim_marca"

    id: Mapped[uuid.UUID] = guid_pk()
    nome: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False, unique=True)


class DimCategoria(Base):
    __tablename__ = "dim_categoria"

    id: Mapped[uuid.UUID] = guid_pk()
    nome: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False, unique=True)


class DimProduto(Base):
    __tablename__ = "dim_produto"

    id: Mapped[uuid.UUID] = guid_pk()
    codigo_sku: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False, unique=True)
    material: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    codigo_barra_avulso: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    codigo_barra_display: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    marca_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_marca.id"))
    categoria_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_categoria.id"))
    submarca: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    lancamento: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    classificacao: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))


class DimCalendario(Base):
    __tablename__ = "dim_calendario"
    __table_args__ = (UniqueConstraint("ano", "mes", name="uq_dim_calendario_ano_mes"),)

    id: Mapped[uuid.UUID] = guid_pk()
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    nome_mes: Mapped[str] = mapped_column(mssql.NVARCHAR(30), nullable=False)
    data_inicio = mapped_column(Date, nullable=False)
    data_fim = mapped_column(Date, nullable=False)


class ImportacaoArquivo(Base):
    __tablename__ = "importacao_arquivo"

    id: Mapped[uuid.UUID] = guid_pk()
    nome_arquivo: Mapped[str] = mapped_column(mssql.NVARCHAR(500), nullable=False)
    caminho_arquivo: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)
    status: Mapped[str] = mapped_column(mssql.NVARCHAR(50), nullable=False)
    iniciado_em = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))
    finalizado_em = mapped_column(mssql.DATETIME2, nullable=True)
    usuario: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    total_linhas: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_erros: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mensagem: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)


class ImportacaoErro(Base):
    __tablename__ = "importacao_erro"

    id: Mapped[uuid.UUID] = guid_pk()
    importacao_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("importacao_arquivo.id"), nullable=False
    )
    aba: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    linha: Mapped[int | None] = mapped_column(Integer, nullable=True)
    coluna: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    mensagem: Mapped[str] = mapped_column(NVARCHAR_MAX, nullable=False)
    criado_em = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))


class _StagingBaseMixin:
    id: Mapped[uuid.UUID] = guid_pk()
    importacao_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("importacao_arquivo.id"), nullable=False
    )
    arquivo_origem: Mapped[str] = mapped_column(mssql.NVARCHAR(500), nullable=False)
    aba_origem: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    linha_origem: Mapped[int] = mapped_column(Integer, nullable=False)
    ano: Mapped[int | None] = mapped_column(Integer, nullable=True)
    mes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    canal: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    regional: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    divisional: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    uf: Mapped[str | None] = mapped_column(mssql.NVARCHAR(2), nullable=True)
    rede: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    grupo_cliente: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    codigo_sku: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    material: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    marca: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    submarca: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    categoria: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    valor_rs = mapped_column(Numeric(18, 4), nullable=True)
    quantidade = mapped_column(Numeric(18, 4), nullable=True)
    estoque = mapped_column(Numeric(18, 4), nullable=True)
    positivacao = mapped_column(Numeric(18, 4), nullable=True)
    origem: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    raw_json: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)
    criado_em = mapped_column(
        mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()")
    )


class StgSellin2526(_StagingBaseMixin, Base):
    __tablename__ = "stg_sellin_25_26"


class StgSellin2324(_StagingBaseMixin, Base):
    __tablename__ = "stg_sellin_23_24"


class StgSelloutOpl(_StagingBaseMixin, Base):
    __tablename__ = "stg_sellout_opl"


class StgSelloutRedesValor(_StagingBaseMixin, Base):
    __tablename__ = "stg_sellout_redes_valor"


class StgSelloutRedesQtd(_StagingBaseMixin, Base):
    __tablename__ = "stg_sellout_redes_qtd"


class StgEstoqueRedes(_StagingBaseMixin, Base):
    __tablename__ = "stg_estoque_redes"


class StgEstoqueOpl(_StagingBaseMixin, Base):
    __tablename__ = "stg_estoque_opl"


class StgPositivacaoSellin(_StagingBaseMixin, Base):
    __tablename__ = "stg_positivacao_sellin"


class StgPositivacaoSellout(_StagingBaseMixin, Base):
    __tablename__ = "stg_positivacao_sellout"


class StgPositivacaoRedes(_StagingBaseMixin, Base):
    __tablename__ = "stg_positivacao_redes"


class StgBaseIm(Base):
    __tablename__ = "stg_base_im"

    id: Mapped[uuid.UUID] = guid_pk()
    importacao_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("importacao_arquivo.id"), nullable=False
    )
    arquivo_origem: Mapped[str] = mapped_column(mssql.NVARCHAR(500), nullable=False)
    aba_origem: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    linha_origem: Mapped[int] = mapped_column(Integer, nullable=False)
    codigo_sku: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    material: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    canal: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    marca: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    submarca: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    categoria: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    valor = mapped_column(Numeric(18, 4), nullable=True)


class StgPhase(Base):
    __tablename__ = "stg_phase"

    id: Mapped[uuid.UUID] = guid_pk()
    importacao_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("importacao_arquivo.id"), nullable=False
    )
    arquivo_origem: Mapped[str] = mapped_column(mssql.NVARCHAR(500), nullable=False)
    aba_origem: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    linha_origem: Mapped[int] = mapped_column(Integer, nullable=False)
    marca: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    percentual = mapped_column(Numeric(18, 8), nullable=False)


class StgMesesEstoque(Base):
    __tablename__ = "stg_meses_estoque"

    id: Mapped[uuid.UUID] = guid_pk()
    importacao_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("importacao_arquivo.id"), nullable=False
    )
    arquivo_origem: Mapped[str] = mapped_column(mssql.NVARCHAR(500), nullable=False)
    aba_origem: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    linha_origem: Mapped[int] = mapped_column(Integer, nullable=False)
    divisional: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    canal: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    marca: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    curva: Mapped[str | None] = mapped_column(mssql.NVARCHAR(50), nullable=True)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    meses_estoque = mapped_column(Numeric(18, 4), nullable=False)


class StgOrcamento(Base):
    __tablename__ = "stg_orcamento"

    id: Mapped[uuid.UUID] = guid_pk()
    importacao_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("importacao_arquivo.id"), nullable=False
    )
    arquivo_origem: Mapped[str] = mapped_column(mssql.NVARCHAR(500), nullable=False)
    aba_origem: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    linha_origem: Mapped[int] = mapped_column(Integer, nullable=False)
    nivel: Mapped[str] = mapped_column(mssql.NVARCHAR(50), nullable=False)
    nome_centro: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    canal: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    uf: Mapped[str | None] = mapped_column(mssql.NVARCHAR(2), nullable=True)
    rede: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    divisional: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    codigo_sku: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    material: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    marca: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    submarca: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    categoria: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    lancamento: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    classificacao: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    sellin_quantidade = mapped_column(Numeric(18, 4), nullable=True)
    sellin_valor_rs = mapped_column(Numeric(18, 4), nullable=True)
    sellout_quantidade = mapped_column(Numeric(18, 4), nullable=True)
    sellout_valor_rs = mapped_column(Numeric(18, 4), nullable=True)


class StgPreco(Base):
    __tablename__ = "stg_preco"

    id: Mapped[uuid.UUID] = guid_pk()
    importacao_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("importacao_arquivo.id"), nullable=False
    )
    arquivo_origem: Mapped[str] = mapped_column(mssql.NVARCHAR(500), nullable=False)
    aba_origem: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    linha_origem: Mapped[int] = mapped_column(Integer, nullable=False)
    canal: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    uf: Mapped[str | None] = mapped_column(mssql.NVARCHAR(2), nullable=True)
    rede: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    codigo_sku: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    material: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    marca: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    tipo: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    preco_sellin = mapped_column(Numeric(18, 6), nullable=True)
    preco_sellout = mapped_column(Numeric(18, 6), nullable=True)


class _FatoVendaMixin:
    id: Mapped[uuid.UUID] = guid_pk()
    produto_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_produto.id"))
    rede_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_rede.id"))
    canal_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_canal.id"))
    regional_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_regional.id"))
    divisional_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_divisional.id"))
    uf_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_uf.id"))
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    valor_rs = mapped_column(Numeric(18, 4), nullable=True)
    quantidade = mapped_column(Numeric(18, 4), nullable=True)
    origem_aba: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    importacao_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("importacao_arquivo.id"))


class FatoSellin(_FatoVendaMixin, Base):
    __tablename__ = "fato_sellin"
    __table_args__ = (Index("ix_fato_sellin_consulta", "ano", "mes", "produto_id", "canal_id"),)


class FatoSellout(_FatoVendaMixin, Base):
    __tablename__ = "fato_sellout"
    __table_args__ = (Index("ix_fato_sellout_consulta", "ano", "mes", "produto_id", "canal_id"),)


class FatoEstoque(Base):
    __tablename__ = "fato_estoque"
    __table_args__ = (Index("ix_fato_estoque_consulta", "ano", "mes", "produto_id", "canal_id"),)

    id: Mapped[uuid.UUID] = guid_pk()
    produto_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_produto.id"))
    rede_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_rede.id"))
    canal_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_canal.id"))
    regional_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_regional.id"))
    divisional_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_divisional.id"))
    uf_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_uf.id"))
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    quantidade = mapped_column(Numeric(18, 4), nullable=True)
    origem_aba: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    importacao_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("importacao_arquivo.id"))


class FatoPositivacao(Base):
    __tablename__ = "fato_positivacao"
    __table_args__ = (Index("ix_fato_positivacao_consulta", "ano", "mes", "produto_id", "canal_id"),)

    id: Mapped[uuid.UUID] = guid_pk()
    produto_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_produto.id"))
    rede_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_rede.id"))
    canal_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_canal.id"))
    regional_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_regional.id"))
    divisional_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_divisional.id"))
    uf_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_uf.id"))
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    quantidade = mapped_column(Numeric(18, 4), nullable=True)
    origem: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    origem_aba: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    importacao_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("importacao_arquivo.id"))


class ParametroPhase(Base):
    __tablename__ = "parametro_phase"

    id: Mapped[uuid.UUID] = guid_pk()
    canal_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_canal.id"))
    divisional_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_divisional.id"))
    marca_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_marca.id"))
    categoria_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_categoria.id"))
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    percentual = mapped_column(Numeric(18, 8), nullable=False)
    importacao_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("importacao_arquivo.id"))


class ParametroBaseIm(Base):
    __tablename__ = "parametro_base_im"

    id: Mapped[uuid.UUID] = guid_pk()
    produto_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_produto.id"))
    canal_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_canal.id"))
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    valor = mapped_column(Numeric(18, 4), nullable=True)
    importacao_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("importacao_arquivo.id"))


class ParametroMesesEstoque(Base):
    __tablename__ = "parametro_meses_estoque"
    __table_args__ = (
        Index(
            "ix_parametro_meses_estoque_consulta",
            "divisional_id",
            "canal_id",
            "marca_id",
            "mes",
        ),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    divisional_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("dim_divisional.id"), nullable=False
    )
    canal_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("dim_canal.id"), nullable=False
    )
    marca_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("dim_marca.id"), nullable=False
    )
    curva: Mapped[str | None] = mapped_column(mssql.NVARCHAR(50), nullable=True)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    meses_estoque = mapped_column(Numeric(18, 4), nullable=False)
    importacao_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID_PK, ForeignKey("importacao_arquivo.id")
    )


class ParametroOrcamento(Base):
    __tablename__ = "parametro_orcamento"
    __table_args__ = (
        Index(
            "ix_parametro_orcamento_consulta",
            "nivel",
            "ano",
            "mes",
            "produto_id",
            "canal_id",
        ),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    produto_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("dim_produto.id"), nullable=False
    )
    rede_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_rede.id"))
    canal_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_canal.id"))
    divisional_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID_PK, ForeignKey("dim_divisional.id")
    )
    uf_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_uf.id"))
    nivel: Mapped[str] = mapped_column(mssql.NVARCHAR(50), nullable=False)
    nome_centro: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    sellin_quantidade = mapped_column(Numeric(18, 4), nullable=True)
    sellin_valor_rs = mapped_column(Numeric(18, 4), nullable=True)
    sellout_quantidade = mapped_column(Numeric(18, 4), nullable=True)
    sellout_valor_rs = mapped_column(Numeric(18, 4), nullable=True)
    importacao_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID_PK, ForeignKey("importacao_arquivo.id")
    )


class ParametroPreco(Base):
    __tablename__ = "parametro_preco"
    __table_args__ = (
        Index(
            "ix_parametro_preco_consulta",
            "ano",
            "mes",
            "produto_id",
            "canal_id",
        ),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    produto_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("dim_produto.id"), nullable=False
    )
    rede_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_rede.id"))
    canal_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("dim_canal.id"), nullable=False
    )
    uf_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_uf.id"))
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    preco_sellin = mapped_column(Numeric(18, 6), nullable=True)
    preco_sellout = mapped_column(Numeric(18, 6), nullable=True)
    importacao_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID_PK, ForeignKey("importacao_arquivo.id")
    )


class DePara(Base):
    __tablename__ = "de_para"

    id: Mapped[uuid.UUID] = guid_pk()
    codigo_origem: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    codigo_destino: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    material: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    marca: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    observacao: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)


class Cenario(Base):
    __tablename__ = "cenario"
    __table_args__ = (
        CheckConstraint(
            "status in ('rascunho','em_analise','aprovado','congelado')",
            name="ck_cenario_status",
        ),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    nome: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    descricao: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)
    status: Mapped[str] = mapped_column(
        mssql.NVARCHAR(50), nullable=False, server_default=text("'rascunho'")
    )
    criado_por: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    criado_em = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))
    atualizado_em = mapped_column(mssql.DATETIME2, nullable=True)
    cenario_base_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("cenario.id"))
    bloqueado: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))


class CenarioVersao(Base):
    __tablename__ = "cenario_versao"

    id: Mapped[uuid.UUID] = guid_pk()
    cenario_id: Mapped[uuid.UUID] = mapped_column(UUID_PK, ForeignKey("cenario.id"), nullable=False)
    numero_versao: Mapped[int] = mapped_column(Integer, nullable=False)
    descricao: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)
    criado_por: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    criado_em = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))
    metadata_json: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)


class ColaboracaoCiclo(Base):
    __tablename__ = "colaboracao_ciclo"
    __table_args__ = (
        Index("ix_colaboracao_ciclo_ano_status", "ano", "status", "criado_em"),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    nome: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes_corte: Mapped[int] = mapped_column(Integer, nullable=False)
    mes_inicio_editavel: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        mssql.NVARCHAR(50), nullable=False, server_default=text("'rascunho'")
    )
    criado_em = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))
    atualizado_em = mapped_column(mssql.DATETIME2, nullable=True)
    bloqueado: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))
    skus_liberados_configurados: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("0")
    )


class ColaboracaoSkuLiberado(Base):
    __tablename__ = "colaboracao_sku_liberado"
    __table_args__ = (
        UniqueConstraint("ciclo_id", "codigo_sku", name="uq_colaboracao_sku_liberado"),
        Index("ix_colaboracao_sku_liberado_ciclo", "ciclo_id", "ativo"),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    ciclo_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("colaboracao_ciclo.id"), nullable=False
    )
    codigo_sku: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    material: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("1"))
    criado_em = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))
    atualizado_em = mapped_column(mssql.DATETIME2, nullable=True)


class ColaboracaoAjusteDivisional(Base):
    __tablename__ = "colaboracao_ajuste_divisional"
    __table_args__ = (
        UniqueConstraint(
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
        Index(
            "ix_colaboracao_ajuste_divisional_lookup",
            "cenario_id",
            "ciclo_id",
            "canal",
            "divisional",
            "codigo_sku",
            "ano",
            "mes",
        ),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    cenario_id: Mapped[uuid.UUID] = mapped_column(UUID_PK, ForeignKey("cenario.id"), nullable=False)
    ciclo_id: Mapped[uuid.UUID] = mapped_column(
        UUID_PK, ForeignKey("colaboracao_ciclo.id"), nullable=False
    )
    tipo_indicador: Mapped[str] = mapped_column(
        mssql.NVARCHAR(100), nullable=False, server_default=text("'sellout'")
    )
    tipo_medida: Mapped[str] = mapped_column(
        mssql.NVARCHAR(100), nullable=False, server_default=text("'qtde'")
    )
    canal: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    divisional: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    material: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    codigo_sku: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    descricao: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    valor_contribuicao_comercial = mapped_column(Numeric(18, 4), nullable=True)
    valor_orcamento = mapped_column(Numeric(18, 4), nullable=True)
    observacao: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    considerar_novo_valor: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))
    valor_base = mapped_column(Numeric(18, 4), nullable=True)
    valor_final_aplicado = mapped_column(Numeric(18, 4), nullable=True)
    origem: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    usuario_alteracao: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    data_alteracao = mapped_column(mssql.DATETIME2, nullable=True)


class CenarioAjusteDivisional(Base):
    __tablename__ = "cenario_ajuste_divisional"
    __table_args__ = (
        UniqueConstraint(
            "cenario_id",
            "tipo_indicador",
            "tipo_medida",
            "canal",
            "divisional",
            "codigo_sku",
            "ano",
            "mes",
            name="uq_ajuste_divisional_chave_mes",
        ),
        Index(
            "ix_ajuste_divisional_lookup",
            "cenario_id",
            "tipo_indicador",
            "tipo_medida",
            "canal",
            "divisional",
            "codigo_sku",
            "ano",
            "mes",
        ),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    cenario_id: Mapped[uuid.UUID] = mapped_column(UUID_PK, ForeignKey("cenario.id"), nullable=False)
    tipo_indicador: Mapped[str] = mapped_column(
        mssql.NVARCHAR(100), nullable=False, server_default=text("'sellout'")
    )
    tipo_medida: Mapped[str] = mapped_column(
        mssql.NVARCHAR(100), nullable=False, server_default=text("'qtde'")
    )
    canal: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    divisional: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    material: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    codigo_sku: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    descricao: Mapped[str | None] = mapped_column(mssql.NVARCHAR(500), nullable=True)
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    valor_contribuicao_comercial = mapped_column(Numeric(18, 4), nullable=True)
    valor_orcamento = mapped_column(Numeric(18, 4), nullable=True)
    observacao: Mapped[str | None] = mapped_column(mssql.NVARCHAR(100), nullable=True)
    considerar_novo_valor: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("0"))
    valor_base = mapped_column(Numeric(18, 4), nullable=True)
    valor_final_aplicado = mapped_column(Numeric(18, 4), nullable=True)
    usuario_alteracao: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    data_alteracao = mapped_column(mssql.DATETIME2, nullable=True)


class CenarioAjusteRede(Base):
    __tablename__ = "cenario_ajuste_rede"
    __table_args__ = (
        UniqueConstraint(
            "cenario_id",
            "rede",
            "codigo_sku",
            "ano",
            "mes",
            "tipo_medida",
            name="uq_ajuste_rede_chave_mes",
        ),
        Index(
            "ix_ajuste_rede_lookup",
            "cenario_id",
            "rede",
            "codigo_sku",
            "ano",
            "mes",
            "tipo_medida",
        ),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    cenario_id: Mapped[uuid.UUID] = mapped_column(UUID_PK, ForeignKey("cenario.id"), nullable=False)
    rede: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    codigo_sku: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo_medida: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    valor = mapped_column(Numeric(18, 4), nullable=True)
    usuario_alteracao: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    data_alteracao = mapped_column(mssql.DATETIME2, nullable=True)


class CenarioResultadoMensal(Base):
    __tablename__ = "cenario_resultado_mensal"
    __table_args__ = (
        Index("ix_resultado_mensal_consulta", "cenario_id", "ano", "mes", "tipo_indicador"),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    cenario_id: Mapped[uuid.UUID] = mapped_column(UUID_PK, ForeignKey("cenario.id"), nullable=False)
    produto_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_produto.id"))
    rede_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_rede.id"))
    canal_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_canal.id"))
    regional_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_regional.id"))
    divisional_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_divisional.id"))
    uf_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, ForeignKey("dim_uf.id"))
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo_indicador: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    tipo_medida: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    bloco: Mapped[str] = mapped_column(
        mssql.NVARCHAR(100), nullable=False, server_default=text("'RealFCT'")
    )
    valor = mapped_column(Numeric(18, 4), nullable=True)
    valor_base = mapped_column(Numeric(18, 4), nullable=True)
    variacao_abs = mapped_column(Numeric(18, 4), nullable=True)
    variacao_pct = mapped_column(Numeric(18, 8), nullable=True)
    calculado_em = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))


class CenarioResultadoAgregado(Base):
    __tablename__ = "cenario_resultado_agregado"
    __table_args__ = (
        Index("ix_resultado_agregado_consulta", "cenario_id", "ano", "mes", "nivel_agregacao"),
    )

    id: Mapped[uuid.UUID] = guid_pk()
    cenario_id: Mapped[uuid.UUID] = mapped_column(UUID_PK, ForeignKey("cenario.id"), nullable=False)
    nivel_agregacao: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    chave_agregacao: Mapped[str] = mapped_column(mssql.NVARCHAR(500), nullable=False)
    ano: Mapped[int] = mapped_column(Integer, nullable=False)
    mes: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo_indicador: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    tipo_medida: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    valor = mapped_column(Numeric(18, 4), nullable=True)
    calculado_em = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))


class CenarioLogAlteracao(Base):
    __tablename__ = "cenario_log_alteracao"
    __table_args__ = (Index("ix_cenario_log_alteracao", "cenario_id", "data_alteracao"),)

    id: Mapped[uuid.UUID] = guid_pk()
    cenario_id: Mapped[uuid.UUID] = mapped_column(UUID_PK, ForeignKey("cenario.id"), nullable=False)
    entidade: Mapped[str] = mapped_column(mssql.NVARCHAR(100), nullable=False)
    entidade_id: Mapped[uuid.UUID | None] = mapped_column(UUID_PK, nullable=True)
    campo: Mapped[str] = mapped_column(mssql.NVARCHAR(255), nullable=False)
    valor_anterior: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)
    valor_novo: Mapped[str | None] = mapped_column(NVARCHAR_MAX, nullable=True)
    usuario: Mapped[str | None] = mapped_column(mssql.NVARCHAR(255), nullable=True)
    data_alteracao = mapped_column(mssql.DATETIME2, nullable=False, server_default=text("SYSUTCDATETIME()"))

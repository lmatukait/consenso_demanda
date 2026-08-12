from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import UUID

from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calculation.rules import calcular_valor_aplicado
from app.importers.bases.normalization import (
    normalize_business_value,
    should_mirror_sellin_to_sellout,
)
from app.models.entities import (
    Cenario,
    CenarioAjusteDivisional,
    CenarioAjusteRede,
    DePara,
    DimCanal,
    DimCategoria,
    DimDivisional,
    DimMarca,
    DimProduto,
    DimRede,
    DimUf,
    FatoEstoque,
    FatoPositivacao,
    FatoSellin,
    FatoSellout,
    ImportacaoArquivo,
    ImportacaoErro,
    ParametroBaseIm,
    ParametroPhase,
)

REQUIRED_SHEETS = {
    "Previsão Vendas - Rede|UF|SKU",
    "Colaborativa Redes",
    "Colaborativa Divisionais",
    "Painel",
    "SellIn R$|Qtde",
    "SellOut R$|Qtde - OPL",
    "SellOut R$ - Redes",
    "SellOut Qtde - Redes",
    "Estoque Qtde - Redes",
    "Estoque Qtde - OPL",
    "Positivação",
    "DePara",
    "Base IM",
    "Phase",
    "Meses Estoque",
}

MONTH_NAMES = {
    "jan": 1,
    "janeiro": 1,
    "fev": 2,
    "fevereiro": 2,
    "mar": 3,
    "marco": 3,
    "março": 3,
    "abr": 4,
    "abril": 4,
    "mai": 5,
    "maio": 5,
    "jun": 6,
    "junho": 6,
    "jul": 7,
    "julho": 7,
    "ago": 8,
    "agosto": 8,
    "set": 9,
    "setembro": 9,
    "out": 10,
    "outubro": 10,
    "nov": 11,
    "novembro": 11,
    "dez": 12,
    "dezembro": 12,
}


@dataclass
class ImportStats:
    linhas: int = 0
    erros: int = 0


def validar_extensao_excel(path: Path) -> None:
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Arquivo de importacao deve estar no formato .xlsx.")


class WorkbookImporter:
    def __init__(self, db: Session, importacao: ImportacaoArquivo, cenario_id: UUID | None = None):
        self.db = db
        self.importacao = importacao
        self.cenario_id = cenario_id
        self.stats = ImportStats()
        self.cache: dict[tuple[str, str], object] = {}
        self.depara_cache: dict[str, DePara] = {}
        self.divisional_adjustments_cache: dict[tuple[str, str, str, str, str, int, int], CenarioAjusteDivisional] = {}
        self.rede_adjustments_cache: dict[tuple[str, str, int, int, str], CenarioAjusteRede] = {}
        self.base_im_cache: dict[tuple[str, str, int, int], Decimal] = {}
        self.uf_to_divisional: dict[str, str] = {}


    def run(self, path: Path) -> ImportacaoArquivo:
        validar_extensao_excel(path)
        self.importacao.status = "processando"
        self.importacao.mensagem = None
        self.db.commit()

        try:
            workbook = load_workbook(path, read_only=True, data_only=True)
            self._validate_sheets(workbook.sheetnames)
            cenario = self._get_or_create_import_scenario()

            self._warm_caches()

            self._import_depara(workbook)
            self._import_base_im(workbook)
            self._import_phase(workbook)
            self._import_colaborativa_divisionais(workbook, cenario.id)
            self._import_colaborativa_redes(workbook, cenario.id)
            self._import_sellin(workbook, "SellIn R$|Qtde")
            self._import_sellin(workbook, "SellIn R$|Qtde 23|24")
            self._import_sellout_opl(workbook, "SellOut R$|Qtde - OPL")
            self._import_sellout_redes(workbook, "SellOut R$ - Redes", "rs")
            self._import_sellout_redes(workbook, "SellOut Qtde - Redes", "qtde")
            self._import_estoque_generico(workbook, "Estoque Qtde - Redes")
            self._import_estoque_generico(workbook, "Estoque Qtde - OPL")
            self._import_positivacao_generica(workbook, "Positivação")
            self._import_positivacao_generica(workbook, "Positivação - Redes")
            workbook.close()

            self.importacao.status = "concluida" if self.stats.erros == 0 else "concluida_com_erros"
            self.importacao.total_linhas = self.stats.linhas
            self.importacao.total_erros = self.stats.erros
            self.importacao.finalizado_em = utcnow()
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            self.importacao.status = "erro"
            self.importacao.total_linhas = self.stats.linhas
            self.importacao.total_erros = self.stats.erros + 1
            self.importacao.mensagem = exc.__class__.__name__
            self.importacao.finalizado_em = utcnow()
            self.db.add(self.importacao)
            self.db.commit()
            raise

        return self.importacao

    def _warm_caches(self) -> None:
        # Pre-cache dimensions to avoid individual queries
        for model, key_field in [
            (DimCanal, "nome"),
            (DimRede, "nome"),
            (DimDivisional, "nome"),
            (DimUf, "sigla"),
            (DimMarca, "nome"),
            (DimCategoria, "nome"),
            (DimProduto, "codigo_sku"),
        ]:
            records = self.db.scalars(select(model)).all()
            for r in records:
                val = getattr(r, key_field)
                if val:
                    self.cache[(model.__name__, f"{key_field}:{val.casefold()}")] = r

        # Pre-cache DePara
        deparas = self.db.scalars(select(DePara)).all()
        for dp in deparas:
            if dp.codigo_origem:
                self.depara_cache[dp.codigo_origem.casefold()] = dp


    def _validate_sheets(self, sheetnames: list[str]) -> None:
        missing = sorted(REQUIRED_SHEETS - set(sheetnames))
        for sheet_name in missing:
            self._add_error(sheet_name, None, None, "Aba obrigatoria nao encontrada.")

    def _get_or_create_import_scenario(self) -> Cenario:
        if self.cenario_id:
            cenario = self.db.get(Cenario, self.cenario_id)
            if cenario:
                return cenario

        cenario = self.db.scalar(select(Cenario).where(Cenario.nome == "Cenário Base 2026"))
        if cenario:
            return cenario

        cenario = Cenario(
            nome="Cenário Base 2026",
            descricao="Criado automaticamente pela importacao inicial da planilha.",
            status="rascunho",
            criado_por=self.importacao.usuario,
        )
        self.db.add(cenario)
        self.db.flush()
        return cenario

    def _import_depara(self, workbook) -> None:
        if "DePara" not in workbook.sheetnames:
            return
        ws = workbook["DePara"]
        headers = row_header_map(next(ws.iter_rows(min_row=1, max_row=1, values_only=True)))
        for row_num, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                codigo = clean_str(value_by_header(values, headers, "codmaterial"))
                if not codigo:
                    continue
                material = clean_str(value_by_header(values, headers, "material"))
                marca_nome = clean_str(value_by_header(values, headers, "marca"))
                destino = clean_str(value_by_header(values, headers, "depara"))
                observacao = clean_str(value_by_header(values, headers, "observacao"))
                marca = self._get_or_create(DimMarca, "nome", marca_nome) if marca_nome else None
                produto = self._get_or_create(DimProduto, "codigo_sku", destino or codigo)
                if material and not produto.material:
                    produto.material = material
                if marca and not produto.marca_id:
                    produto.marca_id = marca.id
                existing = self.depara_cache.get(codigo.casefold())
                if existing is None:
                    new_dp = DePara(
                        codigo_origem=codigo,
                        codigo_destino=destino,
                        material=material,
                        marca=marca_nome,
                        observacao=observacao,
                    )
                    self.db.add(new_dp)
                    self.depara_cache[codigo.casefold()] = new_dp
                self._tick()
            except Exception as exc:
                self._row_error("DePara", row_num, None, exc)

    def _import_base_im(self, workbook) -> None:
        if "Base IM" not in workbook.sheetnames:
            return
        ws = workbook["Base IM"]
        headers_raw = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
        headers = row_header_map(headers_raw)
        month_columns = month_columns_from_headers(headers_raw, default_year=2026)
        for row_num, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                codigo = clean_str(value_by_header(values, headers, "codigo"))
                if not codigo:
                    continue
                material = clean_str(value_by_header(values, headers, "material"))
                canal_nome = normalize_business_text(value_by_header(values, headers, "canal"))
                marca_nome = clean_str(value_by_header(values, headers, "marca"))
                categoria_nome = clean_str(value_by_header(values, headers, "categoriamkt"))
                produto = self._get_or_create_produto(codigo, material, marca_nome, categoria_nome)
                canal = self._get_or_create(DimCanal, "nome", canal_nome) if canal_nome else None
                for col_idx, ano, mes in month_columns:
                    valor = to_decimal(values[col_idx - 1] if col_idx <= len(values) else None)
                    if valor is None:
                        continue
                    if canal_nome:
                        self.base_im_cache[(codigo.casefold(), canal_nome.casefold(), ano, mes)] = valor
                    self.db.add(
                        ParametroBaseIm(
                            produto_id=produto.id,
                            canal_id=canal.id if canal else None,
                            ano=ano,
                            mes=mes,
                            valor=valor,
                            importacao_id=self.importacao.id,
                        )
                    )
                self._tick()
            except Exception as exc:
                self._row_error("Base IM", row_num, None, exc)

    def _import_phase(self, workbook) -> None:
        if "Phase" not in workbook.sheetnames:
            return
        ws = workbook["Phase"]
        headers_raw = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
        month_columns = month_columns_from_headers(headers_raw, default_year=2026)
        for row_num, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                for col_idx, ano, mes in month_columns:
                    percentual = to_decimal(values[col_idx - 1] if col_idx <= len(values) else None, precision=8)
                    if percentual is None:
                        continue
                    self.db.add(
                        ParametroPhase(
                            ano=ano,
                            mes=mes,
                            percentual=percentual,
                            importacao_id=self.importacao.id,
                        )
                    )
                self._tick()
            except Exception as exc:
                self._row_error("Phase", row_num, None, exc)

    def _import_colaborativa_divisionais(self, workbook, cenario_id: UUID) -> None:
        sheet_name = "Colaborativa Divisionais"
        if sheet_name not in workbook.sheetnames:
            return
        ws = workbook[sheet_name]
        
        # Warm CenarioAjusteDivisional cache for this scenario
        existing_adjustments = self.db.scalars(
            select(CenarioAjusteDivisional).where(CenarioAjusteDivisional.cenario_id == cenario_id)
        ).all()
        for a in existing_adjustments:
            key = (
                a.tipo_indicador,
                a.tipo_medida,
                a.canal.casefold() if a.canal else "",
                a.divisional.casefold() if a.divisional else "",
                a.codigo_sku.casefold() if a.codigo_sku else "",
                a.ano,
                a.mes,
            )
            self.divisional_adjustments_cache[key] = a

        base_months = column_range("J", "U")
        contrib_months = column_range("AI", "AT")
        orcamento_months = column_range("BO", "BZ")
        fallback_orcamento_months = column_range("AX", "BI")
        for row_num, values in enumerate(ws.iter_rows(min_row=4, values_only=True), start=4):
            try:
                tipo = normalize_indicator(values[1] if len(values) > 1 else None)
                medida = normalize_measure(values[2] if len(values) > 2 else None)
                ano = to_int(values[3] if len(values) > 3 else 2026) or 2026
                descricao = clean_str(values[4] if len(values) > 4 else None)
                canal = normalize_business_text(values[5] if len(values) > 5 else None)
                divisional = normalize_business_text(values[6] if len(values) > 6 else None)
                material = clean_str(values[7] if len(values) > 7 else None)
                codigo = clean_str(values[8] if len(values) > 8 else None)
                observacao = clean_str(values[23] if len(values) > 23 else None)
                considerar = is_yes(values[25] if len(values) > 25 else None)
                if not canal or not divisional or not codigo:
                    continue
                self._get_or_create_produto(codigo, material, None, None)
                for month_idx in range(12):
                    mes = month_idx + 1
                    valor_base = safe_cell(values, base_months[month_idx])
                    if valor_base is not None:
                        valor_base = valor_base.quantize(Decimal("1.0000"))
                    valor_contrib = safe_cell(values, contrib_months[month_idx])
                    if valor_contrib is not None:
                        valor_contrib = valor_contrib.quantize(Decimal("1.0000"))
                    valor_orcamento = safe_cell(values, orcamento_months[month_idx])
                    if valor_orcamento is None:
                        valor_orcamento = safe_cell(values, fallback_orcamento_months[month_idx])
                    if valor_orcamento is not None:
                        valor_orcamento = valor_orcamento.quantize(Decimal("1.0000"))
                    if not considerar:
                        valor_base_im = self._base_im_value(canal, codigo, ano, mes)
                        if valor_base_im is not None:
                            valor_base = valor_base_im
                    item = CenarioAjusteDivisional(
                        cenario_id=cenario_id,
                        tipo_indicador=tipo,
                        tipo_medida=medida,
                        canal=canal,
                        divisional=divisional,
                        material=material,
                        codigo_sku=codigo,
                        descricao=descricao,
                        ano=ano,
                        mes=mes,
                        valor_contribuicao_comercial=valor_contrib,
                        valor_orcamento=valor_orcamento,
                        observacao=observacao,
                        considerar_novo_valor=considerar,
                        valor_base=valor_base,
                        valor_final_aplicado=calcular_valor_aplicado(
                            observacao,
                            considerar,
                            valor_contrib,
                            valor_orcamento,
                            valor_base,
                        ),
                        usuario_alteracao=self.importacao.usuario,
                        data_alteracao=utcnow(),
                    )
                    self._upsert_divisional(item)
                self._tick()
            except Exception as exc:
                self._row_error(sheet_name, row_num, None, exc)

    def _import_colaborativa_redes(self, workbook, cenario_id: UUID) -> None:
        sheet_name = "Colaborativa Redes"
        if sheet_name not in workbook.sheetnames:
            return
        ws = workbook[sheet_name]

        # Warm CenarioAjusteRede cache for this scenario
        existing_redes = self.db.scalars(
            select(CenarioAjusteRede).where(CenarioAjusteRede.cenario_id == cenario_id)
        ).all()
        for r in existing_redes:
            key = (
                r.rede.casefold() if r.rede else "",
                r.codigo_sku.casefold() if r.codigo_sku else "",
                r.ano,
                r.mes,
                r.tipo_medida,
            )
            self.rede_adjustments_cache[key] = r

        sellout_months = dict(zip(range(5, 13), column_range("H", "O"), strict=True))
        sellin_months = dict(zip(range(5, 13), column_range("Q", "X"), strict=True))
        for row_num, values in enumerate(ws.iter_rows(min_row=5, values_only=True), start=5):
            try:
                rede = normalize_business_text(values[0] if len(values) > 0 else None)
                material = clean_str(values[1] if len(values) > 1 else None)
                codigo = clean_str(values[4] if len(values) > 4 else None)
                marca_nome = clean_str(values[5] if len(values) > 5 else None)
                if not rede or not codigo:
                    continue
                self._get_or_create(DimRede, "nome", rede)
                self._get_or_create_produto(codigo, material, marca_nome, None)
                for mes, col_idx in sellout_months.items():
                    self._upsert_rede(
                        CenarioAjusteRede(
                            cenario_id=cenario_id,
                            rede=rede,
                            codigo_sku=codigo,
                            ano=2026,
                            mes=mes,
                            tipo_medida="sellout_qtde",
                            valor=safe_cell(values, col_idx),
                            usuario_alteracao=self.importacao.usuario,
                            data_alteracao=utcnow(),
                        )
                    )
                for mes, col_idx in sellin_months.items():
                    self._upsert_rede(
                        CenarioAjusteRede(
                            cenario_id=cenario_id,
                            rede=rede,
                            codigo_sku=codigo,
                            ano=2026,
                            mes=mes,
                            tipo_medida="sellin_qtde",
                            valor=safe_cell(values, col_idx),
                            usuario_alteracao=self.importacao.usuario,
                            data_alteracao=utcnow(),
                        )
                    )
                self._tick()
            except Exception as exc:
                self._row_error(sheet_name, row_num, None, exc)

    def _import_sellin(self, workbook, sheet_name: str) -> None:
        if sheet_name not in workbook.sheetnames:
            return
        ws = workbook[sheet_name]
        headers = row_header_map(next(ws.iter_rows(min_row=1, max_row=1, values_only=True)))
        for row_num, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                ano = to_int(value_by_header(values, headers, "ano"))
                mes = parse_month(value_by_header(values, headers, "mes"))
                codigo = clean_str(value_by_header(values, headers, "codmaterial"))
                if not ano or not mes or not codigo:
                    continue
                marca_nome = clean_str(value_by_header(values, headers, "marca"))
                produto = self._get_or_create_produto(
                    codigo,
                    clean_str(value_by_header(values, headers, "material")),
                    marca_nome,
                    None,
                )
                canal_raw = value_by_header(values, headers, "canalresumo")
                if canal_raw is None:
                    canal_raw = value_by_header(values, headers, "canal")
                canal_nome = normalize_business_value("canal", canal_raw)
                canal = self._get_or_create(DimCanal, "nome", canal_nome) if canal_nome else None
                rede = self._get_or_create(DimRede, "nome", normalize_business_text(value_by_header(values, headers, "rede"))) if value_by_header(values, headers, "rede") else None
                divisional = self._get_or_create(DimDivisional, "nome", normalize_business_text(value_by_header(values, headers, "divisional"))) if value_by_header(values, headers, "divisional") else None
                uf = self._get_or_create(DimUf, "sigla", clean_str(value_by_header(values, headers, "uf"))) if value_by_header(values, headers, "uf") else None
                if uf and divisional and uf.sigla and divisional.nome:
                    self.uf_to_divisional[uf.sigla.casefold()] = divisional.nome
                common = dict(
                    produto_id=produto.id,
                    rede_id=rede.id if rede else None,
                    canal_id=canal.id if canal else None,
                    divisional_id=divisional.id if divisional else None,
                    uf_id=uf.id if uf else None,
                    ano=ano,
                    mes=mes,
                    valor_rs=to_decimal(value_by_header(values, headers, "faturamento")),
                    quantidade=to_decimal(value_by_header(values, headers, "quantidade")),
                    origem_aba=sheet_name,
                    importacao_id=self.importacao.id,
                )
                self.db.add(FatoSellin(**common))
                if should_mirror_sellin_to_sellout(
                    canal_nome, divisional.nome if divisional else None
                ):
                    self.db.add(FatoSellout(**common))
                self._tick()
            except Exception as exc:
                self._row_error(sheet_name, row_num, None, exc)

    def _import_sellout_opl(self, workbook, sheet_name: str) -> None:
        if sheet_name not in workbook.sheetnames:
            return
        ws = workbook[sheet_name]
        headers = row_header_map(next(ws.iter_rows(min_row=1, max_row=1, values_only=True)))
        canal = self._get_or_create(DimCanal, "nome", "OPL")
        for row_num, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                ano = to_int(value_by_header(values, headers, "ano"))
                mes = parse_month(value_by_header(values, headers, "mes"))
                codigo = clean_str(value_by_header(values, headers, "codmaterial")) or clean_str(
                    value_by_header(values, headers, "depara")
                )
                if not ano or not mes or not codigo:
                    continue
                marca_nome = clean_str(value_by_header(values, headers, "marca"))
                produto = self._get_or_create_produto(
                    codigo,
                    clean_str(value_by_header(values, headers, "material")),
                    marca_nome,
                    None,
                )
                divisional_nome = normalize_business_text(value_by_header(values, headers, "divisional"))
                divisional = self._get_or_create(DimDivisional, "nome", divisional_nome) if divisional_nome else None
                uf = self._get_or_create(DimUf, "sigla", clean_str(value_by_header(values, headers, "uf"))) if value_by_header(values, headers, "uf") else None
                self.db.add(
                    FatoSellout(
                        produto_id=produto.id,
                        canal_id=canal.id,
                        divisional_id=divisional.id if divisional else None,
                        uf_id=uf.id if uf else None,
                        ano=ano,
                        mes=mes,
                        valor_rs=to_decimal(value_by_header(values, headers, "faturamento")),
                        quantidade=to_decimal(value_by_header(values, headers, "quantidade")),
                        origem_aba=sheet_name,
                        importacao_id=self.importacao.id,
                    )
                )
                self._tick()
            except Exception as exc:
                self._row_error(sheet_name, row_num, None, exc)

    def _import_sellout_redes(self, workbook, sheet_name: str, medida: str) -> None:
        if sheet_name not in workbook.sheetnames:
            return
        ws = workbook[sheet_name]
        headers_raw = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
        headers = row_header_map(headers_raw)
        month_columns = month_columns_from_headers(headers_raw)
        for row_num, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                codigo = clean_str(value_by_header(values, headers, "codproduto")) or clean_str(
                    value_by_header(values, headers, "depara")
                )
                if not codigo:
                    continue
                produto = self._get_or_create_produto(
                    codigo,
                    clean_str(value_by_header(values, headers, "produto")) or clean_str(value_by_header(values, headers, "descricao")),
                    clean_str(value_by_header(values, headers, "marca")),
                    None,
                )
                canal = self._get_or_create(DimCanal, "nome", "Redes")
                rede_nome = normalize_business_text(value_by_header(values, headers, "rede"))
                rede = self._get_or_create(DimRede, "nome", rede_nome) if rede_nome else None
                divisional = self._get_or_create(DimDivisional, "nome", "REDES")
                for col_idx, ano, mes in month_columns:
                    value = to_decimal(values[col_idx - 1] if col_idx <= len(values) else None)
                    if value is None:
                        continue
                    kwargs = {"valor_rs": value} if medida == "rs" else {"quantidade": value}
                    self.db.add(
                        FatoSellout(
                            produto_id=produto.id,
                            rede_id=rede.id if rede else None,
                            canal_id=canal.id,
                            divisional_id=divisional.id,
                            ano=ano,
                            mes=mes,
                            origem_aba=sheet_name,
                            importacao_id=self.importacao.id,
                            **kwargs,
                        )
                    )
                self._tick()
            except Exception as exc:
                self._row_error(sheet_name, row_num, None, exc)

    def _import_estoque_generico(self, workbook, sheet_name: str) -> None:
        if sheet_name not in workbook.sheetnames:
            return
        ws = workbook[sheet_name]
        headers_raw = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
        headers = row_header_map(headers_raw)
        month_columns = month_columns_from_headers(headers_raw, default_year=2026)
        for row_num, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                codigo = (
                    clean_str(value_by_header(values, headers, "codigo"))
                    or clean_str(value_by_header(values, headers, "codproduto"))
                    or clean_str(value_by_header(values, headers, "codmaterial"))
                )
                if not codigo:
                    continue
                produto = self._get_or_create_produto(codigo, clean_str(value_by_header(values, headers, "material")), None, None)
                canal = self._get_or_create(DimCanal, "nome", "Redes" if "Redes" in sheet_name else "OPL")
                divisional = None
                if "Redes" in sheet_name:
                    divisional = self._get_or_create(DimDivisional, "nome", "REDES")
                else:
                    uf_sigla = clean_str(value_by_header(values, headers, "uf"))
                    if uf_sigla:
                        div_name = self.uf_to_divisional.get(uf_sigla.casefold())
                        if div_name:
                            divisional = self._get_or_create(DimDivisional, "nome", div_name)

                for col_idx, ano, mes in month_columns:
                    quantidade = to_decimal(values[col_idx - 1] if col_idx <= len(values) else None)
                    if quantidade is None:
                        continue
                    self.db.add(
                        FatoEstoque(
                            produto_id=produto.id,
                            canal_id=canal.id,
                            divisional_id=divisional.id if divisional else None,
                            ano=ano,
                            mes=mes,
                            quantidade=quantidade,
                            origem_aba=sheet_name,
                            importacao_id=self.importacao.id,
                        )
                    )
                self._tick()
            except Exception as exc:
                self._row_error(sheet_name, row_num, None, exc)

    def _import_positivacao_generica(self, workbook, sheet_name: str) -> None:
        if sheet_name not in workbook.sheetnames:
            return
        ws = workbook[sheet_name]
        headers_raw = next(ws.iter_rows(min_row=1, max_row=1, values_only=True))
        headers = row_header_map(headers_raw)
        month_columns = month_columns_from_headers(headers_raw, default_year=2026)
        for row_num, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                codigo = (
                    clean_str(value_by_header(values, headers, "codigo"))
                    or clean_str(value_by_header(values, headers, "codproduto"))
                    or clean_str(value_by_header(values, headers, "codmaterial"))
                )
                ano_row = to_int(value_by_header(values, headers, "ano"))
                mes_row = parse_month(value_by_header(values, headers, "mes"))
                quantidade_row = to_decimal(value_by_header(values, headers, "quantidade"))
                if codigo and ano_row and mes_row and quantidade_row is not None:
                    produto = self._get_or_create_produto(codigo, clean_str(value_by_header(values, headers, "material")), None, None)
                    self.db.add(
                        FatoPositivacao(
                            produto_id=produto.id,
                            ano=ano_row,
                            mes=mes_row,
                            quantidade=quantidade_row,
                            origem_aba=sheet_name,
                            importacao_id=self.importacao.id,
                        )
                    )
                elif codigo and month_columns:
                    produto = self._get_or_create_produto(codigo, clean_str(value_by_header(values, headers, "material")), None, None)
                    for col_idx, ano, mes in month_columns:
                        quantidade = to_decimal(values[col_idx - 1] if col_idx <= len(values) else None)
                        if quantidade is None:
                            continue
                        self.db.add(
                            FatoPositivacao(
                                produto_id=produto.id,
                                ano=ano,
                                mes=mes,
                                quantidade=quantidade,
                                origem_aba=sheet_name,
                                importacao_id=self.importacao.id,
                            )
                        )
                self._tick()
            except Exception as exc:
                self._row_error(sheet_name, row_num, None, exc)

    def _get_or_create_produto(
        self,
        codigo: str,
        material: str | None,
        marca_nome: str | None,
        categoria_nome: str | None,
    ) -> DimProduto:
        produto = self._get_or_create(DimProduto, "codigo_sku", codigo)
        if material and not produto.material:
            produto.material = material
        if marca_nome and not produto.marca_id:
            marca = self._get_or_create(DimMarca, "nome", marca_nome)
            produto.marca_id = marca.id
        if categoria_nome and not produto.categoria_id:
            categoria = self._get_or_create(DimCategoria, "nome", categoria_nome)
            produto.categoria_id = categoria.id
        return produto

    def _base_im_value(self, canal: str | None, codigo: str | None, ano: int, mes: int) -> Decimal | None:
        if not codigo:
            return None
        canal_base = "REDES" if (canal or "").casefold() == "redes" else "INDEPENDENTE"
        return self.base_im_cache.get((codigo.casefold(), canal_base.casefold(), ano, mes))

    def _get_or_create(self, model, key_field: str, value: str):
        value = clean_str(value)
        if not value:
            raise ValueError(f"Valor vazio para {model.__name__}.{key_field}")
        cache_key = (model.__name__, f"{key_field}:{value.casefold()}")
        if cache_key in self.cache:
            return self.cache[cache_key]
        column = getattr(model, key_field)
        obj = self.db.scalar(select(model).where(column == value))
        if obj is None:
            obj = model(**{key_field: value})
            self.db.add(obj)
            self.db.flush()
        self.cache[cache_key] = obj
        return obj

    def _upsert_divisional(self, ajuste: CenarioAjusteDivisional) -> None:
        key = (
            ajuste.tipo_indicador,
            ajuste.tipo_medida,
            ajuste.canal.casefold() if ajuste.canal else "",
            ajuste.divisional.casefold() if ajuste.divisional else "",
            ajuste.codigo_sku.casefold() if ajuste.codigo_sku else "",
            ajuste.ano,
            ajuste.mes,
        )
        existing = self.divisional_adjustments_cache.get(key)
        if existing is None:
            self.db.add(ajuste)
            self.divisional_adjustments_cache[key] = ajuste
            return
        for field in (
            "material",
            "descricao",
            "valor_contribuicao_comercial",
            "valor_orcamento",
            "observacao",
            "considerar_novo_valor",
            "valor_base",
            "valor_final_aplicado",
            "usuario_alteracao",
            "data_alteracao",
        ):
            setattr(existing, field, getattr(ajuste, field))

    def _upsert_rede(self, ajuste: CenarioAjusteRede) -> None:
        key = (
            ajuste.rede.casefold() if ajuste.rede else "",
            ajuste.codigo_sku.casefold() if ajuste.codigo_sku else "",
            ajuste.ano,
            ajuste.mes,
            ajuste.tipo_medida,
        )
        existing = self.rede_adjustments_cache.get(key)
        if existing is None:
            self.db.add(ajuste)
            self.rede_adjustments_cache[key] = ajuste
            return
        existing.valor = ajuste.valor
        existing.usuario_alteracao = ajuste.usuario_alteracao
        existing.data_alteracao = ajuste.data_alteracao

    def _tick(self) -> None:
        self.stats.linhas += 1
        if self.stats.linhas % 1000 == 0:
            self.importacao.total_linhas = self.stats.linhas
            self.importacao.total_erros = self.stats.erros
            self.db.flush()

    def _row_error(self, aba: str, linha: int | None, coluna: str | None, exc: Exception) -> None:
        self._add_error(aba, linha, coluna, f"{exc.__class__.__name__}: {exc}")

    def _add_error(self, aba: str | None, linha: int | None, coluna: str | None, mensagem: str) -> None:
        self.stats.erros += 1
        self.db.add(
            ImportacaoErro(
                importacao_id=self.importacao.id,
                aba=aba,
                linha=linha,
                coluna=coluna,
                mensagem=mensagem[:4000],
                criado_em=utcnow(),
            )
        )


def row_header_map(values: Iterable[object]) -> dict[str, int]:
    headers: dict[str, int] = {}
    for index, value in enumerate(values):
        normalized = normalize_header(value)
        if normalized and normalized not in headers:
            headers[normalized] = index
    return headers


def value_by_header(values: tuple, headers: dict[str, int], header: str):
    index = headers.get(normalize_header(header))
    if index is None or index >= len(values):
        return None
    return values[index]


def month_columns_from_headers(values: Iterable[object], default_year: int | None = None) -> list[tuple[int, int, int]]:
    columns = []
    for index, value in enumerate(values, start=1):
        parsed = parse_month_year(value, default_year=default_year)
        if parsed:
            columns.append((index, parsed[0], parsed[1]))
    return columns


def column_range(start: str, end: str) -> list[int]:
    return list(range(column_index_from_string(start), column_index_from_string(end) + 1))


def safe_cell(values: tuple, one_based_index: int) -> Decimal | None:
    if one_based_index > len(values):
        return None
    return to_decimal(values[one_based_index - 1])


def parse_month_year(value: object, default_year: int | None = None) -> tuple[int, int] | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.year, value.month
    text = str(value).strip().lower().replace(".", "/").replace("-", "/")
    if not text:
        return None
    parts = [part for part in text.split("/") if part]
    if not parts:
        return None
    month = parse_month(parts[0])
    if not month:
        return None
    year = default_year
    if len(parts) > 1:
        raw_year = to_int(parts[1])
        if raw_year:
            year = 2000 + raw_year if raw_year < 100 else raw_year
    if year is None:
        return None
    return year, month


def parse_month(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.month
    if isinstance(value, int) and 1 <= value <= 12:
        return value
    text = str(value).strip().lower().replace(".", "").replace("/", " ")
    if not text:
        return None
    token = text.split()[0]
    return MONTH_NAMES.get(strip_accents(token[:3]), MONTH_NAMES.get(token))


def normalize_header(value: object) -> str:
    return strip_accents(str(value or "").strip().lower()).replace(" ", "").replace(".", "").replace("_", "")


def normalize_business_text(value: object) -> str | None:
    text = clean_str(value)
    return text.upper() if text and text.casefold() == "redes" else text


def normalize_indicator(value: object) -> str:
    text = strip_accents(str(value or "").casefold())
    if "sellin" in text or "sell in" in text or "sell-in" in text:
        return "sellin"
    if "estoque" in text:
        return "estoque"
    if "positiv" in text:
        return "positivacao"
    return "sellout"


def normalize_measure(value: object) -> str:
    text = strip_accents(str(value or "").casefold())
    if "r$" in text or "valor" in text or "rs" == text:
        return "rs"
    return "qtde"


def is_yes(value: object) -> bool:
    return strip_accents(str(value or "").strip().casefold()) == "sim"


def clean_str(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"none", "nan"}:
        return None
    if text.endswith(".0"):
        return text[:-2]
    return text


def to_decimal(value: object, precision: int | None = 4) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        dec = Decimal(str(value).replace(",", "."))
        if precision is not None:
            quantizer = Decimal("1") if precision == 0 else Decimal("1").scaleb(-precision)
            return dec.quantize(quantizer)
        return dec
    except (InvalidOperation, ValueError):
        return None


def to_int(value: object) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(str(value).replace(",", ".")))
    except ValueError:
        return None


def strip_accents(value: str) -> str:
    return (
        value.replace("ç", "c")
        .replace("ã", "a")
        .replace("á", "a")
        .replace("à", "a")
        .replace("â", "a")
        .replace("é", "e")
        .replace("ê", "e")
        .replace("í", "i")
        .replace("ó", "o")
        .replace("ô", "o")
        .replace("õ", "o")
        .replace("ú", "u")
    )


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)

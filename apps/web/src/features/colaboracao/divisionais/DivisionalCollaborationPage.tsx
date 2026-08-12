"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";

import {
  ColaboracaoCiclo,
  CollaborationCellChange,
  CollaborationGridData,
  CollaborationRow,
  getCenarioAtual,
  getColaboracaoCiclos,
  getCollaborationDivisionalGrid,
  salvarColaboracaoCelulas,
  salvarColaboracaoLinha,
  simularColaboracaoImpacto,
} from "@/lib/api";

const MONTH_KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"];
const OBS_OPTIONS = ["Contribuição Comercial", "Orçamento"];

type DirtyCell = {
  row: CollaborationRow;
  mes: number;
  value: number | null;
};

type LineChange = {
  row: CollaborationRow;
  observacao: string | null;
  considerar_novo_valor: boolean;
};

const makeCellKey = (row: CollaborationRow, month: string) => `${row.row_id}|${month}`;
const makeLineKey = (row: CollaborationRow) => row.row_id;

export default function DivisionalCollaborationPage() {
  const [ciclos, setCiclos] = useState<ColaboracaoCiclo[]>([]);
  const [cenarioId, setCenarioId] = useState("");
  const [selectedCicloId, setSelectedCicloId] = useState("");
  const [grid, setGrid] = useState<CollaborationGridData | null>(null);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [dirtyCells, setDirtyCells] = useState<Record<string, DirtyCell>>({});
  const [lineChanges, setLineChanges] = useState<Record<string, LineChange>>({});
  const [status, setStatus] = useState("Carregando...");
  const [isSaving, setIsSaving] = useState(false);
  const [filters, setFilters] = useState({
    canal: "",
    divisional: "",
    marca: "",
    codigo_sku: "",
    search: "",
    page: 1,
    page_size: 15,
  });

  useEffect(() => {
    async function loadInitialData() {
      try {
        const [cenarioAtual, cycleList] = await Promise.all([getCenarioAtual(), getColaboracaoCiclos()]);
        setCiclos(cycleList);
        setCenarioId(cenarioAtual.id);
        setSelectedCicloId(
          cycleList.find((ciclo) => ciclo.status === "aberto")?.id ?? cycleList[0]?.id ?? ""
        );
      } catch (error) {
        setStatus(error instanceof Error ? error.message : "Erro ao carregar dados iniciais");
      }
    }
    loadInitialData();
  }, []);

  const loadGrid = useCallback(async () => {
    if (!cenarioId) return;
    setStatus("Carregando grade colaborativa...");
    try {
      const data = await getCollaborationDivisionalGrid(cenarioId, {
        ciclo_id: selectedCicloId,
        canal: filters.canal,
        divisional: filters.divisional,
        marca: filters.marca,
        codigo_sku: filters.codigo_sku,
        search: filters.search,
        page: filters.page,
        page_size: filters.page_size,
      });
      setGrid(data);
      setSelectedCicloId(data.metadata.ciclo_id);
      setExpanded(new Set(data.groups.map((group) => group.group_key)));
      setDirtyCells({});
      setLineChanges({});
      setStatus(
        `${data.metadata.total_groups} grupos encontrados. Meses editáveis começam em ${data.metadata.mes_inicio_editavel}.`
      );
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Erro ao carregar grade");
    }
  }, [filters, cenarioId, selectedCicloId]);

  useEffect(() => {
    loadGrid();
  }, [loadGrid]);

  const monthColumns = useMemo(
    () => grid?.columns.filter((column) => column.month) ?? [],
    [grid?.columns]
  );

  const pendingCount = Object.keys(dirtyCells).length + Object.keys(lineChanges).length;
  const totalPages = grid ? Math.max(1, Math.ceil(grid.metadata.total_groups / filters.page_size)) : 1;

  function updateFilter(name: keyof typeof filters, value: string | number) {
    setFilters((current) => ({
      ...current,
      [name]: value,
      page: name === "page" ? Number(value) : 1,
    }));
  }

  function setCellValue(row: CollaborationRow, month: string, value: string) {
    const key = makeCellKey(row, month);
    const numericValue = toNumber(value);
    setDirtyCells((current) => ({
      ...current,
      [key]: { row, mes: Number(month), value: numericValue },
    }));
  }

  function setLineValue(row: CollaborationRow, patch: Partial<LineChange>) {
    const key = makeLineKey(row);
    setLineChanges((current) => {
      const currentChange = current[key] ?? {
        row,
        observacao: row.observacao,
        considerar_novo_valor: row.considerar_novo_valor,
      };
      return {
        ...current,
        [key]: { ...currentChange, ...patch, row },
      };
    });
  }

  async function saveChanges() {
    if (!grid || !cenarioId || !selectedCicloId || pendingCount === 0) return;
    setIsSaving(true);
    setStatus("Salvando colaboração e recalculando escopo...");
    try {
      const cellChanges: CollaborationCellChange[] = Object.values(dirtyCells).map(({ row, mes, value }) => ({
        canal: row.canal,
        divisional: row.divisional,
        codigo_sku: row.codigo_sku,
        material: row.material,
        medida: "SellOut",
        unidade: "Qtde",
        ano: row.ano,
        mes,
        valor_contribuicao_comercial: value,
      }));
      if (cellChanges.length > 0) {
        await salvarColaboracaoCelulas(cenarioId, selectedCicloId, cellChanges, "web");
      }
      for (const change of Object.values(lineChanges)) {
        await salvarColaboracaoLinha(cenarioId, {
          ciclo_id: selectedCicloId,
          canal: change.row.canal,
          divisional: change.row.divisional,
          codigo_sku: change.row.codigo_sku,
          material: change.row.material,
          medida: "SellOut",
          unidade: "Qtde",
          ano: change.row.ano,
          observacao: change.observacao,
          considerar_novo_valor: change.considerar_novo_valor,
          usuario: "web",
        });
      }
      await loadGrid();
      setStatus("Alterações salvas e painel invalidado para atualização.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Erro ao salvar alterações");
    } finally {
      setIsSaving(false);
    }
  }

  async function simulateImpact() {
    if (!cenarioId || !selectedCicloId) return;
    const cellChanges: CollaborationCellChange[] = Object.values(dirtyCells).map(({ row, mes, value }) => ({
      canal: row.canal,
      divisional: row.divisional,
      codigo_sku: row.codigo_sku,
      material: row.material,
      medida: "SellOut",
      unidade: "Qtde",
      ano: row.ano,
      mes,
      valor_contribuicao_comercial: value,
    }));
    try {
      const result = await simularColaboracaoImpacto(cenarioId, selectedCicloId, cellChanges);
      setStatus(`Simulação: impacto preliminar ${formatNumber(result.impacto_total)}.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Erro ao simular impacto");
    }
  }

  return (
    <main className="collabPage">
      <header className="collabHeader">
        <div>
          <p className="eyebrow">Colaboração por Divisional</p>
          <h1>Grade regional de preenchimento comercial</h1>
          <p>
            Referências vêm das bases calculadas e a linha editável grava no histórico do ciclo e no
            ajuste divisional usado pelo motor.
          </p>
        </div>
        <Link className="collabBackLink" href="/">
          Voltar ao Painel
        </Link>
        <Link className="collabBackLink" href="/colaboracao/ciclos">
          Controle de Ciclos
        </Link>
      </header>

      <section className="collabFilters">
        <label>
          Ciclo
          <select value={selectedCicloId} onChange={(event) => setSelectedCicloId(event.target.value)}>
            {ciclos.map((ciclo) => (
              <option key={ciclo.id} value={ciclo.id}>
                {ciclo.nome} ({ciclo.status})
              </option>
            ))}
          </select>
        </label>
        <label>
          Canal
          <input value={filters.canal} onChange={(event) => updateFilter("canal", event.target.value)} />
        </label>
        <label>
          Divisional
          <input
            value={filters.divisional}
            onChange={(event) => updateFilter("divisional", event.target.value)}
          />
        </label>
        <label>
          Marca
          <input value={filters.marca} onChange={(event) => updateFilter("marca", event.target.value)} />
        </label>
        <label>
          SKU
          <input
            value={filters.codigo_sku}
            onChange={(event) => updateFilter("codigo_sku", event.target.value)}
          />
        </label>
        <label className="wideFilter">
          Busca
          <input
            placeholder="Código ou material"
            value={filters.search}
            onChange={(event) => updateFilter("search", event.target.value)}
          />
        </label>
      </section>

      <section className="collabToolbar">
        <span>{status}</span>
        <div>
          <button type="button" onClick={simulateImpact} disabled={Object.keys(dirtyCells).length === 0}>
            Simular impacto
          </button>
          <button type="button" onClick={loadGrid} disabled={pendingCount === 0 || isSaving}>
            Descartar alterações
          </button>
          <button type="button" onClick={saveChanges} disabled={pendingCount === 0 || isSaving}>
            {isSaving ? "Salvando..." : `Salvar alterações (${pendingCount})`}
          </button>
        </div>
      </section>

      <section className="collabGridShell">
        {grid?.groups.map((group) => {
          const isExpanded = expanded.has(group.group_key);
          return (
            <article className="skuGroup" key={group.group_key}>
              <button
                type="button"
                className="skuGroupHeader"
                onClick={() =>
                  setExpanded((current) => {
                    const next = new Set(current);
                    if (next.has(group.group_key)) {
                      next.delete(group.group_key);
                    } else {
                      next.add(group.group_key);
                    }
                    return next;
                  })
                }
              >
                <strong>{group.material ?? "Material sem nome"}</strong>
                <span>Código: {group.codigo_sku}</span>
                <span>Marca: {group.marca ?? "-"}</span>
                <span>Canal: {group.canal}</span>
                <span>Divisional: {group.divisional}</span>
              </button>
              {isExpanded && (
                <div className="collabTableWrap">
                  <table className="collabTable">
                    <thead>
                      <tr>
                        <th>Tipo</th>
                        <th>Medida</th>
                        <th>Ano</th>
                        <th>Descrição</th>
                        {monthColumns.map((column) => (
                          <th key={column.key}>{column.label}</th>
                        ))}
                        <th>Ano</th>
                        <th>Média</th>
                        <th>Observação</th>
                      </tr>
                    </thead>
                    <tbody>
                      {group.rows.map((row) => (
                        <tr key={row.row_id} className={rowClassName(row)}>
                          <td>{row.tipo}</td>
                          <td>{row.medida}</td>
                          <td>{row.ano}</td>
                          <td>{row.descricao}</td>
                          {MONTH_KEYS.map((month) => {
                            const dirty = dirtyCells[makeCellKey(row, month)];
                            const cell = row.values[month];
                            const value = getCellValue(row, group.rows, month, dirtyCells);
                            return (
                              <td
                                key={month}
                                className={[
                                  dirty ? "dirtyCell" : cell?.editable ? "editableCell" : "",
                                ]
                                  .filter(Boolean)
                                  .join(" ")}
                              >
                                {cell?.editable ? (
                                  <input
                                    type="number"
                                    value={toNumber(value) ?? ""}
                                    onChange={(event) => setCellValue(row, month, event.target.value)}
                                  />
                                ) : (
                                  row.source === "preco_consenso_demanda"
                                    ? formatCurrency(value)
                                    : cell?.formatted_value ?? ""
                                )}
                              </td>
                            );
                          })}
                          <td>{formatRowValue(row, calculateRowTotal(row, group.rows, dirtyCells))}</td>
                          <td>{formatRowValue(row, calculateRowAverage(row, group.rows, dirtyCells))}</td>
                          <td>
                            {row.editable ? (
                              <select
                                value={
                                  lineChanges[makeLineKey(row)]?.observacao ?? row.observacao ?? OBS_OPTIONS[0]
                                }
                                onChange={(event) => setLineValue(row, { observacao: event.target.value })}
                              >
                                {OBS_OPTIONS.map((option) => (
                                  <option key={option}>{option}</option>
                                ))}
                              </select>
                            ) : (
                              row.observacao ?? ""
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </article>
          );
        })}
      </section>

      <footer className="collabPagination">
        <button
          type="button"
          disabled={filters.page <= 1}
          onClick={() => updateFilter("page", filters.page - 1)}
        >
          Anterior
        </button>
        <span>
          Página {filters.page} de {totalPages}
        </span>
        <button
          type="button"
          disabled={filters.page >= totalPages}
          onClick={() => updateFilter("page", filters.page + 1)}
        >
          Próxima
        </button>
      </footer>
    </main>
  );
}

function getCellValue(
  row: CollaborationRow,
  groupRows: CollaborationRow[],
  month: string,
  dirtyCells: Record<string, DirtyCell>
): number | null {
  if (row.derived_from_row_id) {
    const sourceRow = groupRows.find((candidate) => candidate.row_id === row.derived_from_row_id);
    const unitPrice = toNumber(row.values[month]?.unit_price);
    if (!sourceRow || unitPrice === null) return null;
    const quantity = getCellValue(sourceRow, groupRows, month, dirtyCells);
    return quantity === null ? null : quantity * unitPrice;
  }
  const dirty = dirtyCells[makeCellKey(row, month)];
  return toNumber(dirty ? dirty.value : row.values[month]?.raw_value);
}

function calculateRowTotal(
  row: CollaborationRow,
  groupRows: CollaborationRow[],
  dirtyCells: Record<string, DirtyCell>
) {
  return MONTH_KEYS.reduce((total, month) => {
    const value = getCellValue(row, groupRows, month, dirtyCells);
    return total + (toNumber(value) ?? 0);
  }, 0);
}

function calculateRowAverage(
  row: CollaborationRow,
  groupRows: CollaborationRow[],
  dirtyCells: Record<string, DirtyCell>
) {
  const values = MONTH_KEYS.map((month) => {
    return getCellValue(row, groupRows, month, dirtyCells);
  }).filter((value): value is number => value !== null);
  if (values.length === 0) return 0;
  return values.reduce((total, value) => total + value, 0) / values.length;
}

function formatCurrency(value: number | string | null | undefined) {
  const numericValue = toNumber(value);
  if (numericValue === null) return "";
  return new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
    maximumFractionDigits: 0,
  }).format(numericValue);
}

function formatRowValue(row: CollaborationRow, value: number) {
  return row.source === "preco_consenso_demanda" ? formatCurrency(value) : formatNumber(value);
}

function formatNumber(value: number | string | null | undefined) {
  const numericValue = toNumber(value);
  if (numericValue === null) return "";
  return new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 }).format(numericValue);
}

function toNumber(value: number | string | null | undefined) {
  if (value === null || value === undefined || value === "") return null;
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  const direct = Number(value);
  if (Number.isFinite(direct)) return direct;
  const normalized = value.replace(/\./g, "").replace(",", ".");
  const localized = Number(normalized);
  return Number.isFinite(localized) ? localized : null;
}

function rowClassName(row: CollaborationRow) {
  const classes = [row.editable ? "editableRow" : "referenceRow"];
  if (row.source === "parametro_orcamento") classes.push("budgetRow");
  if (row.source === "cenario_ajuste_divisional" || row.source === "fonte_pendente") {
    classes.push("projectionRow");
  }
  if (row.source === "colaboracao_divisional") classes.push("collaborationRow");
  if (row.source === "preco_consenso_demanda") classes.push("consensusValueRow");
  return classes.join(" ");
}

"use client";

import { memo, useEffect, useRef, useState, useCallback, useMemo, type CSSProperties } from "react";
import Link from "next/link";
import {
  Filter,
  RefreshCcw,
  Save,
  Search,
  AlertCircle
} from "lucide-react";

import { PainelExcelMatrix } from "@/components/PainelExcelMatrix";
import {
  getCenarioAtual,
  getPainelMatriz,
  getProdutos,
  getMarcas,
  getAjustesDivisionais,
  getAjustesRedes,
  getColaboracaoCicloAtual,
  getColaboracaoSkusLiberados,
  getCollaborationCellHistory,
  salvarAjustesDivisionais,
  calcularCenario,
  ColaboracaoCiclo,
  Dimensao,
  AjusteDivisional,
  AjusteRede,
  Produto,
  CollaborationCellHistory,
  PainelMatrizData,
  PainelMatrizCell
} from "@/lib/api";

const USUARIO_PADRAO = "lmatukait@hertzfarma.com.br";
const MESES = [
  { key: "jan", label: "Jan", month: 1 },
  { key: "fev", label: "Fev", month: 2 },
  { key: "mar", label: "Mar", month: 3 },
  { key: "abr", label: "Abr", month: 4 },
  { key: "mai", label: "Mai", month: 5 },
  { key: "jun", label: "Jun", month: 6 },
  { key: "jul", label: "Jul", month: 7 },
  { key: "ago", label: "Ago", month: 8 },
  { key: "set", label: "Set", month: 9 },
  { key: "out", label: "Out", month: 10 },
  { key: "nov", label: "Nov", month: 11 },
  { key: "dez", label: "Dez", month: 12 },
] as const;
const DEFAULT_MES_CORTE = 4;
const SUMMARY_KEYS = ["total", "media", "ytd", "ytg", "tri_1", "tri_2", "tri_3", "tri_4"] as const;
const VALUE_UPDATE_ROWS = new Set(["Real.+FCT", "Real.+I.M."]);
const DIVISIONAL_SOURCE_OPTIONS: {
  source: DivisionalValueSource;
  label: string;
  shortLabel: string;
}[] = [
  { source: "colaborativa", label: "Colaborativa", shortLabel: "C" },
  { source: "orcamento", label: "Orçamento", shortLabel: "O" },
  { source: "im", label: "IM", shortLabel: "IM" },
];
const INDICADORES_OPCIONAIS = [
  "Mercado",
  "MKT Share",
  "Preço",
  "Index",
  "Positivação",
  "Giro",
  "Estoque",
] as const;
const INDICATOR_MONTH_COLUMNS = MESES.map((month) => month.label);
const PANEL_METRIC_OPTIONS = [
  { value: "sellin", label: "Sell-in" },
  { value: "sellout", label: "Sell-out" },
] as const;
const PANEL_UNIT_OPTIONS = [
  { value: "qtde", label: "Unidades" },
  { value: "rs", label: "Valor" },
] as const;

type OptionalIndicator = (typeof INDICADORES_OPCIONAIS)[number];
type PanelMetric = (typeof PANEL_METRIC_OPTIONS)[number]["value"];
type PanelUnit = (typeof PANEL_UNIT_OPTIONS)[number]["value"];

interface IndicatorMockRow {
  label: string;
  values: number[];
  month: number;
  ytd: number;
  mat: number;
  children?: IndicatorMockRow[];
}

function mockIndicatorRow(label: string, value: number, children?: IndicatorMockRow[]): IndicatorMockRow {
  return {
    label,
    values: INDICATOR_MONTH_COLUMNS.map(() => value),
    month: value,
    ytd: value * 5,
    mat: value * 12,
    children,
  };
}

function mockRowsForIndicator(indicator: OptionalIndicator): IndicatorMockRow[] {
  if (indicator === "Positivação" || indicator === "Giro") {
    return [
      mockIndicatorRow("2023", 1000),
      mockIndicatorRow("2024", 1000),
      mockIndicatorRow("2025", 1000),
      mockIndicatorRow("2026", 1000),
    ];
  }

  if (indicator === "Estoque") {
    return [
      mockIndicatorRow("Estoque OPL", 1000, [
        mockIndicatorRow("OPL 1", 300),
        mockIndicatorRow("OPL 2", 300),
        mockIndicatorRow("OPL 3", 400),
      ]),
      mockIndicatorRow("Estoque MG", 1000),
      mockIndicatorRow("Estoque SP", 1000),
      mockIndicatorRow("Estoque RS", 1000),
      mockIndicatorRow("Captação", 1000),
      mockIndicatorRow("Pendência", 1000),
    ];
  }

  return [
    mockIndicatorRow("HERTZ", 1000),
    mockIndicatorRow("Player 1", 1000),
    mockIndicatorRow("Player 2", 1000),
    mockIndicatorRow("Player 3", 1000),
    mockIndicatorRow("Player 4", 1000),
    mockIndicatorRow("Player 5", 1000),
    mockIndicatorRow("TOTAL", 10000),
  ];
}

interface RedeRowPivoted {
  key: string; // `${rede}-${codigo_sku}-${tipo_medida}`
  rede: string;
  codigo_sku: string;
  tipo_medida: string;
  ano: number;
  mai: number | null;
  jun: number | null;
  ytg: number;
  originalRecords: Record<number, AjusteRede>;
}

interface DivisionalRowPivoted {
  key: string;
  tipo_indicador: string;
  tipo_medida: string;
  canal: string;
  divisional: string;
  material: string | null;
  codigo_sku: string;
  descricao: string | null;
  ano: number;
  total: number;
  media: number;
  originalRecords: Record<number, AjusteDivisional>;
}

interface ProductFilterOption {
  codigo_sku: string;
  material: string | null;
  marca: string | null;
}

type DivisionalValueSource = "colaborativa" | "orcamento" | "im";

interface DivisionalMonthEdit {
  source: DivisionalValueSource;
  value?: string;
}

interface DivisionalEdit {
  months: Record<number, DivisionalMonthEdit>;
}

interface OpenDivisionalSourceCell {
  rowKey: string;
  month: number;
}

interface ActiveHistoryPopover {
  key: string;
  left: number;
  top: number;
}

interface DivisionalMatrixRowProps {
  row: DivisionalRowPivoted;
  edit?: DivisionalEdit;
  isBlocked: boolean;
  actionLoading: boolean;
  sourceForDivisional: (record: AjusteDivisional | undefined) => DivisionalValueSource;
  sourceValueForDivisional: (
    record: AjusteDivisional | undefined,
    source: DivisionalValueSource
  ) => number | null;
  formatEditableValue: (value: number | null | undefined) => string;
  onMonthChange: (rowKey: string, month: number, value: string) => void;
  onSourceChange: (
    rowKey: string,
    month: number,
    source: DivisionalValueSource
  ) => void;
  openSourceCell: OpenDivisionalSourceCell | null;
  onSourceMenuToggle: (rowKey: string, month: number) => void;
  onSourceMenuClose: () => void;
  historyCache: Record<string, CollaborationCellHistory>;
  historyLoading: Record<string, boolean>;
  onCellHistoryRequest: (row: DivisionalRowPivoted, month: number) => void;
  activeHistoryKey: string | null;
  onCellHistoryToggle: (row: DivisionalRowPivoted, month: number, rect: DOMRect) => void;
  firstEditableMonth: number;
}

const makeDivisionalHistoryKey = (row: DivisionalRowPivoted, month: number) =>
  `${row.canal}|${row.divisional}|${row.codigo_sku}|${row.ano}|${month}`;

const rowHistoryKeyPrefix = (row: DivisionalRowPivoted) =>
  `${row.canal}|${row.divisional}|${row.codigo_sku}|${row.ano}|`;

function divisionalSourceOption(source: DivisionalValueSource) {
  return DIVISIONAL_SOURCE_OPTIONS.find((option) => option.source === source)
    ?? DIVISIONAL_SOURCE_OPTIONS[0];
}

function formatMatrixNumber(value: number | null, kind: PainelMatrizCell["kind"]) {
  if (value === null || Number.isNaN(value)) return "-";
  const absValue = Math.abs(value);
  if (kind === "percent") {
    return `${new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 }).format(value * 100)}%`;
  }
  if (absValue >= 1_000_000) {
    return `${new Intl.NumberFormat("pt-BR", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value / 1_000_000)}M`;
  }
  if (absValue >= 1_000) {
    return `${new Intl.NumberFormat("pt-BR", {
      minimumFractionDigits: 1,
      maximumFractionDigits: 1,
    }).format(value / 1_000)}k`;
  }
  return new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: kind === "quantity" ? 0 : 2,
    maximumFractionDigits: kind === "quantity" ? 0 : 2,
  }).format(value);
}

function trendFor(value: number | null): PainelMatrizCell["trend"] {
  if (value === null) return null;
  if (value > 0) return "up";
  if (value < 0) return "down";
  return "neutral";
}

function cellClassFor(key: string) {
  if (key === "total" || key === "media") return "strong";
  if (key === "ytd" || key === "ytg") return "split";
  if (key.startsWith("tri_")) return "quarter";
  return "";
}

function variationClassFor(value: number | null, key: string) {
  const classes = [cellClassFor(key)];
  if (value === null || value === 0) {
    classes.push("trend-neutral");
  } else if (value > 0) {
    classes.push("trend-up");
  } else {
    classes.push("trend-down");
  }
  return classes.filter(Boolean).join(" ");
}

function formatHistoryNumber(value: number | null) {
  if (value === null) return "";
  return new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 }).format(value);
}

function CellHistoryTooltip({
  history,
  loading,
  className = "",
  style,
  onClose,
}: {
  history?: CollaborationCellHistory;
  loading: boolean;
  className?: string;
  style?: CSSProperties;
  onClose?: () => void;
}) {
  return (
    <div className={["cellHistoryTooltip", className].filter(Boolean).join(" ")} role="dialog" style={style}>
      <div className="cellHistoryHeader">
        <strong>Histórico colaborativo</strong>
        {onClose && (
          <button type="button" onClick={onClose} aria-label="Fechar histórico">
            ×
          </button>
        )}
      </div>
      {loading && <p>Carregando histórico...</p>}
      {!loading && !history && <p>Clique no botão H para carregar.</p>}
      {!loading && history && history.entries.length === 0 && <p>Sem ciclos salvos para esta célula.</p>}
      {!loading &&
        history?.entries.map((entry) => (
          <div className="historyEntry" key={`${entry.ciclo_id}-${entry.data_alteracao ?? ""}`}>
            <span>{entry.ciclo_nome}:</span>
            <strong>{formatHistoryNumber(entry.valor_exibido)}</strong>
          </div>
        ))}
    </div>
  );
}

const DivisionalMatrixRow = memo(function DivisionalMatrixRow({
  row,
  edit,
  isBlocked,
  actionLoading,
  sourceForDivisional,
  sourceValueForDivisional,
  formatEditableValue,
  onMonthChange,
  onSourceChange,
  openSourceCell,
  onSourceMenuToggle,
  onSourceMenuClose,
  historyCache,
  historyLoading,
  onCellHistoryRequest,
  activeHistoryKey,
  onCellHistoryToggle,
  firstEditableMonth,
}: DivisionalMatrixRowProps) {
  return (
    <tr className={edit ? "changedRow" : undefined}>
      <td className="codeCell" title={row.codigo_sku}>{row.codigo_sku}</td>
      <td className="materialCell" title={row.material ?? row.descricao ?? ""}>
        {row.material ?? row.descricao ?? "-"}
      </td>
      <td className="canalCell" title={row.canal}>{row.canal}</td>
      <td className="divisionalCell" title={row.divisional}>{row.divisional}</td>
      {MESES.map(({ key, label, month }) => {
        const record = row.originalRecords[month];
        const isEditableMonth = month >= firstEditableMonth;
        const monthEdit = isEditableMonth ? edit?.months[month] : undefined;
        const source = monthEdit?.source ?? sourceForDivisional(record);
        const sourceOption = divisionalSourceOption(source);
        const sourceValue = sourceValueForDivisional(record, source);
        const displayValue = monthEdit?.value ?? formatEditableValue(sourceValue);
        const isSourceMenuOpen = openSourceCell?.rowKey === row.key && openSourceCell.month === month;
        const sourceTitle = `${displayValue || "-"} - ${sourceOption.label}`;
        const canShowHistory = true;
        const historyKey = makeDivisionalHistoryKey(row, month);
        const history = historyCache[historyKey];
        const historyTitle = historyLoading[historyKey]
          ? "Carregando histórico colaborativo..."
          : history?.entries.length
          ? history.entries
              .map((entry) => `${entry.ciclo_nome}: ${formatHistoryNumber(entry.valor_exibido)}`)
              .join("\n")
          : sourceTitle;
        const showHistory = (rect: DOMRect) => {
          onCellHistoryRequest(row, month);
          onCellHistoryToggle(row, month, rect);
        };
        const historyButton = (
          <button
            type="button"
            className={[
              "historyToggleButton",
              activeHistoryKey === historyKey ? "active" : "",
            ].filter(Boolean).join(" ")}
            aria-label={`Mostrar histórico de ${label}`}
            title={historyTitle}
            onClick={(event) => {
              event.preventDefault();
              event.stopPropagation();
              showHistory(event.currentTarget.getBoundingClientRect());
            }}
          >
            H
          </button>
        );
        return (
          <td
            key={key}
            className={[
              isEditableMonth ? "editableMonth" : "lockedMonth",
              isSourceMenuOpen ? "sourceMenuOpen" : "",
              canShowHistory ? "historyCell" : "",
            ].filter(Boolean).join(" ")}
            data-history-cell={historyKey}
            title={historyTitle}
          >
            {isEditableMonth ? (
              <div
                className="monthEditor"
                onBlur={(event) => {
                  const nextTarget = event.relatedTarget;
                  if (nextTarget instanceof Node && event.currentTarget.contains(nextTarget)) return;
                  onSourceMenuClose();
                }}
              >
                <div className="monthValueLine">
                  {historyButton}
                  {source === "colaborativa" && (
                    <input
                      className="monthInput compactMonthInput"
                      value={displayValue}
                      onChange={(event) => onMonthChange(row.key, month, event.target.value)}
                      disabled={isBlocked || actionLoading}
                      inputMode="decimal"
                      aria-label={`Valor colaborativo de ${label}`}
                      title={sourceTitle}
                    />
                  )}
                  {source !== "colaborativa" && (
                    <button
                      type="button"
                      className="monthValueButton"
                      onClick={() => onSourceMenuToggle(row.key, month)}
                      disabled={isBlocked || actionLoading}
                      title={sourceTitle}
                    >
                      {displayValue || "-"}
                    </button>
                  )}
                  <button
                    type="button"
                    className={`sourceBadge sourceBadge-${source}`}
                    onClick={() => onSourceMenuToggle(row.key, month)}
                    disabled={isBlocked || actionLoading}
                    aria-haspopup="menu"
                    aria-expanded={isSourceMenuOpen}
                    aria-label={`Selecionar origem de ${label}: ${sourceOption.label}`}
                    title={`Origem: ${sourceOption.label}`}
                  >
                    {sourceOption.shortLabel}
                  </button>
                </div>
                {isSourceMenuOpen && (
                  <div className="monthSourcePopover" role="menu" aria-label={`Opções de origem de ${label}`}>
                    {DIVISIONAL_SOURCE_OPTIONS.map((option) => {
                      const optionValue = formatEditableValue(sourceValueForDivisional(record, option.source)) || "-";
                      const selected = option.source === source;
                      return (
                        <button
                          key={option.source}
                          type="button"
                          className={selected ? "sourceOption selected" : "sourceOption"}
                          role="menuitem"
                          onMouseDown={(event) => event.preventDefault()}
                          onClick={() => {
                            onSourceChange(row.key, month, option.source);
                            onSourceMenuClose();
                          }}
                        >
                          <span>{option.label}</span>
                          <strong>{optionValue}</strong>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            ) : (
              <div className="monthValueLine lockedMonthValueLine">
                {historyButton}
                <span
                  className="lockedValue"
                  title={sourceTitle}
                >
                  {displayValue || "-"}
                </span>
              </div>
            )}
          </td>
        );
      })}
    </tr>
  );
}, areDivisionalRowsEqual);

function areDivisionalRowsEqual(prev: DivisionalMatrixRowProps, next: DivisionalMatrixRowProps) {
  if (
    prev.row !== next.row ||
    prev.edit !== next.edit ||
    prev.isBlocked !== next.isBlocked ||
    prev.actionLoading !== next.actionLoading ||
    prev.firstEditableMonth !== next.firstEditableMonth ||
    prev.sourceForDivisional !== next.sourceForDivisional ||
    prev.sourceValueForDivisional !== next.sourceValueForDivisional ||
    prev.formatEditableValue !== next.formatEditableValue ||
    prev.onMonthChange !== next.onMonthChange ||
    prev.onSourceChange !== next.onSourceChange ||
    prev.onSourceMenuToggle !== next.onSourceMenuToggle ||
    prev.onSourceMenuClose !== next.onSourceMenuClose ||
    prev.onCellHistoryRequest !== next.onCellHistoryRequest ||
    prev.onCellHistoryToggle !== next.onCellHistoryToggle
  ) {
    return false;
  }

  const rowKey = prev.row.key;
  const previousOpenMonth = prev.openSourceCell?.rowKey === rowKey ? prev.openSourceCell.month : null;
  const nextOpenMonth = next.openSourceCell?.rowKey === rowKey ? next.openSourceCell.month : null;
  if (previousOpenMonth !== nextOpenMonth) {
    return false;
  }

  const historyPrefix = rowHistoryKeyPrefix(prev.row);
  const previousActive = prev.activeHistoryKey?.startsWith(historyPrefix) ? prev.activeHistoryKey : null;
  const nextActive = next.activeHistoryKey?.startsWith(historyPrefix) ? next.activeHistoryKey : null;
  if (previousActive !== nextActive) {
    return false;
  }

  for (const { month } of MESES) {
    const key = makeDivisionalHistoryKey(prev.row, month);
    if (prev.historyCache[key] !== next.historyCache[key]) {
      return false;
    }
    if (Boolean(prev.historyLoading[key]) !== Boolean(next.historyLoading[key])) {
      return false;
    }
  }

  return true;
}

function OptionalIndicatorTable({ indicator }: { indicator: OptionalIndicator }) {
  const [isOplOpen, setIsOplOpen] = useState(false);
  const rows = mockRowsForIndicator(indicator);
  const renderRow = (row: IndicatorMockRow, isChild = false) => (
    <tr key={`${indicator}-${row.label}`} className={isChild ? "indicatorChildRow" : undefined}>
      <th>
        {row.children ? (
          <button
            type="button"
            className="indicatorDrillButton"
            onClick={() => setIsOplOpen((current) => !current)}
            aria-expanded={isOplOpen}
          >
            <span aria-hidden>{isOplOpen ? "-" : "+"}</span>
            {row.label}
          </button>
        ) : (
          <span className={isChild ? "indicatorChildLabel" : undefined}>{row.label}</span>
        )}
      </th>
      {row.values.map((value, index) => (
        <td key={`${row.label}-${index}`}>{value}</td>
      ))}
      <td className="indicatorSpacer" />
      <td>{row.month}</td>
      <td>{row.ytd}</td>
      <td>{row.mat}</td>
    </tr>
  );

  return (
    <section className="optionalIndicatorSection" aria-label={`Indicador ${indicator}`}>
      <div className="optionalIndicatorHeader">
        <h2>{indicator}</h2>
        <span>Estrutura preliminar com dados fictícios.</span>
      </div>
      <div className="optionalIndicatorWrap">
        <table className="indicatorMockMatrix">
          <thead>
            <tr>
              <th>{indicator}</th>
              {INDICATOR_MONTH_COLUMNS.map((month) => (
                <th key={month}>{month}</th>
              ))}
              <th className="indicatorSpacer" aria-label="Separador" />
              <th>Mês</th>
              <th>YTD</th>
              <th>MAT</th>
            </tr>
          </thead>
          <tbody>
            {rows.flatMap((row) => [
              renderRow(row),
              ...(row.children && isOplOpen
                ? row.children.map((child) => renderRow(child, true))
                : []),
            ])}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function useDebouncedValue<T>(value: T, delayMs: number) {
  const [debouncedValue, setDebouncedValue] = useState(value);

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setDebouncedValue(value);
    }, delayMs);

    return () => window.clearTimeout(timeoutId);
  }, [value, delayMs]);

  return debouncedValue;
}

export function PlanningScreen({ validationMode = false }: { validationMode?: boolean }) {
  const [cenarioId, setCenarioId] = useState<string>("");

  // Core Data States
  const [painelMatriz, setPainelMatriz] = useState<PainelMatrizData | null>(null);
  const [panelDivisionalMatrices, setPanelDivisionalMatrices] = useState<Record<string, PainelMatrizData>>({});
  const [divisionalMatrixRows, setDivisionalMatrixRows] = useState<DivisionalRowPivoted[]>([]);
  const [redeRows, setRedeRows] = useState<RedeRowPivoted[]>([]);
  const [produtos, setProdutos] = useState<Produto[]>([]);
  const [marcas, setMarcas] = useState<Dimensao[]>([]);
  const [activeCycle, setActiveCycle] = useState<ColaboracaoCiclo | null>(null);
  const [releasedSkuCodes, setReleasedSkuCodes] = useState<Set<string> | null>(null);

  // Filter and loading states
  const filterYear = 2026;
  const [loading, setLoading] = useState<boolean>(true);
  const [actionLoading, setActionLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Dynamic filter selections (for client-side filtering)
  const [filterPanelMetric, setFilterPanelMetric] = useState<PanelMetric>("sellout");
  const [filterPanelUnit, setFilterPanelUnit] = useState<PanelUnit>("qtde");
  const [filterCanal, setFilterCanal] = useState<string>("");
  const [filterDivisional, setFilterDivisional] = useState<string>("");
  const [filterSku, setFilterSku] = useState<string>("");
  const [filterRede, setFilterRede] = useState<string>("");
  const [filterMarca, setFilterMarca] = useState<string>("");
  const [filterMaterial, setFilterMaterial] = useState<string>("");
  const [panelDivisionals, setPanelDivisionals] = useState<string[]>([]);
  const [selectedIndicators, setSelectedIndicators] = useState<OptionalIndicator[]>([]);
  const [divisionalWildcardFilter, setDivisionalWildcardFilter] = useState<string>("");

  // Edit Tracking States
  const [editedDivisionals, setEditedDivisionals] = useState<Record<string, DivisionalEdit>>({});
  const [openDivisionalSourceCell, setOpenDivisionalSourceCell] =
    useState<OpenDivisionalSourceCell | null>(null);
  const [divisionalHistoryCache, setDivisionalHistoryCache] =
    useState<Record<string, CollaborationCellHistory>>({});
  const [divisionalHistoryLoading, setDivisionalHistoryLoading] =
    useState<Record<string, boolean>>({});
  const [activeDivisionalHistory, setActiveDivisionalHistory] =
    useState<ActiveHistoryPopover | null>(null);
  const divisionalHistoryCacheRef = useRef(divisionalHistoryCache);
  const divisionalHistoryLoadingRef = useRef(divisionalHistoryLoading);
  const debouncedDivisionalWildcardFilter = useDebouncedValue(divisionalWildcardFilter, 200);
  const mesCorte = activeCycle?.mes_corte ?? DEFAULT_MES_CORTE;
  const firstEditableMonth = activeCycle?.status === "aberto" ? activeCycle.mes_inicio_editavel : 13;
  const isBlocked = Boolean(activeCycle?.status !== "aberto");

  useEffect(() => {
    divisionalHistoryCacheRef.current = divisionalHistoryCache;
  }, [divisionalHistoryCache]);

  useEffect(() => {
    divisionalHistoryLoadingRef.current = divisionalHistoryLoading;
  }, [divisionalHistoryLoading]);

  // Formatting helpers
  const parseNumber = (val: string): number | null => {
    if (!val || val.trim() === "") return null;
    const normalized = val.replace(/\./g, "").replace(",", ".");
    const num = Number(normalized);
    return isNaN(num) ? null : num;
  };

  const normalizeText = (value: string | null | undefined) =>
    (value ?? "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/\u00a7/g, "c")
      .toLowerCase();

  const isBudgetObservation = useCallback((observacao: string | null | undefined) =>
    normalizeText(observacao) === "orcamento", []);

  const sourceForDivisional = useCallback((
    record: AjusteDivisional | undefined
  ): DivisionalValueSource => {
    if (!record || !record.considerar_novo_valor) return "im";
    return isBudgetObservation(record.observacao) ? "orcamento" : "colaborativa";
  }, [isBudgetObservation]);

  const sourceValueForDivisional = useCallback((
    record: AjusteDivisional | undefined,
    source: DivisionalValueSource
  ) => {
    if (!record) return null;
    if (source === "orcamento") {
      return record.valor_orcamento;
    }
    if (source === "im") {
      return record.valor_im
        ?? (sourceForDivisional(record) === "im" ? record.valor_base : null);
    }
    return record.valor_contribuicao_comercial
      ?? (sourceForDivisional(record) === "colaborativa" ? record.valor_final_aplicado : null);
  }, [sourceForDivisional]);

  const appliedMonthValueForDivisional = useCallback((
    record: AjusteDivisional | undefined,
    edit?: DivisionalMonthEdit
  ) => {
    if (!record) return 0;
    const source = edit?.source ?? sourceForDivisional(record);
    if (source === "colaborativa" && edit?.value !== undefined) {
      return Number(parseNumber(edit.value) ?? 0);
    }
    return Number(sourceValueForDivisional(record, source) ?? 0);
  }, [sourceForDivisional, sourceValueForDivisional]);

  const formatEditableValue = useCallback((value: number | null | undefined) => {
    if (value === null || value === undefined || Number.isNaN(value)) return "";
    return new Intl.NumberFormat("pt-BR", {
      maximumFractionDigits: 0,
    }).format(value);
  }, []);

  const pivotDivisionalAdjustments = useCallback((records: AjusteDivisional[]): DivisionalRowPivoted[] => {
    const groups: Record<string, DivisionalRowPivoted> = {};

    records.forEach((record) => {
      const key = [
        record.tipo_indicador,
        record.tipo_medida,
        record.canal,
        record.divisional,
        record.codigo_sku,
        record.ano,
      ].join("|");

      if (!groups[key]) {
        groups[key] = {
          key,
          tipo_indicador: record.tipo_indicador,
          tipo_medida: record.tipo_medida,
          canal: record.canal,
          divisional: record.divisional,
          material: record.material,
          codigo_sku: record.codigo_sku,
          descricao: record.descricao,
          ano: record.ano,
          total: 0,
          media: 0,
          originalRecords: {},
        };
      }

      groups[key].originalRecords[record.mes] = record;
    });

    return Object.values(groups).map((row) => {
      const total = MESES.reduce((acc, month) => {
        return acc + appliedMonthValueForDivisional(row.originalRecords[month.month]);
      }, 0);

      return {
        ...row,
        total,
        media: total / 12,
      };
    });
  }, [appliedMonthValueForDivisional]);

  // Pivot flat network records to rows
  const pivotRedeAdjustments = useCallback((records: AjusteRede[]): RedeRowPivoted[] => {
    const groups: Record<string, RedeRowPivoted> = {};

    records.forEach((rec) => {
      const key = `${rec.rede}-${rec.codigo_sku}-${rec.tipo_medida}`;
      if (!groups[key]) {
        groups[key] = {
          key,
          rede: rec.rede,
          codigo_sku: rec.codigo_sku,
          tipo_medida: rec.tipo_medida,
          ano: rec.ano,
          mai: null,
          jun: null,
          ytg: 0,
          originalRecords: {},
        };
      }

      groups[key].originalRecords[rec.mes] = rec;

      if (rec.mes === 5) {
        groups[key].mai = rec.valor;
      } else if (rec.mes === 6) {
        groups[key].jun = rec.valor;
      } else if (rec.mes >= 7) {
        groups[key].ytg += rec.valor ?? 0;
      }
    });

    return Object.values(groups);
  }, []);

  const loadPanelMatrixData = useCallback(async (cenarioId: string) => {
    const matriz = await getPainelMatriz(cenarioId, {
      ano: filterYear,
      canal: filterCanal,
      divisional: filterDivisional,
      rede: filterRede,
      marca: filterMarca,
      material: filterMaterial,
      sku: filterSku,
      medida: filterPanelMetric,
      unidade: filterPanelUnit,
    });
    setPainelMatriz(matriz);
  }, [
    filterYear,
    filterPanelMetric,
    filterPanelUnit,
    filterCanal,
    filterDivisional,
    filterRede,
    filterMarca,
    filterMaterial,
    filterSku,
  ]);

  const loadAdjustmentData = useCallback(async (cenarioId: string) => {
    const [divs, redes] = await Promise.all([
      getAjustesDivisionais(cenarioId, 100000, 0),
      getAjustesRedes(cenarioId, 95000, 0),
    ]);
    setDivisionalMatrixRows(pivotDivisionalAdjustments(divs));
    setRedeRows(pivotRedeAdjustments(redes));
  }, [
    pivotDivisionalAdjustments,
    pivotRedeAdjustments,
  ]);

  // Initial load
  useEffect(() => {
    async function init() {
      try {
        const [cenarioAtual, produtosList, marcasList, cicloAtual] = await Promise.all([
          getCenarioAtual(),
          getProdutos(),
          getMarcas(),
          getColaboracaoCicloAtual(filterYear),
        ]);
        setProdutos(produtosList);
        setMarcas(marcasList);
        setCenarioId(cenarioAtual.id);
        setActiveCycle(cicloAtual);
        if (cicloAtual?.skus_liberados_configurados) {
          const skus = await getColaboracaoSkusLiberados(cicloAtual.id);
          setReleasedSkuCodes(new Set(skus.filter((sku) => sku.ativo).map((sku) => sku.codigo_sku)));
        } else {
          setReleasedSkuCodes(null);
        }
      } catch (err) {
        console.error(err);
        setError("Erro ao carregar os dados iniciais da base.");
        setLoading(false);
      }
    }
    init();
  }, [filterYear]);

  useEffect(() => {
    if (!cenarioId) return;
    setLoading(true);
    setError(null);
    loadAdjustmentData(cenarioId)
      .catch((err) => {
        console.error(err);
        setError("Erro ao carregar os ajustes. Verifique se o backend está ativo.");
      })
      .finally(() => setLoading(false));
  }, [cenarioId, loadAdjustmentData]);

  useEffect(() => {
    if (!cenarioId) return;
    loadPanelMatrixData(cenarioId).catch((err) => {
      console.error(err);
      setError("Erro ao carregar o painel. Verifique se o backend está ativo.");
    });
  }, [cenarioId, loadPanelMatrixData]);

  useEffect(() => {
    if (!cenarioId || panelDivisionals.length === 0) {
      setPanelDivisionalMatrices({});
      return;
    }

    let cancelled = false;
    async function loadPanelDivisionals() {
      try {
        const entries = await Promise.all(
          panelDivisionals.map(async (divisional) => {
            const matriz = await getPainelMatriz(cenarioId, {
              ano: filterYear,
              canal: filterCanal,
              divisional,
              rede: filterRede,
              marca: filterMarca,
              material: filterMaterial,
              sku: filterSku,
              medida: filterPanelMetric,
              unidade: filterPanelUnit,
            });
            return [divisional, matriz] as const;
          })
        );
        if (!cancelled) {
          setPanelDivisionalMatrices(Object.fromEntries(entries));
        }
      } catch (err) {
        console.error(err);
        if (!cancelled) {
          setError("Erro ao carregar painéis por divisional.");
        }
      }
    }

    loadPanelDivisionals();
    return () => {
      cancelled = true;
    };
  }, [
    cenarioId,
    panelDivisionals,
    filterYear,
    filterPanelMetric,
    filterPanelUnit,
    filterCanal,
    filterRede,
    filterMarca,
    filterMaterial,
    filterSku,
  ]);

  // Divisional matrix edit handlers
  const handleDivisionalSourceChange = useCallback((
    rowKey: string,
    month: number,
    source: DivisionalValueSource
  ) => {
    setEditedDivisionals((prev) => ({
      ...prev,
      [rowKey]: {
        months: {
          ...(prev[rowKey]?.months ?? {}),
          [month]: {
            source,
            ...(prev[rowKey]?.months[month]?.value !== undefined
              ? { value: prev[rowKey].months[month].value }
              : {}),
          },
        },
      },
    }));
  }, []);

  const handleDivisionalSourceMenuToggle = useCallback((rowKey: string, month: number) => {
    if (isBlocked || actionLoading) return;
    setOpenDivisionalSourceCell((current) =>
      current?.rowKey === rowKey && current.month === month ? null : { rowKey, month }
    );
  }, [actionLoading, isBlocked]);

  const handleDivisionalSourceMenuClose = useCallback(() => {
    setOpenDivisionalSourceCell(null);
  }, []);

  const handleDivisionalHistoryRequest = useCallback(async (row: DivisionalRowPivoted, month: number) => {
    if (!cenarioId) return;
    const key = makeDivisionalHistoryKey(row, month);
    if (divisionalHistoryCacheRef.current[key] || divisionalHistoryLoadingRef.current[key]) return;

    setDivisionalHistoryLoading((current) => ({ ...current, [key]: true }));
    try {
      const history = await getCollaborationCellHistory(cenarioId, {
        canal: row.canal,
        divisional: row.divisional,
        codigo_sku: row.codigo_sku,
        ano: row.ano,
        mes: month,
      });
      setDivisionalHistoryCache((current) => ({ ...current, [key]: history }));
    } catch {
      setDivisionalHistoryCache((current) => ({
        ...current,
        [key]: {
          cenario_id: cenarioId,
          canal: row.canal,
          divisional: row.divisional,
          codigo_sku: row.codigo_sku,
          ano: row.ano,
          mes: month,
          entries: [],
        },
      }));
    } finally {
      setDivisionalHistoryLoading((current) => ({ ...current, [key]: false }));
    }
  }, [cenarioId]);

  const handleDivisionalHistoryToggle = useCallback((
    row: DivisionalRowPivoted,
    month: number,
    rect: DOMRect
  ) => {
    const key = makeDivisionalHistoryKey(row, month);
    const tooltipWidth = 320;
    const left = Math.min(
      window.innerWidth - tooltipWidth - 12,
      Math.max(12, rect.left + rect.width / 2 - tooltipWidth / 2)
    );
    const top = rect.bottom + 10 > window.innerHeight - 280
      ? Math.max(12, rect.top - 290)
      : rect.bottom + 10;
    setActiveDivisionalHistory((current) => (current?.key === key ? null : { key, left, top }));
  }, []);

  const handleDivisionalHistoryClose = useCallback(() => {
    setActiveDivisionalHistory(null);
  }, []);

  const handleDivisionalMonthChange = useCallback((rowKey: string, month: number, value: string) => {
    const parsed = parseNumber(value);
    const formattedValue = value.trim() === ""
      ? ""
      : parsed === null
        ? value
        : formatEditableValue(parsed);

    setEditedDivisionals((prev) => ({
      ...prev,
      [rowKey]: {
        months: {
          ...(prev[rowKey]?.months ?? {}),
          [month]: {
            source: "colaborativa",
            value: formattedValue,
          },
        },
      },
    }));
  }, [formatEditableValue]);

  const handlePanelDivisionalToggle = (divisional: string, checked: boolean) => {
    setPanelDivisionals((prev) => {
      if (checked) {
        return prev.includes(divisional) ? prev : [...prev, divisional].sort();
      }
      return prev.filter((item) => item !== divisional);
    });
  };

  const handleIndicatorToggle = (indicator: OptionalIndicator, checked: boolean) => {
    setSelectedIndicators((prev) => {
      if (checked) {
        return prev.includes(indicator) ? prev : [...prev, indicator];
      }
      return prev.filter((item) => item !== indicator);
    });
  };

  // Save changes and run recalculation
  const handleSalvar = async () => {
    if (!cenarioId) return;
    setActionLoading(true);
    setError(null);

    try {
      // 1. Prepare and save Divisional edits in normalized monthly rows.
      const divisionalPayload: Record<string, unknown>[] = [];
      Object.entries(editedDivisionals).forEach(([rowKey, edit]) => {
        const row = divisionalMatrixRows.find((item) => item.key === rowKey);
        if (!row) throw new Error("Registro divisional original não encontrado.");

        Object.entries(edit.months).forEach(([monthKey, monthEdit]) => {
          const month = Number(monthKey);
          if (month < firstEditableMonth) return;
          const original = row.originalRecords[month] ?? Object.values(row.originalRecords)[0];
          if (!original) return;
          const rawValue = monthEdit.value;
          const parsedValue = rawValue !== undefined ? parseNumber(rawValue) : null;
          const isCollaborativeSource = monthEdit.source === "colaborativa";
          const isBudgetSource = monthEdit.source === "orcamento";

          divisionalPayload.push({
            tipo_indicador: row.tipo_indicador,
            tipo_medida: row.tipo_medida,
            canal: row.canal,
            divisional: row.divisional,
            material: row.material,
            codigo_sku: row.codigo_sku,
            descricao: row.descricao,
            ano: row.ano,
            mes: month,
            valor_contribuicao_comercial: isCollaborativeSource && rawValue !== undefined
              ? parsedValue
              : original.valor_contribuicao_comercial,
            valor_orcamento: original.valor_orcamento,
            observacao: isBudgetSource ? "Orçamento" : "",
            considerar_novo_valor: monthEdit.source !== "im",
            valor_base: monthEdit.source === "im"
              ? (original.valor_im ?? original.valor_base)
              : original.valor_base,
            usuario_alteracao: USUARIO_PADRAO,
          });
        });
      });

      if (divisionalPayload.length > 0) {
        await salvarAjustesDivisionais(cenarioId, divisionalPayload, USUARIO_PADRAO);
      }

      // 2. Reload the persisted rows and matrix. Full recalculation remains available in the recalc action.
      await Promise.all([
        loadAdjustmentData(cenarioId),
        loadPanelMatrixData(cenarioId),
      ]);
      setEditedDivisionals({});
      setOpenDivisionalSourceCell(null);
      setDivisionalHistoryCache({});
      setDivisionalHistoryLoading({});
      setActiveDivisionalHistory(null);
      alert("Ajustes salvos e painel atualizado com sucesso!");
    } catch (err) {
      console.error(err);
      setError("Erro ao salvar ajustes ou recalcular: " + (err instanceof Error ? err.message : String(err)));
    } finally {
      setActionLoading(false);
    }
  };

  // Trigger recalculation manual action
  const handleRecalcular = async () => {
    if (!cenarioId) return;
    setActionLoading(true);
      setError(null);
    try {
      await calcularCenario(cenarioId);
      await Promise.all([
        loadAdjustmentData(cenarioId),
        loadPanelMatrixData(cenarioId),
      ]);
      alert("Recálculo executado com sucesso!");
    } catch (err) {
      console.error(err);
      setError("Erro ao recalcular: " + (err instanceof Error ? err.message : String(err)));
    } finally {
      setActionLoading(false);
    }
  };

  // Local filtering helper lists
  const uniqueCanais = useMemo(
    () => Array.from(new Set(divisionalMatrixRows.map((r) => r.canal))).filter(Boolean).sort(),
    [divisionalMatrixRows]
  );
  const uniqueDivisionais = useMemo(
    () => Array.from(new Set(divisionalMatrixRows.map((r) => r.divisional))).filter(Boolean).sort(),
    [divisionalMatrixRows]
  );
  const uniqueRedes = useMemo(
    () => Array.from(new Set(redeRows.map((r) => r.rede))).filter(Boolean).sort(),
    [redeRows]
  );
  const productFilterOptions = useMemo<ProductFilterOption[]>(() => {
    const bySku = new Map<string, ProductFilterOption>();

    produtos.forEach((produto) => {
      if (!produto.codigo_sku) return;
      bySku.set(produto.codigo_sku, {
        codigo_sku: produto.codigo_sku,
        material: produto.material,
        marca: produto.marca,
      });
    });

    divisionalMatrixRows.forEach((row) => {
      if (!row.codigo_sku) return;
      const current = bySku.get(row.codigo_sku);
      bySku.set(row.codigo_sku, {
        codigo_sku: row.codigo_sku,
        material: current?.material ?? row.material ?? row.descricao,
        marca: current?.marca ?? null,
      });
    });

    redeRows.forEach((row) => {
      if (!row.codigo_sku || bySku.has(row.codigo_sku)) return;
      bySku.set(row.codigo_sku, {
        codigo_sku: row.codigo_sku,
        material: null,
        marca: null,
      });
    });

    return Array.from(bySku.values());
  }, [produtos, divisionalMatrixRows, redeRows]);
  const produtoBySku = useMemo(
    () => new Map(productFilterOptions.map((produto) => [produto.codigo_sku, produto])),
    [productFilterOptions]
  );
  const uniqueMarcas = useMemo(() => {
    const names = new Set<string>();
    if (!filterMaterial && !filterSku) {
      marcas.forEach((marca) => {
        if (marca.nome) names.add(marca.nome);
      });
    }
    productFilterOptions.forEach((produto) => {
      if (filterMaterial && produto.material !== filterMaterial) return;
      if (filterSku && produto.codigo_sku !== filterSku) return;
      if (produto.marca) names.add(produto.marca);
    });
    return Array.from(names).sort();
  }, [marcas, productFilterOptions, filterMaterial, filterSku]);
  const uniqueMateriais = useMemo(() => {
    const names = new Set<string>();
    productFilterOptions.forEach((produto) => {
      if (filterMarca && produto.marca !== filterMarca) return;
      if (filterSku && produto.codigo_sku !== filterSku) return;
      if (produto.material) names.add(produto.material);
    });
    return Array.from(names).sort();
  }, [productFilterOptions, filterMarca, filterSku]);
  const uniqueSkus = useMemo(
    () => Array.from(
      new Set(
        productFilterOptions
          .filter((produto) => {
            if (filterMarca && produto.marca !== filterMarca) return false;
            if (filterMaterial && produto.material !== filterMaterial) return false;
            return true;
          })
          .map((produto) => produto.codigo_sku)
      )
    ).filter(Boolean).sort(),
    [productFilterOptions, filterMarca, filterMaterial]
  );

  const handleMarcaFilterChange = useCallback((nextMarca: string) => {
    setFilterMarca(nextMarca);
    if (!nextMarca) return;

    setFilterMaterial((currentMaterial) => {
      if (!currentMaterial) return currentMaterial;
      const isCompatible = productFilterOptions.some(
        (produto) => produto.material === currentMaterial && produto.marca === nextMarca
      );
      return isCompatible ? currentMaterial : "";
    });

    setFilterSku((currentSku) => {
      if (!currentSku) return currentSku;
      return produtoBySku.get(currentSku)?.marca === nextMarca ? currentSku : "";
    });
  }, [productFilterOptions, produtoBySku]);

  const handleMaterialFilterChange = useCallback((nextMaterial: string) => {
    setFilterMaterial(nextMaterial);
    if (!nextMaterial) return;

    const candidates = productFilterOptions.filter((produto) => produto.material === nextMaterial);
    const currentMarcaIsCompatible = candidates.some((produto) => produto.marca === filterMarca);
    const candidateMarcas = Array.from(
      new Set(candidates.map((produto) => produto.marca).filter(Boolean))
    );
    const nextMarca = currentMarcaIsCompatible
      ? filterMarca
      : candidateMarcas.length === 1
        ? candidateMarcas[0] ?? ""
        : "";

    if (nextMarca) {
      setFilterMarca(nextMarca);
    } else if (filterMarca && !currentMarcaIsCompatible) {
      setFilterMarca("");
    }

    const compatibleCandidates = candidates.filter(
      (produto) => !nextMarca || produto.marca === nextMarca
    );
    const candidateSkus = Array.from(
      new Set(compatibleCandidates.map((produto) => produto.codigo_sku).filter(Boolean))
    );

    setFilterSku((currentSku) => {
      if (currentSku && compatibleCandidates.some((produto) => produto.codigo_sku === currentSku)) {
        return currentSku;
      }
      return candidateSkus.length === 1 ? candidateSkus[0] : "";
    });
  }, [filterMarca, productFilterOptions]);

  const handleSkuFilterChange = useCallback((nextSku: string) => {
    setFilterSku(nextSku);
    if (!nextSku) return;

    const produto = produtoBySku.get(nextSku);
    if (produto?.marca) {
      setFilterMarca(produto.marca);
    }
    if (produto?.material) {
      setFilterMaterial(produto.material);
    }
  }, [produtoBySku]);

  // In-memory filtered data lists
  const panelFilteredDivisionalRows = useMemo(() => divisionalMatrixRows.filter((row) => {
    if (row.tipo_indicador !== filterPanelMetric) return false;
    if (row.tipo_medida !== "qtde") return false;
    if (releasedSkuCodes !== null && !releasedSkuCodes.has(row.codigo_sku)) return false;
    if (filterCanal && row.canal !== filterCanal) return false;
    if (filterDivisional && row.divisional !== filterDivisional) return false;
    if (filterMarca && produtoBySku.get(row.codigo_sku)?.marca !== filterMarca) return false;
    const canonicalMaterial = produtoBySku.get(row.codigo_sku)?.material;
    if (filterMaterial && (canonicalMaterial ?? row.material ?? row.descricao) !== filterMaterial) return false;
    if (filterSku && row.codigo_sku !== filterSku) return false;
    return true;
  }), [
    divisionalMatrixRows,
    filterPanelMetric,
    filterCanal,
    filterDivisional,
    filterMarca,
    filterMaterial,
    filterSku,
    produtoBySku,
    releasedSkuCodes,
  ]);

  const filteredDivisionalMatrixRows = useMemo(() => {
    const wildcard = normalizeText(debouncedDivisionalWildcardFilter.trim());
    if (!wildcard) return panelFilteredDivisionalRows;

    return panelFilteredDivisionalRows.filter((row) => {
      const edit = editedDivisionals[row.key];
      const monthValues = MESES.map(({ label, month }) => {
        const monthEdit = month >= firstEditableMonth ? edit?.months[month] : undefined;
        const source = monthEdit?.source ?? sourceForDivisional(row.originalRecords[month]);
        const value = appliedMonthValueForDivisional(
          row.originalRecords[month],
          monthEdit
        );
        const sourceLabel = source === "colaborativa"
          ? "Colaborativa"
          : source === "orcamento"
            ? "Orçamento"
            : "IM";
        return `${label} ${formatEditableValue(value)} ${sourceLabel}`;
      });
      const searchable = [
        `Mai.${row.ano}`,
        row.tipo_indicador,
        row.tipo_medida === "qtde" ? "Qtde" : row.tipo_medida,
        String(row.ano),
        row.descricao,
        row.canal,
        row.divisional,
        produtoBySku.get(row.codigo_sku)?.marca,
        row.material,
        row.codigo_sku,
        `${row.canal}${row.divisional}${row.codigo_sku}`,
        ...monthValues,
      ].join(" ");

      return normalizeText(searchable).includes(wildcard);
    });
  }, [
    appliedMonthValueForDivisional,
    debouncedDivisionalWildcardFilter,
    editedDivisionals,
    formatEditableValue,
    firstEditableMonth,
    panelFilteredDivisionalRows,
    produtoBySku,
    sourceForDivisional,
  ]);

  const applyPanelEdits = useCallback((
    matrix: PainelMatrizData | null,
    sourceRows: DivisionalRowPivoted[]
  ) => {
    if (!matrix) return null;
    if (filterPanelUnit !== "qtde") return matrix;
    const totalByMonth = (withEdits: boolean) => {
      const totals: Record<number, number> = {};
      MESES.forEach(({ month }) => {
        totals[month] = sourceRows.reduce((acc, row) => {
          const record = row.originalRecords[month];
          const monthEdit = withEdits && month >= firstEditableMonth
            ? editedDivisionals[row.key]?.months[month]
            : undefined;
          return acc + appliedMonthValueForDivisional(record, monthEdit);
        }, 0);
      });
      return totals;
    };

    const originalTotals = totalByMonth(false);
    const editedTotals = totalByMonth(true);
    const deltas = MESES.reduce<Record<string, number>>((acc, { key, month }) => {
      acc[key] = editedTotals[month] - originalTotals[month];
      return acc;
    }, {});

    if (Object.values(deltas).every((delta) => Math.abs(delta) < 0.0001)) {
      return matrix;
    }

    const rebuildValueCells = (row: PainelMatrizData["value_rows"][number]) => {
      const cells = { ...row.cells };
      const monthValues: Record<string, number> = {};
      MESES.forEach(({ key }) => {
        const source = row.cells[key] ?? {
          raw_value: null,
          formatted_value: "-",
          kind: "quantity" as const,
          trend: null,
          css_class: "",
        };
        const raw = Number(source?.raw_value ?? 0) + (deltas[key] ?? 0);
        monthValues[key] = raw;
        cells[key] = {
          ...source,
          raw_value: raw,
          formatted_value: formatMatrixNumber(raw, source?.kind ?? "quantity"),
        };
      });

      const total = MESES.reduce((acc, { key }) => acc + monthValues[key], 0);
      const summaries: Record<string, number> = {
        total,
        media: total / 12,
        ytd: MESES.filter(({ month }) => month <= mesCorte).reduce((acc, { key }) => acc + monthValues[key], 0),
        ytg: MESES.filter(({ month }) => month > mesCorte).reduce((acc, { key }) => acc + monthValues[key], 0),
        tri_1: monthValues.jan + monthValues.fev + monthValues.mar,
        tri_2: monthValues.abr + monthValues.mai + monthValues.jun,
        tri_3: monthValues.jul + monthValues.ago + monthValues.set,
        tri_4: monthValues.out + monthValues.nov + monthValues.dez,
      };

      SUMMARY_KEYS.forEach((key) => {
        const source = row.cells[key] ?? {
          raw_value: null,
          formatted_value: "-",
          kind: "quantity" as const,
          trend: null,
          css_class: "",
        };
        const raw = summaries[key];
        cells[key] = {
          ...source,
          raw_value: raw,
          formatted_value: formatMatrixNumber(raw, source?.kind ?? "quantity"),
          css_class: cellClassFor(key),
        };
      });

      return { ...row, cells };
    };

    const valueRows = matrix.value_rows.map((row) =>
      VALUE_UPDATE_ROWS.has(row.label) ? rebuildValueCells(row) : row
    );
    const realFctRow = valueRows.find((row) => row.label === "Real.+FCT");
    const previousYearRow = valueRows.find((row) => row.label === "2025");

    const variationRows = matrix.variation_rows.map((row) => {
      if (row.label !== "Real.+FCT" || !realFctRow || !previousYearRow) return row;
      const cells = { ...row.cells };
      [...MESES.map(({ key }) => key), ...SUMMARY_KEYS].forEach((key) => {
        const current = realFctRow.cells[key]?.raw_value ?? null;
        const base = previousYearRow.cells[key]?.raw_value ?? null;
        const variation = current === null || base === null || !base ? null : current / base - 1;
        const source = row.cells[key] ?? {
          raw_value: null,
          formatted_value: "-",
          kind: "percent" as const,
          trend: null,
          css_class: "",
        };
        cells[key] = {
          ...source,
          raw_value: variation,
          formatted_value: formatMatrixNumber(variation, "percent"),
          trend: trendFor(variation),
          css_class: variationClassFor(variation, key),
        };
      });
      return { ...row, cells };
    });

    return {
      ...matrix,
      value_rows: valueRows,
      variation_rows: variationRows,
    };
  }, [editedDivisionals, appliedMonthValueForDivisional, firstEditableMonth, mesCorte, filterPanelUnit]);

  const dynamicPainelMatriz = useMemo(
    () => applyPanelEdits(painelMatriz, panelFilteredDivisionalRows),
    [applyPanelEdits, painelMatriz, panelFilteredDivisionalRows]
  );
  const generalPainelMatriz = dynamicPainelMatriz ?? painelMatriz;
  const selectedMetricLabel = PANEL_METRIC_OPTIONS.find(
    (option) => option.value === filterPanelMetric
  )?.label ?? "Sell-in";
  const selectedUnitLabel = PANEL_UNIT_OPTIONS.find(
    (option) => option.value === filterPanelUnit
  )?.label ?? "Unidades";

  const dynamicPanelDivisionalMatrices = useMemo(() => {
    return panelDivisionals
      .map((divisional) => {
        const matrix = panelDivisionalMatrices[divisional] ?? null;
        const rows = divisionalMatrixRows.filter((row) => {
          if (row.tipo_indicador !== filterPanelMetric) return false;
          if (row.tipo_medida !== "qtde") return false;
          if (row.divisional !== divisional) return false;
          if (releasedSkuCodes !== null && !releasedSkuCodes.has(row.codigo_sku)) return false;
          if (filterCanal && row.canal !== filterCanal) return false;
          if (filterMarca && produtoBySku.get(row.codigo_sku)?.marca !== filterMarca) return false;
          const canonicalMaterial = produtoBySku.get(row.codigo_sku)?.material;
          if (filterMaterial && (canonicalMaterial ?? row.material ?? row.descricao) !== filterMaterial) return false;
          if (filterSku && row.codigo_sku !== filterSku) return false;
          return true;
        });
        return {
          divisional,
          matrix: applyPanelEdits(matrix, rows),
        };
      })
      .filter((item) => item.matrix !== null);
  }, [
    panelDivisionals,
    panelDivisionalMatrices,
    divisionalMatrixRows,
    filterPanelMetric,
    filterCanal,
    filterMarca,
    filterMaterial,
    filterSku,
    produtoBySku,
    releasedSkuCodes,
    applyPanelEdits,
  ]);

  return (
    <main className="shell">
      <section className="workspace">
        {error && (
          <div className="errorBanner">
            <AlertCircle size={20} />
            <span>{error}</span>
          </div>
        )}

        <header className="topbar">
          <div className="topbarIdentity">
            <div className="brandMark" aria-hidden>H</div>
            <div>
              <p className="eyebrow">Consenso Demanda</p>
              <h1>{validationMode ? "Validação" : "Planejamento Comercial"}</h1>
            </div>
          </div>
          <div className="actions">
            <Link className="secondaryLinkButton" href={validationMode ? "/" : "/validacao"}>
              {validationMode ? "Planejamento" : "Validação"}
            </Link>

            <Link className="secondaryLinkButton" href="/colaboracao/divisionais">
              Colaboração Divisionais
            </Link>

            <Link className="secondaryLinkButton" href="/colaboracao/ciclos">
              Ciclos
            </Link>
            
            <button
              className="iconButton"
              title="Recalcular"
              aria-label="Recalcular"
              onClick={handleRecalcular}
              disabled={isBlocked || actionLoading}
            >
              <RefreshCcw size={18} aria-hidden />
            </button>
            
            <button
              className="primaryButton"
              onClick={handleSalvar}
              disabled={isBlocked || actionLoading}
            >
              <Save size={18} aria-hidden />
              Salvar
            </button>
          </div>
        </header>

        <section className="filterBand" aria-label="Filtros">
          <div className="filterTitle">
            <Filter size={18} aria-hidden />
            Filtros
          </div>

          <label className="selectField">
            <span>Métrica</span>
            <select
              value={filterPanelMetric}
              onChange={(e) => setFilterPanelMetric(e.target.value as PanelMetric)}
            >
              {PANEL_METRIC_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>

          <label className="selectField">
            <span>Exibição</span>
            <select
              value={filterPanelUnit}
              onChange={(e) => setFilterPanelUnit(e.target.value as PanelUnit)}
            >
              {PANEL_UNIT_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          
          <label className="selectField">
            <span>Canal</span>
            <select value={filterCanal} onChange={(e) => setFilterCanal(e.target.value)}>
              <option value="">Todos</option>
              {uniqueCanais.map((canal) => (
                <option key={canal} value={canal}>
                  {canal}
                </option>
              ))}
            </select>
          </label>

          <label className="selectField">
            <span>Divisional</span>
            <select
              value={filterDivisional}
              onChange={(e) => setFilterDivisional(e.target.value)}
            >
              <option value="">Todos</option>
              {uniqueDivisionais.map((div) => (
                <option key={div} value={div}>
                  {div}
                </option>
              ))}
            </select>
          </label>

          <label className="selectField">
            <span>Rede</span>
            <select value={filterRede} onChange={(e) => setFilterRede(e.target.value)}>
              <option value="">Todos</option>
              {uniqueRedes.map((rede) => (
                <option key={rede} value={rede}>
                  {rede}
                </option>
              ))}
            </select>
          </label>

          <label className="selectField">
            <span>Marca</span>
            <select value={filterMarca} onChange={(e) => handleMarcaFilterChange(e.target.value)}>
              <option value="">Todas</option>
              {uniqueMarcas.map((marca) => (
                <option key={marca} value={marca}>
                  {marca}
                </option>
              ))}
            </select>
          </label>

          <label className="selectField">
            <span>Material</span>
            <select value={filterMaterial} onChange={(e) => handleMaterialFilterChange(e.target.value)}>
              <option value="">Todos</option>
              {uniqueMateriais.map((material) => (
                <option key={material} value={material}>
                  {material}
                </option>
              ))}
            </select>
          </label>

          <label className="selectField">
            <span>SKU</span>
            <select value={filterSku} onChange={(e) => handleSkuFilterChange(e.target.value)}>
              <option value="">Todos</option>
              {uniqueSkus.map((sku) => (
                <option key={sku} value={sku}>
                  {sku}
                </option>
              ))}
            </select>
          </label>
        </section>

        <section className="matrixSelectorBand" aria-label="Tabelas do Painel por Divisional">
          <div className="matrixSelectorHeader">
            <h2>Tabelas do Painel por Divisional</h2>
            {panelDivisionals.length > 0 && (
              <button
                type="button"
                className="secondaryButton compactButton"
                onClick={() => setPanelDivisionals([])}
              >
                Limpar
              </button>
            )}
          </div>
          <div className="checkboxGrid">
            {uniqueDivisionais.map((divisional) => (
              <label key={divisional} className="checkboxPill">
                <input
                  type="checkbox"
                  checked={panelDivisionals.includes(divisional)}
                  onChange={(event) => handlePanelDivisionalToggle(divisional, event.target.checked)}
                />
                <span>{divisional}</span>
              </label>
            ))}
          </div>
        </section>

        <section className="matrixSelectorBand" aria-label="Indicadores">
          <div className="matrixSelectorHeader">
            <h2>Indicadores</h2>
            {selectedIndicators.length > 0 && (
              <button
                type="button"
                className="secondaryButton compactButton"
                onClick={() => setSelectedIndicators([])}
              >
                Limpar
              </button>
            )}
          </div>
          <div className="checkboxGrid">
            {INDICADORES_OPCIONAIS.map((indicator) => (
              <label key={indicator} className="checkboxPill">
                <input
                  type="checkbox"
                  checked={selectedIndicators.includes(indicator)}
                  onChange={(event) => handleIndicatorToggle(indicator, event.target.checked)}
                />
                <span>{indicator}</span>
              </label>
            ))}
          </div>
        </section>

        {loading ? (
          <div style={{ textAlign: "center", padding: "60px", color: "var(--muted)", fontSize: "16px" }}>
            <RefreshCcw className="animate-spin" size={24} style={{ display: "inline-block", marginRight: "10px" }} />
            <span>Carregando dados...</span>
          </div>
        ) : (
          <>
            <section className="panelMatrixStack" aria-label="Painéis">
              <PainelExcelMatrix
                data={generalPainelMatriz}
                title={`Painel Geral - ${selectedMetricLabel} - ${selectedUnitLabel}`}
                showFullValues={validationMode}
              />
              {panelDivisionals.length > 0 && (
                <>
                {dynamicPanelDivisionalMatrices.length === 0 && (
                  <div className="emptyState">Carregando painéis por divisional...</div>
                )}
                {dynamicPanelDivisionalMatrices.map(({ divisional, matrix }) => (
                  <PainelExcelMatrix
                    key={divisional}
                    data={matrix}
                    title={`Painel - ${divisional} - ${selectedMetricLabel} - ${selectedUnitLabel}`}
                  />
                ))}
                </>
              )}
            </section>

            {selectedIndicators.length > 0 && (
              <section className="optionalIndicatorStack" aria-label="Tabelas de indicadores">
                {selectedIndicators.map((indicator) => (
                  <OptionalIndicatorTable key={indicator} indicator={indicator} />
                ))}
              </section>
            )}

            <section id="divisionais" className="dataSection" aria-label="Colaborativa Divisionais">
              <div className="sectionHeader">
                <h2>Colaborativa Divisionais</h2>
                <span className="sectionHint">
                  De {MESES[firstEditableMonth - 1]?.label ?? "-"} a Dez, selecione Colaborativa, Orçamento ou IM em cada célula.
                </span>
              </div>
              <label className="tableSearchField">
                <span>Filtro coringa</span>
                <div className="searchInputWrap">
                  <Search size={16} aria-hidden />
                  <input
                    type="search"
                    value={divisionalWildcardFilter}
                    onChange={(event) => setDivisionalWildcardFilter(event.target.value)}
                    placeholder="Buscar"
                  />
                </div>
              </label>
              <div className="tableWrap collaborativeWrap">
                <table className="collaborativeMatrix">
                  <thead>
                    <tr>
                      <th>Código</th>
                      <th>Material</th>
                      <th>Canal</th>
                      <th>Divisional</th>
                      {MESES.map((month) => (
                        <th key={month.key}>{month.label}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {filteredDivisionalMatrixRows.map((row) => (
                      <DivisionalMatrixRow
                        key={row.key}
                        row={row}
                        edit={editedDivisionals[row.key]}
                        isBlocked={isBlocked}
                        actionLoading={actionLoading}
                        sourceForDivisional={sourceForDivisional}
                        sourceValueForDivisional={sourceValueForDivisional}
                        formatEditableValue={formatEditableValue}
                        onMonthChange={handleDivisionalMonthChange}
                        onSourceChange={handleDivisionalSourceChange}
                        openSourceCell={openDivisionalSourceCell}
                        onSourceMenuToggle={handleDivisionalSourceMenuToggle}
                        onSourceMenuClose={handleDivisionalSourceMenuClose}
                        historyCache={divisionalHistoryCache}
                        historyLoading={divisionalHistoryLoading}
                        onCellHistoryRequest={handleDivisionalHistoryRequest}
                        activeHistoryKey={activeDivisionalHistory?.key ?? null}
                        onCellHistoryToggle={handleDivisionalHistoryToggle}
                        firstEditableMonth={firstEditableMonth}
                      />
                    ))}
                    {filteredDivisionalMatrixRows.length === 0 && (
                      <tr>
                        <td colSpan={16} style={{ textAlign: "center", color: "var(--muted)", padding: "20px" }}>
                          Nenhum registro divisional encontrado para os filtros selecionados.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>

            {activeDivisionalHistory && (
              <CellHistoryTooltip
                className="fixedCellHistoryTooltip"
                history={divisionalHistoryCache[activeDivisionalHistory.key]}
                loading={Boolean(divisionalHistoryLoading[activeDivisionalHistory.key])}
                onClose={handleDivisionalHistoryClose}
                style={{
                  left: activeDivisionalHistory.left,
                  top: activeDivisionalHistory.top,
                }}
              />
            )}

          </>
        )}
      </section>
    </main>
  );
}

export default function Home() {
  return <PlanningScreen />;
}

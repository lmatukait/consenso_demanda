import { ScenarioStatus } from "@/types/dashboard";

const getApiBaseUrl = () => {
  if (process.env.NEXT_PUBLIC_API_BASE_URL) {
    return process.env.NEXT_PUBLIC_API_BASE_URL;
  }
  if (typeof window !== "undefined") {
    const protocol = window.location.protocol;
    const hostname = window.location.hostname;
    return `${protocol}//${hostname}:8002/api`;
  }
  return "http://127.0.0.1:8002/api";
};

const API_BASE_URL = getApiBaseUrl();

export interface Cenario {
  id: string;
  nome: string;
  descricao: string | null;
  status: ScenarioStatus;
  criado_por: string | null;
  criado_em: string;
  atualizado_em: string | null;
  cenario_base_id: string | null;
  bloqueado: boolean;
}

export interface DashboardKpi {
  nome: string;
  valor: number | null;
  variacao_vs_base: number | null;
}

export interface DashboardSerieMensal {
  ano: number;
  mes: number;
  sellin_rs?: number;
  sellin_qtde?: number;
  sellout_rs?: number;
  sellout_qtde?: number;
  estoque_qtde?: number;
  positivacao_qtde?: number;
  giro_indice?: number;
  dias_estoque_dias?: number;
}

export interface DashboardData {
  cenario_id: string;
  kpis: DashboardKpi[];
  serie_mensal: DashboardSerieMensal[];
  rankings: {
    rede: Record<string, unknown>[];
    sku: Record<string, unknown>[];
    regional: Record<string, unknown>[];
    marca: Record<string, unknown>[];
  };
}

export interface Dimensao {
  id: string;
  nome: string;
}

export interface Produto {
  id: string;
  codigo_sku: string;
  material: string | null;
  marca: string | null;
  submarca: string | null;
  lancamento: string | null;
  classificacao: string | null;
}

export interface PainelMatrizCell {
  raw_value: number | null;
  formatted_value: string;
  kind: "currency" | "quantity" | "percent" | "number";
  trend: "up" | "down" | "neutral" | null;
  css_class: string | null;
}

export interface PainelMatrizRow {
  label: string;
  css_class: string | null;
  cells: Record<string, PainelMatrizCell>;
}

export interface PainelMatrizData {
  columns: { key: string; label: string }[];
  value_rows: PainelMatrizRow[];
  variation_rows: PainelMatrizRow[];
  metadata: {
    scenario_id: string;
    mes_corte: number;
    filtros: Record<string, string | number | null>;
    ultima_atualizacao: string | null;
  };
}

export interface AjusteDivisional {
  id: string;
  cenario_id: string;
  tipo_indicador: string;
  tipo_medida: string;
  canal: string;
  divisional: string;
  codigo_sku: string;
  material: string | null;
  descricao: string | null;
  ano: number;
  mes: number;
  valor_contribuicao_comercial: number | null;
  valor_orcamento: number | null;
  observacao: string | null;
  considerar_novo_valor: boolean;
  valor_base: number | null;
  valor_im: number | null;
  valor_final_aplicado: number | null;
  usuario_alteracao: string | null;
  data_alteracao: string | null;
}

export interface AjusteRede {
  id: string;
  cenario_id: string;
  rede: string;
  codigo_sku: string;
  ano: number;
  mes: number;
  tipo_medida: string;
  valor: number | null;
  usuario_alteracao: string | null;
  data_alteracao: string | null;
}

export interface ColaboracaoCiclo {
  id: string;
  nome: string;
  ano: number;
  mes_corte: number;
  mes_inicio_editavel: number;
  status: "rascunho" | "aberto" | "fechado" | "congelado";
  criado_em: string;
  atualizado_em: string | null;
  bloqueado: boolean;
  skus_liberados_configurados: boolean;
}

export interface ColaboracaoSkuLiberado {
  id: string;
  ciclo_id: string;
  codigo_sku: string;
  material: string | null;
  marca: string | null;
  ativo: boolean;
  criado_em: string;
  atualizado_em: string | null;
}

export interface CollaborationCellValue {
  raw_value: number | string | null;
  formatted_value: string;
  editable: boolean;
  dirty: boolean;
  unit_price?: number | string | null;
}

export interface CollaborationRow {
  row_id: string;
  tipo: string;
  medida: string;
  ano: number;
  descricao: string;
  canal: string;
  divisional: string;
  material: string | null;
  codigo_sku: string;
  editable: boolean;
  source: string;
  values: Record<string, CollaborationCellValue>;
  ano_total: number | string | null;
  media: number | string | null;
  observacao: string | null;
  considerar_novo_valor: boolean;
  derived_from_row_id?: string | null;
}

export interface CollaborationGroup {
  group_key: string;
  canal: string;
  divisional: string;
  codigo_sku: string;
  material: string | null;
  marca: string | null;
  rows: CollaborationRow[];
}

export interface CollaborationGridData {
  metadata: {
    cenario_id: string;
    ciclo_id: string;
    ano: number;
    mes_corte: number;
    mes_inicio_editavel: number;
    filtros: Record<string, string | number | null>;
    page: number;
    page_size: number;
    total_groups: number;
  };
  columns: { key: string; label: string; month?: number | null }[];
  groups: CollaborationGroup[];
}

export interface CollaborationCellChange {
  canal: string;
  divisional: string;
  codigo_sku: string;
  material?: string | null;
  medida: string;
  unidade: string;
  ano: number;
  mes: number;
  valor_contribuicao_comercial: number | null;
}

export interface CollaborationSaveResponse {
  saved: number;
  recalculated_scopes: number;
}

export interface CollaborationCellHistoryEntry {
  ciclo_id: string;
  ciclo_nome: string;
  ciclo_status: string;
  mes_inicio_editavel: number;
  valor_contribuicao_comercial: number | null;
  valor_orcamento: number | null;
  valor_base: number | null;
  valor_final_aplicado: number | null;
  valor_exibido: number | null;
  observacao: string | null;
  considerar_novo_valor: boolean;
  origem: string | null;
  usuario_alteracao: string | null;
  data_alteracao: string | null;
}

export interface CollaborationCellHistory {
  cenario_id: string;
  canal: string;
  divisional: string;
  codigo_sku: string;
  ano: number;
  mes: number;
  entries: CollaborationCellHistoryEntry[];
}

export async function getHealth(): Promise<{ status: string; app: string }> {
  const response = await fetch(`${API_BASE_URL}/health`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error("API health check failed");
  }
  return response.json();
}

export async function getCenarios(): Promise<Cenario[]> {
  const response = await fetch(`${API_BASE_URL}/cenarios`, { cache: "no-store" });
  if (!response.ok) throw new Error("Erro ao obter cenários");
  return response.json();
}

export async function getCenarioAtual(): Promise<Cenario> {
  const response = await fetch(`${API_BASE_URL}/cenarios/atual`, { cache: "no-store" });
  if (!response.ok) throw new Error("Erro ao obter cenario operacional");
  return response.json();
}

export async function getDashboard(cenarioId: string, ano?: number): Promise<DashboardData> {
  const url = ano 
    ? `${API_BASE_URL}/cenarios/${cenarioId}/dashboard?ano=${ano}` 
    : `${API_BASE_URL}/cenarios/${cenarioId}/dashboard`;
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) throw new Error("Erro ao obter dados do painel");
  return response.json();
}

export async function getProdutos(limit = 5000): Promise<Produto[]> {
  const response = await fetch(`${API_BASE_URL}/dimensoes/produtos?limit=${limit}`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Erro ao obter produtos");
  return response.json();
}

export async function getMarcas(limit = 5000): Promise<Dimensao[]> {
  const response = await fetch(`${API_BASE_URL}/dimensoes/marcas?limit=${limit}`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Erro ao obter marcas");
  return response.json();
}

export async function getColaboracaoCiclos(): Promise<ColaboracaoCiclo[]> {
  const response = await fetch(`${API_BASE_URL}/colaboracao/ciclos`, { cache: "no-store" });
  if (!response.ok) throw new Error("Erro ao obter ciclos colaborativos");
  return response.json();
}

export async function getColaboracaoCicloAtual(ano?: number): Promise<ColaboracaoCiclo | null> {
  const suffix = ano ? `?ano=${ano}` : "";
  const response = await fetch(`${API_BASE_URL}/colaboracao/ciclos/atual${suffix}`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Erro ao obter ciclo colaborativo atual");
  return response.json();
}

export async function criarColaboracaoCiclo(payload: {
  nome: string;
  ano: number;
  mes_corte: number;
  mes_inicio_editavel: number;
  status?: string;
  bloqueado?: boolean;
}): Promise<ColaboracaoCiclo> {
  const response = await fetch(`${API_BASE_URL}/colaboracao/ciclos`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error("Erro ao criar ciclo colaborativo");
  return response.json();
}

export async function atualizarColaboracaoCiclo(
  cicloId: string,
  payload: Partial<{
    nome: string;
    ano: number;
    mes_corte: number;
    mes_inicio_editavel: number;
    status: ColaboracaoCiclo["status"];
    bloqueado: boolean;
    skus_liberados_configurados: boolean;
  }>
): Promise<ColaboracaoCiclo> {
  const response = await fetch(`${API_BASE_URL}/colaboracao/ciclos/${cicloId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error("Erro ao atualizar ciclo colaborativo");
  return response.json();
}

export async function abrirColaboracaoCiclo(cicloId: string): Promise<ColaboracaoCiclo> {
  const response = await fetch(`${API_BASE_URL}/colaboracao/ciclos/${cicloId}/abrir`, {
    method: "POST",
  });
  if (!response.ok) throw new Error("Erro ao abrir ciclo colaborativo");
  return response.json();
}

export async function fecharColaboracaoCiclo(cicloId: string): Promise<ColaboracaoCiclo> {
  const response = await fetch(`${API_BASE_URL}/colaboracao/ciclos/${cicloId}/fechar`, {
    method: "POST",
  });
  if (!response.ok) throw new Error("Erro ao fechar ciclo colaborativo");
  return response.json();
}

export async function getColaboracaoSkusLiberados(
  cicloId: string
): Promise<ColaboracaoSkuLiberado[]> {
  const response = await fetch(`${API_BASE_URL}/colaboracao/ciclos/${cicloId}/skus`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Erro ao obter SKUs liberados");
  return response.json();
}

export async function salvarColaboracaoSkusLiberados(
  cicloId: string,
  payload: { codigos_sku: string[]; todos_liberados?: boolean }
): Promise<ColaboracaoSkuLiberado[]> {
  const response = await fetch(`${API_BASE_URL}/colaboracao/ciclos/${cicloId}/skus`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error("Erro ao salvar SKUs liberados");
  return response.json();
}

export async function getCollaborationDivisionalGrid(
  cenarioId: string,
  filters: {
    ciclo_id?: string;
    canal?: string;
    divisional?: string;
    regional?: string;
    marca?: string;
    submarca?: string;
    categoria?: string;
    codigo_sku?: string;
    medida?: string;
    unidade?: string;
    search?: string;
    page?: number;
    page_size?: number;
  } = {}
): Promise<CollaborationGridData> {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      params.append(key, String(value));
    }
  });
  const suffix = params.toString() ? `?${params.toString()}` : "";
  const response = await fetch(
    `${API_BASE_URL}/cenarios/${cenarioId}/colaboracao/divisionais/grid${suffix}`,
    { cache: "no-store" }
  );
  if (!response.ok) throw new Error("Erro ao obter grade colaborativa divisional");
  return response.json();
}

export async function salvarColaboracaoCelulas(
  cenarioId: string,
  cicloId: string,
  changes: CollaborationCellChange[],
  usuario?: string
): Promise<CollaborationSaveResponse> {
  const response = await fetch(
    `${API_BASE_URL}/cenarios/${cenarioId}/colaboracao/divisionais/celulas`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ciclo_id: cicloId, changes, usuario }),
    }
  );
  if (!response.ok) throw new Error("Erro ao salvar células colaborativas");
  return response.json();
}

export async function salvarColaboracaoLinha(
  cenarioId: string,
  payload: {
    ciclo_id: string;
    canal: string;
    divisional: string;
    codigo_sku: string;
    material?: string | null;
    medida: string;
    unidade: string;
    ano: number;
    observacao: string | null;
    considerar_novo_valor: boolean;
    usuario?: string;
  }
): Promise<CollaborationSaveResponse> {
  const response = await fetch(
    `${API_BASE_URL}/cenarios/${cenarioId}/colaboracao/divisionais/linha`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  if (!response.ok) throw new Error("Erro ao salvar linha colaborativa");
  return response.json();
}

export async function simularColaboracaoImpacto(
  cenarioId: string,
  cicloId: string,
  changes: CollaborationCellChange[]
): Promise<{ changed_cells: number; impacto_total: number; panel_impact: Record<string, unknown> | null }> {
  const response = await fetch(
    `${API_BASE_URL}/cenarios/${cenarioId}/colaboracao/divisionais/simular`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ciclo_id: cicloId, changes, return_panel_impact: true }),
    }
  );
  if (!response.ok) throw new Error("Erro ao simular impacto");
  return response.json();
}

export async function getCollaborationCellHistory(
  cenarioId: string,
  params: {
    canal: string;
    divisional: string;
    codigo_sku: string;
    ano: number;
    mes: number;
  }
): Promise<CollaborationCellHistory> {
  const query = new URLSearchParams({
    canal: params.canal,
    divisional: params.divisional,
    codigo_sku: params.codigo_sku,
    ano: String(params.ano),
    mes: String(params.mes),
  });
  const response = await fetch(
    `${API_BASE_URL}/cenarios/${cenarioId}/colaboracao/divisionais/historico?${query.toString()}`,
    { cache: "no-store" }
  );
  if (!response.ok) throw new Error("Erro ao obter histórico colaborativo");
  return response.json();
}

export async function getPainelMatriz(
  cenarioId: string,
  filters: {
    canal?: string;
    regional?: string;
    divisional?: string;
    uf?: string;
    rede?: string;
    marca?: string;
    material?: string;
    categoria?: string;
    sku?: string;
    medida?: string;
    unidade?: string;
    ano?: number;
    mes_corte?: number;
  } = {}
): Promise<PainelMatrizData> {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      params.append(key, String(value));
    }
  });
  const suffix = params.toString() ? `?${params.toString()}` : "";
  const response = await fetch(`${API_BASE_URL}/cenarios/${cenarioId}/painel/matriz${suffix}`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Erro ao obter matriz do painel");
  return response.json();
}

export async function getAjustesDivisionais(
  cenarioId: string,
  limit = 500,
  offset = 0,
  filters: { mes?: number; canal?: string; divisional?: string; codigo_sku?: string } = {}
): Promise<AjusteDivisional[]> {
  const params = new URLSearchParams({
    limit: limit.toString(),
    offset: offset.toString(),
  });
  if (filters.mes !== undefined) params.append("mes", filters.mes.toString());
  if (filters.canal) params.append("canal", filters.canal);
  if (filters.divisional) params.append("divisional", filters.divisional);
  if (filters.codigo_sku) params.append("codigo_sku", filters.codigo_sku);

  const response = await fetch(
    `${API_BASE_URL}/cenarios/${cenarioId}/ajustes/divisionais?${params.toString()}`,
    { cache: "no-store" }
  );
  if (!response.ok) throw new Error("Erro ao obter ajustes divisionais");
  return response.json();
}

export async function getAjustesRedes(
  cenarioId: string,
  limit = 500,
  offset = 0,
  filters: { mes?: number; rede?: string; codigo_sku?: string } = {}
): Promise<AjusteRede[]> {
  const params = new URLSearchParams({
    limit: limit.toString(),
    offset: offset.toString(),
  });
  if (filters.mes !== undefined) params.append("mes", filters.mes.toString());
  if (filters.rede) params.append("rede", filters.rede);
  if (filters.codigo_sku) params.append("codigo_sku", filters.codigo_sku);

  const response = await fetch(
    `${API_BASE_URL}/cenarios/${cenarioId}/ajustes/redes?${params.toString()}`,
    { cache: "no-store" }
  );
  if (!response.ok) throw new Error("Erro ao obter ajustes de redes");
  return response.json();
}

export async function salvarAjustesDivisionais(
  cenarioId: string,
  ajustes: Record<string, unknown>[],
  usuario?: string
): Promise<AjusteDivisional[]> {
  const response = await fetch(`${API_BASE_URL}/cenarios/${cenarioId}/ajustes/divisionais`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ajustes, usuario }),
  });
  if (!response.ok) throw new Error("Erro ao salvar ajustes divisionais");
  return response.json();
}

export async function salvarAjustesRedes(
  cenarioId: string,
  ajustes: Record<string, unknown>[],
  usuario?: string
): Promise<AjusteRede[]> {
  const response = await fetch(`${API_BASE_URL}/cenarios/${cenarioId}/ajustes/redes`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ajustes, usuario }),
  });
  if (!response.ok) throw new Error("Erro ao salvar ajustes de redes");
  return response.json();
}

export async function calcularCenario(cenarioId: string): Promise<Record<string, unknown>> {
  const response = await fetch(`${API_BASE_URL}/cenarios/${cenarioId}/calcular`, {
    method: "POST",
  });
  if (!response.ok) throw new Error("Erro ao calcular cenário");
  return response.json();
}

export async function duplicarCenario(
  cenarioId: string,
  nome?: string,
  descricao?: string,
  usuario?: string
): Promise<Cenario> {
  const response = await fetch(`${API_BASE_URL}/cenarios/${cenarioId}/duplicar`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nome, descricao, usuario }),
  });
  if (!response.ok) throw new Error("Erro ao duplicar cenário");
  return response.json();
}

export async function aprovarCenario(cenarioId: string, usuario?: string): Promise<Cenario> {
  const response = await fetch(`${API_BASE_URL}/cenarios/${cenarioId}/aprovar?usuario=${encodeURIComponent(usuario ?? "")}`, {
    method: "POST",
  });
  if (!response.ok) throw new Error("Erro ao aprovar cenário");
  return response.json();
}

export async function congelarCenario(cenarioId: string, usuario?: string): Promise<Cenario> {
  const response = await fetch(`${API_BASE_URL}/cenarios/${cenarioId}/congelar?usuario=${encodeURIComponent(usuario ?? "")}`, {
    method: "POST",
  });
  if (!response.ok) throw new Error("Erro ao congelar cenário");
  return response.json();
}

"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Check, Lock, Play, Plus, Save, Search, X } from "lucide-react";

import {
  abrirColaboracaoCiclo,
  ColaboracaoCiclo,
  criarColaboracaoCiclo,
  fecharColaboracaoCiclo,
  getColaboracaoCiclos,
  getColaboracaoSkusLiberados,
  getProdutos,
  Produto,
  salvarColaboracaoSkusLiberados,
} from "@/lib/api";

const MONTHS = [
  "Janeiro",
  "Fevereiro",
  "Marco",
  "Abril",
  "Maio",
  "Junho",
  "Julho",
  "Agosto",
  "Setembro",
  "Outubro",
  "Novembro",
  "Dezembro",
];

export default function CycleControlPage() {
  const [cycles, setCycles] = useState<ColaboracaoCiclo[]>([]);
  const [products, setProducts] = useState<Produto[]>([]);
  const [selectedCycleId, setSelectedCycleId] = useState("");
  const [selectedSkus, setSelectedSkus] = useState<Set<string>>(new Set());
  const [allSkusReleased, setAllSkusReleased] = useState(true);
  const [status, setStatus] = useState("Carregando...");
  const [loading, setLoading] = useState(false);
  const [skuSearch, setSkuSearch] = useState("");
  const [newCycle, setNewCycle] = useState({
    ano: 2026,
    mes_inicio_editavel: 5,
    nome: "Ciclo Maio 2026",
  });

  const selectedCycle = cycles.find((cycle) => cycle.id === selectedCycleId) ?? null;

  useEffect(() => {
    async function load() {
      try {
        const [cycleList, productList] = await Promise.all([
          getColaboracaoCiclos(),
          getProdutos(5000),
        ]);
        setCycles(cycleList);
        setProducts(productList);
        const active = cycleList.find((cycle) => cycle.status === "aberto") ?? cycleList[0];
        setSelectedCycleId(active?.id ?? "");
        setStatus(`${cycleList.length} ciclos carregados.`);
      } catch (error) {
        setStatus(error instanceof Error ? error.message : "Erro ao carregar controle de ciclos");
      }
    }
    load();
  }, []);

  useEffect(() => {
    async function loadSkus() {
      if (!selectedCycleId) {
        setSelectedSkus(new Set());
        setAllSkusReleased(true);
        return;
      }
      const cycle = cycles.find((item) => item.id === selectedCycleId);
      setAllSkusReleased(!cycle?.skus_liberados_configurados);
      try {
        const skus = await getColaboracaoSkusLiberados(selectedCycleId);
        setSelectedSkus(new Set(skus.filter((sku) => sku.ativo).map((sku) => sku.codigo_sku)));
      } catch (error) {
        setStatus(error instanceof Error ? error.message : "Erro ao carregar SKUs liberados");
      }
    }
    loadSkus();
  }, [cycles, selectedCycleId]);

  const filteredProducts = useMemo(() => {
    const search = normalize(skuSearch.trim());
    const source = search
      ? products.filter((product) =>
          normalize(`${product.codigo_sku} ${product.material ?? ""} ${product.marca ?? ""}`).includes(search)
        )
      : products;
    return source.slice(0, 120);
  }, [products, skuSearch]);

  function updateNewCycleMonth(month: number) {
    setNewCycle((current) => ({
      ...current,
      mes_inicio_editavel: month,
      nome: `Ciclo ${MONTHS[month - 1]} ${current.ano}`,
    }));
  }

  async function refreshCycles(preferredId?: string) {
    const cycleList = await getColaboracaoCiclos();
    setCycles(cycleList);
    setSelectedCycleId(preferredId ?? cycleList.find((cycle) => cycle.status === "aberto")?.id ?? cycleList[0]?.id ?? "");
  }

  async function createCycle() {
    setLoading(true);
    setStatus("Criando ciclo...");
    try {
      const created = await criarColaboracaoCiclo({
        nome: newCycle.nome,
        ano: newCycle.ano,
        mes_corte: Math.max(1, newCycle.mes_inicio_editavel - 1),
        mes_inicio_editavel: newCycle.mes_inicio_editavel,
        status: "rascunho",
        bloqueado: false,
      });
      await refreshCycles(created.id);
      setStatus(`${created.nome} criado.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Erro ao criar ciclo");
    } finally {
      setLoading(false);
    }
  }

  async function openCycle(cycleId: string) {
    setLoading(true);
    setStatus("Abrindo ciclo...");
    try {
      const opened = await abrirColaboracaoCiclo(cycleId);
      await refreshCycles(opened.id);
      setStatus(`${opened.nome} aberto.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Erro ao abrir ciclo");
    } finally {
      setLoading(false);
    }
  }

  async function closeCycle(cycleId: string) {
    setLoading(true);
    setStatus("Fechando ciclo...");
    try {
      const closed = await fecharColaboracaoCiclo(cycleId);
      await refreshCycles(closed.id);
      setStatus(`${closed.nome} fechado.`);
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Erro ao fechar ciclo");
    } finally {
      setLoading(false);
    }
  }

  async function saveSkus() {
    if (!selectedCycleId) return;
    setLoading(true);
    setStatus("Salvando SKUs liberados...");
    try {
      await salvarColaboracaoSkusLiberados(selectedCycleId, {
        codigos_sku: Array.from(selectedSkus),
        todos_liberados: allSkusReleased,
      });
      await refreshCycles(selectedCycleId);
      setStatus("SKUs liberados atualizados.");
    } catch (error) {
      setStatus(error instanceof Error ? error.message : "Erro ao salvar SKUs liberados");
    } finally {
      setLoading(false);
    }
  }

  function toggleSku(codigoSku: string, checked: boolean) {
    setSelectedSkus((current) => {
      const next = new Set(current);
      if (checked) {
        next.add(codigoSku);
      } else {
        next.delete(codigoSku);
      }
      return next;
    });
  }

  return (
    <main className="cyclePage">
      <header className="cycleHeader">
        <div>
          <p className="eyebrow">Colaboracao Comercial</p>
          <h1>Controle de ciclos</h1>
        </div>
        <div className="cycleHeaderActions">
          <Link className="secondaryLinkButton" href="/">
            Painel
          </Link>
          <Link className="secondaryLinkButton" href="/colaboracao/divisionais">
            Divisionais
          </Link>
        </div>
      </header>

      <section className="cycleStatusBar">
        <strong>{selectedCycle?.nome ?? "Sem ciclo selecionado"}</strong>
        <span>{status}</span>
      </section>

      <section className="cycleLayout">
        <div className="cyclePanel">
          <div className="cyclePanelHeader">
            <h2>Novo ciclo</h2>
            <button type="button" className="primaryButton" onClick={createCycle} disabled={loading}>
              <Plus size={16} aria-hidden />
              Criar
            </button>
          </div>
          <div className="cycleFormGrid">
            <label className="selectField">
              <span>Nome</span>
              <input
                value={newCycle.nome}
                onChange={(event) => setNewCycle((current) => ({ ...current, nome: event.target.value }))}
              />
            </label>
            <label className="selectField">
              <span>Ano</span>
              <input
                type="number"
                value={newCycle.ano}
                onChange={(event) => {
                  const ano = Number(event.target.value) || 2026;
                  setNewCycle((current) => ({
                    ...current,
                    ano,
                    nome: `Ciclo ${MONTHS[current.mes_inicio_editavel - 1]} ${ano}`,
                  }));
                }}
              />
            </label>
            <label className="selectField">
              <span>Mes inicial</span>
              <select
                value={newCycle.mes_inicio_editavel}
                onChange={(event) => updateNewCycleMonth(Number(event.target.value))}
              >
                {MONTHS.map((month, index) => (
                  <option key={month} value={index + 1}>
                    {month}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="cycleTableWrap">
            <table className="cycleTable">
              <thead>
                <tr>
                  <th>Ciclo</th>
                  <th>Ano</th>
                  <th>Inicio</th>
                  <th>Status</th>
                  <th>SKUs</th>
                  <th>Acoes</th>
                </tr>
              </thead>
              <tbody>
                {cycles.map((cycle) => (
                  <tr key={cycle.id} className={cycle.id === selectedCycleId ? "selectedCycleRow" : undefined}>
                    <td>
                      <button type="button" className="linkLikeButton" onClick={() => setSelectedCycleId(cycle.id)}>
                        {cycle.nome}
                      </button>
                    </td>
                    <td>{cycle.ano}</td>
                    <td>{MONTHS[cycle.mes_inicio_editavel - 1]}</td>
                    <td>
                      <span className={`cycleStatusPill status-${cycle.status}`}>{cycle.status}</span>
                    </td>
                    <td>{cycle.skus_liberados_configurados ? "Lista" : "Todos"}</td>
                    <td>
                      <div className="cycleActionButtons">
                        <button
                          type="button"
                          className="iconButton"
                          title="Abrir ciclo"
                          aria-label="Abrir ciclo"
                          onClick={() => openCycle(cycle.id)}
                          disabled={loading || cycle.status === "aberto"}
                        >
                          <Play size={15} aria-hidden />
                        </button>
                        <button
                          type="button"
                          className="iconButton"
                          title="Fechar ciclo"
                          aria-label="Fechar ciclo"
                          onClick={() => closeCycle(cycle.id)}
                          disabled={loading || cycle.status !== "aberto"}
                        >
                          <Lock size={15} aria-hidden />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="cyclePanel">
          <div className="cyclePanelHeader">
            <h2>SKUs liberados</h2>
            <button type="button" className="primaryButton" onClick={saveSkus} disabled={loading || !selectedCycleId}>
              <Save size={16} aria-hidden />
              Salvar
            </button>
          </div>

          <label className="checkboxPill cycleAllSkusToggle">
            <input
              type="checkbox"
              checked={allSkusReleased}
              onChange={(event) => setAllSkusReleased(event.target.checked)}
            />
            <span>Todos os SKUs</span>
          </label>

          <label className="tableSearchField">
            <span>Buscar SKU</span>
            <div className="searchInputWrap">
              <Search size={16} aria-hidden />
              <input
                type="search"
                value={skuSearch}
                onChange={(event) => setSkuSearch(event.target.value)}
                placeholder="Codigo, material ou marca"
              />
            </div>
          </label>

          <div className="skuSelectionSummary">
            <span>{allSkusReleased ? products.length : selectedSkus.size} liberados</span>
            {!allSkusReleased && selectedSkus.size > 0 && (
              <button type="button" className="secondaryButton compactButton" onClick={() => setSelectedSkus(new Set())}>
                <X size={14} aria-hidden />
                Limpar
              </button>
            )}
          </div>

          <div className="skuChecklist">
            {filteredProducts.map((product) => {
              const checked = allSkusReleased || selectedSkus.has(product.codigo_sku);
              return (
                <label key={product.id} className="skuChecklistRow">
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={allSkusReleased}
                    onChange={(event) => toggleSku(product.codigo_sku, event.target.checked)}
                  />
                  <span className="skuCode">{product.codigo_sku}</span>
                  <span className="skuMaterial">{product.material ?? "-"}</span>
                  <span className="skuMarca">{product.marca ?? "-"}</span>
                  {checked && <Check size={15} aria-hidden />}
                </label>
              );
            })}
          </div>
        </div>
      </section>
    </main>
  );
}

function normalize(value: string) {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

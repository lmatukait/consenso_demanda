import { memo } from "react";
import { ArrowDown, ArrowUp, Minus } from "lucide-react";

import { PainelMatrizData, PainelMatrizCell } from "@/lib/api";

function TrendIcon({ cell }: { cell: PainelMatrizCell }) {
  if (cell.trend === "up") {
    return <ArrowUp size={13} aria-label="Tendência positiva" />;
  }
  if (cell.trend === "down") {
    return <ArrowDown size={13} aria-label="Tendência negativa" />;
  }
  if (cell.trend === "neutral") {
    return <Minus size={13} aria-label="Tendência neutra" />;
  }
  return null;
}

export const PainelExcelMatrix = memo(function PainelExcelMatrix({
  data,
  title = "Painel",
  showFullValues = false,
}: {
  data: PainelMatrizData | null;
  title?: string;
  showFullValues?: boolean;
}) {
  if (!data) {
    return null;
  }

  const dataColumns = data.columns.filter((column) => column.key !== "label");

  return (
    <section id="painel" className="excelMatrixSection" aria-label="Painel executivo">
      <div className="excelMatrixHeader">
        <div>
          <h2>{title}</h2>
          <span>
            Mês corte: {data.metadata.mes_corte} | Atualizado:{" "}
            {data.metadata.ultima_atualizacao
              ? new Date(data.metadata.ultima_atualizacao).toLocaleString("pt-BR")
              : "-"}
          </span>
        </div>
      </div>
      <div className="excelMatrixWrap">
        <table className="excelMatrix">
          <thead>
            <tr>
              {data.columns.map((column) => (
                <th
                  key={column.key}
                  className={[
                    column.key === "label" ? "labelColumn" : "",
                    column.key === "total" || column.key === "media" ? "strongColumn" : "",
                    column.key === "ytd" || column.key === "ytg" ? "splitColumn" : "",
                    column.key.startsWith("tri_") ? "quarterColumn" : "",
                  ].join(" ")}
                >
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.value_rows.map((row) => (
              <tr key={row.label} className={row.css_class ?? ""}>
                <th className="rowLabel">{row.label}</th>
                {dataColumns.map((column) => {
                  const cell = row.cells[column.key];
                  return (
                    <td key={column.key} className={cell?.css_class ?? ""}>
                      {showFullValues ? formatFullValue(cell) : (cell?.formatted_value ?? "-")}
                    </td>
                  );
                })}
              </tr>
            ))}
            <tr className="variationBlockHeader">
              <th colSpan={data.columns.length}>Comparativos percentuais</th>
            </tr>
            {data.variation_rows.map((row) => (
              <tr key={row.label} className="variationRow">
                <th className="rowLabel">{row.label}</th>
                {dataColumns.map((column) => {
                  const cell = row.cells[column.key];
                  return (
                    <td key={column.key} className={cell?.css_class ?? ""}>
                      <span className="trendCell">
                        {cell && <TrendIcon cell={cell} />}
                        {cell?.formatted_value ?? "-"}
                      </span>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
});

function formatFullValue(cell: PainelMatrizCell | undefined) {
  if (!cell || cell.raw_value === null || Number.isNaN(cell.raw_value)) {
    return "-";
  }
  if (cell.kind === "percent") {
    return cell.formatted_value;
  }
  return new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: cell.kind === "quantity" ? 0 : 2,
    maximumFractionDigits: cell.kind === "quantity" ? 0 : 2,
  }).format(cell.raw_value);
}

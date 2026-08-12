type StatusBadgeProps = {
  status: "rascunho" | "em_analise" | "aprovado" | "congelado";
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const labels: Record<StatusBadgeProps["status"], string> = {
    rascunho: "Rascunho",
    em_analise: "Em análise",
    aprovado: "Aprovado",
    congelado: "Congelado",
  };
  const label = labels[status];
  return <span className="statusBadge">{label}</span>;
}

type KpiCardProps = {
  label: string;
  value: string;
  delta: string;
  tone: "green" | "blue" | "amber";
};

export function KpiCard({ label, value, delta, tone }: KpiCardProps) {
  return (
    <article className={`kpiCard tone-${tone}`}>
      <span className="kpiLabel">{label}</span>
      <strong className="kpiValue">{value}</strong>
      <span className="kpiDelta">{delta}</span>
    </article>
  );
}

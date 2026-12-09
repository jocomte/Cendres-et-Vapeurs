/* Petite carte de mesure secondaire (CO₂, PM2.5…) */
export default function MetricCard({ label, value, unit, note, color }) {
  return (
    <div className="plate metric">
      <span className="lbl">{label}</span>
      <div className="metric-value">{value} <span className="muted">{unit}</span></div>
      <div className="tiny" style={{ color }}>{note}</div>
    </div>
  );
}

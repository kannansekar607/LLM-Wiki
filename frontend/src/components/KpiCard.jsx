import Icon from "./Icon";

export default function KpiCard({
  label,
  value,
  helper,
  icon = "sparkle",
  accent = "indigo",
  trend,
  loading = false,
}) {
  if (loading) {
    return (
      <div className="kpi-card kpi-skeleton">
        <div className="skeleton skeleton-icon" />
        <div className="skeleton skeleton-line short" />
        <div className="skeleton skeleton-line tall" />
      </div>
    );
  }

  const trendKind = trend?.direction === "down" ? "down" : "up";

  return (
    <div className={`kpi-card kpi-card-${accent}`}>
      <div className="kpi-card-top">
        <span className="kpi-icon">
          <Icon name={icon} size={16} strokeWidth={2} />
        </span>
        <span className="kpi-label">{label}</span>
      </div>

      <div className="kpi-value-row">
        <div className="kpi-value">{value}</div>
        {trend ? (
          <span className={`kpi-trend kpi-trend-${trendKind}`} title={trend.label}>
            <Icon name={trendKind === "down" ? "trendDown" : "trendUp"} size={12} strokeWidth={2.25} />
            {trend.label}
          </span>
        ) : null}
      </div>

      {helper ? <div className="kpi-helper">{helper}</div> : null}
    </div>
  );
}

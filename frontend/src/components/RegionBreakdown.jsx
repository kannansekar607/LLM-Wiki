import Icon from "./Icon";

export default function RegionBreakdown({ data, loading = false }) {
  const total = data.reduce((sum, item) => sum + item.count, 0);

  return (
    <div className="panel">
      <div className="panel-header">
        <div className="panel-header-left">
          <span className="panel-icon">
            <Icon name="globe" size={16} strokeWidth={2} />
          </span>
          <div>
            <div className="panel-title">Meetings by Region</div>
            <div className="panel-subtitle">Distribution across active markets</div>
          </div>
        </div>
        <span className="panel-total">{total} total</span>
      </div>

      <div className="region-list">
        {loading
          ? Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="region-row">
                <div className="skeleton skeleton-line short" />
                <div className="skeleton skeleton-bar" />
                <div className="skeleton skeleton-line tiny" />
              </div>
            ))
          : data.length === 0 ? (
            <div className="empty-inline">
              <Icon name="info" size={16} />
              <span>No regional activity yet. Start an intake to populate this view.</span>
            </div>
          ) : (
            data.map((item, idx) => (
              <div key={item.region} className="region-row" style={{ animationDelay: `${idx * 40}ms` }}>
                <div className="region-name">
                  <span className={`region-dot region-dot-${idx % 4}`} />
                  {item.region}
                </div>
                <div className="region-bar" aria-hidden="true">
                  <span style={{ width: `${item.percent}%` }} />
                </div>
                <div className="region-value">{item.count}</div>
              </div>
            ))
          )}
      </div>
    </div>
  );
}

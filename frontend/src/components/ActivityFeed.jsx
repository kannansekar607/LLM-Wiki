import Icon from "./Icon";

function initials(name) {
  if (!name) return "?";
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0]?.toUpperCase())
    .join("");
}

function colorFor(name) {
  if (!name) return 0;
  let h = 0;
  for (let i = 0; i < name.length; i += 1) h = (h * 31 + name.charCodeAt(i)) | 0;
  return Math.abs(h) % 5;
}

export default function ActivityFeed({ items, loading = false }) {
  return (
    <div className="panel">
      <div className="panel-header">
        <div className="panel-header-left">
          <span className="panel-icon">
            <Icon name="bolt" size={16} strokeWidth={2} />
          </span>
          <div>
            <div className="panel-title">Recent Activity</div>
            <div className="panel-subtitle">Latest meetings logged across the team</div>
          </div>
        </div>
        <span className="panel-total">{items.length} updates</span>
      </div>

      <div className="activity-list">
        {loading ? (
          Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="activity-item">
              <div className="skeleton skeleton-avatar" />
              <div className="activity-skeleton-body">
                <div className="skeleton skeleton-line short" />
                <div className="skeleton skeleton-line full" />
              </div>
            </div>
          ))
        ) : items.length === 0 ? (
          <div className="empty-inline">
            <Icon name="inbox" size={16} />
            <span>No activity yet. Captured meetings will appear here automatically.</span>
          </div>
        ) : (
          items.map((item, idx) => (
            <div
              key={item.meeting_id || idx}
              className="activity-item"
              style={{ animationDelay: `${idx * 30}ms` }}
            >
              <div className={`activity-avatar avatar-${colorFor(item.client_name)}`}>
                {initials(item.client_name)}
              </div>
              <div className="activity-body">
                <div className="activity-row">
                  <div className="activity-client">{item.client_name}</div>
                  <div className="activity-time">{item.timestamp}</div>
                </div>
                <div className="activity-meta">
                  <span className="activity-region-pill">
                    <Icon name="globe" size={11} strokeWidth={2} />
                    {item.region}
                  </span>
                </div>
                <div className="activity-highlight">
                  {item.highlights || "Meeting logged."}
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

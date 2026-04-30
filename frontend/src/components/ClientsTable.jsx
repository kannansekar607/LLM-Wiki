import Icon from "./Icon";

function initials(name) {
  if (!name) return "?";
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase()).join("");
}

function colorIndex(name) {
  if (!name) return 0;
  let h = 0;
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) | 0;
  return Math.abs(h) % 5;
}

export default function ClientsTable({ clients = [], loading = false }) {
  const sorted = [...clients].sort((a, b) => b.meetings_count - a.meetings_count);

  return (
    <div className="panel">
      <div className="panel-header">
        <div className="panel-header-left">
          <span className="panel-icon">
            <Icon name="users" size={16} strokeWidth={2} />
          </span>
          <div>
            <div className="panel-title">Clients</div>
            <div className="panel-subtitle">Meetings per client</div>
          </div>
        </div>
        <span className="panel-total">{clients.length} total</span>
      </div>

      <div className="clients-list">
        {loading ? (
          Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="clients-list-row">
              <div className="skeleton skeleton-avatar" style={{ width: 28, height: 28, borderRadius: 8 }} />
              <div className="clients-list-meta">
                <div className="skeleton skeleton-line short" style={{ marginBottom: 4 }} />
                <div className="skeleton skeleton-line tiny" />
              </div>
              <div className="skeleton skeleton-line tiny" style={{ width: 28 }} />
            </div>
          ))
        ) : sorted.length === 0 ? (
          <div className="empty-inline">
            <Icon name="users" size={16} />
            <span>No clients yet. Complete an intake to add clients.</span>
          </div>
        ) : (
          sorted.map((client, idx) => (
            <div
              key={`${client.region}-${client.name}`}
              className="clients-list-row"
              style={{ animationDelay: `${idx * 30}ms` }}
            >
              <div className={`client-avatar avatar-${colorIndex(client.name)}`}>
                {initials(client.name)}
              </div>
              <div className="clients-list-meta">
                <div className="clients-list-name">{client.name}</div>
                <div className="clients-list-region">
                  <Icon name="globe" size={10} strokeWidth={2} />
                  {client.region}
                </div>
              </div>
              <div className="clients-list-count" title={`${client.meetings_count} meeting${client.meetings_count !== 1 ? "s" : ""}`}>
                <span className="clients-count-badge">{client.meetings_count}</span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

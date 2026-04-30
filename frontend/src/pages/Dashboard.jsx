import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import ActivityFeed from "../components/ActivityFeed";
import KpiCard from "../components/KpiCard";
import RegionBreakdown from "../components/RegionBreakdown";
import ClientsTable from "../components/ClientsTable";
import Icon from "../components/Icon";
import { useToast } from "../components/Toast";
import { apiGet } from "../api";

const EMPTY_METRICS = {
  total_clients: 0,
  total_meetings: 0,
  meetings_by_region: {},
  opportunities_count: 0,
  challenges_count: 0,
  competitor_mentions: 0,
  recent_activity: [],
};

function formatRelativeTime(iso) {
  if (!iso) return "—";
  const date = new Date(iso);
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return "just now";
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  if (diffSec < 86400 * 7) return `${Math.floor(diffSec / 86400)}d ago`;
  return date.toLocaleDateString([], { month: "short", day: "numeric" });
}

function todayLabel() {
  return new Date().toLocaleDateString([], {
    weekday: "long",
    month: "long",
    day: "numeric",
  });
}

export default function Dashboard() {
  const navigate = useNavigate();
  const toast = useToast();
  const [metrics, setMetrics] = useState(null);
  const [clients, setClients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const loadData = async (silent = false) => {
    if (!silent) setRefreshing(true);
    try {
      const [metricsData, clientsData] = await Promise.all([
        apiGet("/api/dashboard/metrics"),
        apiGet("/api/clients").catch(() => []),
      ]);
      setMetrics(metricsData);
      setClients(Array.isArray(clientsData) ? clientsData : []);
    } catch (err) {
      toast.push({
        kind: "error",
        title: "Could not load data",
        message: "Check that the API service is running and try again.",
      });
      console.error(err);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    loadData(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const data = metrics || EMPTY_METRICS;

  const regionData = useMemo(() => {
    const totals = Object.values(data.meetings_by_region);
    const max = Math.max(...totals, 1);
    return Object.entries(data.meetings_by_region)
      .map(([region, count]) => ({
        region,
        count,
        percent: Math.round((count / max) * 100),
      }))
      .sort((a, b) => b.count - a.count);
  }, [data]);

  const activityItems = useMemo(
    () =>
      data.recent_activity.map((item) => ({
        ...item,
        timestamp: formatRelativeTime(item.timestamp),
      })),
    [data]
  );

  return (
    <div className="page">
      <header className="page-header">
        <div className="page-header-text">
          <div className="page-eyebrow">
            <span className="eyebrow-dot" />
            {todayLabel()}
          </div>
          <h1 className="page-title">Welcome back</h1>
          <p className="page-subtitle">
            A live overview of client engagement, opportunities and competitor signal.
          </p>
        </div>

        <div className="page-actions">
          <button
            className="button-secondary"
            onClick={() => loadData()}
            disabled={refreshing}
            aria-label="Refresh data"
          >
            <span className={refreshing ? "spin" : ""}>
              <Icon name="refresh" size={15} strokeWidth={2} />
            </span>
            {refreshing ? "Refreshing…" : "Refresh"}
          </button>
          <button className="button-primary" onClick={() => navigate("/chat")}>
            <Icon name="plus" size={15} strokeWidth={2.5} />
            New intake
          </button>
        </div>
      </header>

      {/* ── KPI row ── */}
      <section className="kpi-grid">
        <KpiCard label="Total clients"       value={data.total_clients}          icon="users"     accent="indigo"  loading={loading} />
        <KpiCard label="Total meetings"      value={data.total_meetings}         icon="briefcase" accent="violet"  loading={loading} />
        <KpiCard label="Opportunities"       value={data.opportunities_count}    icon="trendUp"   accent="emerald" loading={loading} />
        <KpiCard label="Challenges"          value={data.challenges_count}       icon="flag"      accent="amber"   loading={loading} />
        <KpiCard label="Competitor mentions" value={data.competitor_mentions}    icon="building"  accent="rose"    loading={loading} />
      </section>

      {/* ── Region + Clients + Activity ── */}
      <section className="dashboard-grid-3">
        <RegionBreakdown data={regionData} loading={loading} />
        <ClientsTable clients={clients} loading={loading} />
        <ActivityFeed items={activityItems} loading={loading} />
      </section>

      {/* ── Quick actions ── */}
      <section className="quick-actions">
        <div className="quick-action-card" onClick={() => navigate("/chat")} role="button" tabIndex={0}
             onKeyDown={(e) => { if (e.key === "Enter") navigate("/chat"); }}>
          <div className="quick-action-icon quick-action-icon-indigo">
            <Icon name="chat" size={18} strokeWidth={2} />
          </div>
          <div className="quick-action-body">
            <div className="quick-action-title">Capture a meeting</div>
            <div className="quick-action-desc">Run a guided intake to add context to the wiki.</div>
          </div>
          <Icon name="arrowRight" size={16} strokeWidth={2} />
        </div>

        <div className="quick-action-card" onClick={() => navigate("/chat")} role="button" tabIndex={0}
             onKeyDown={(e) => { if (e.key === "Enter") navigate("/chat"); }}>
          <div className="quick-action-icon quick-action-icon-violet">
            <Icon name="search" size={18} strokeWidth={2} />
          </div>
          <div className="quick-action-body">
            <div className="quick-action-title">Ask the wiki</div>
            <div className="quick-action-desc">Query insights across all logged client conversations.</div>
          </div>
          <Icon name="arrowRight" size={16} strokeWidth={2} />
        </div>
      </section>
    </div>
  );
}

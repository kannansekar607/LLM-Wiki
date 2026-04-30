import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import Icon from "../components/Icon";
import { useToast } from "../components/Toast";
import { apiGet, apiPost } from "../api";

// Mirror of the intake question schemas in `backend/app/routes/chat.py`.
// Used to replay each saved record as a chat conversation.
const CLIENT_MEETING_QUESTIONS = [
  { id: "region_info",        prompt: "Which region is the client based in (country/territory)?" },
  { id: "meeting_objective",  prompt: "What was the primary objective of this meeting?" },
  { id: "market_insights",    prompt: "What market trends or insights were discussed?" },
  { id: "competitor_news",    prompt: "Were any competitors mentioned or competitive moves noted?" },
  { id: "challenges",         prompt: "What challenges or pain points did the client highlight?" },
  { id: "opportunities",      prompt: "What opportunities or upsell areas did you identify?" },
  { id: "next_steps",         prompt: "What are the next steps and who owns them?" },
  { id: "sentiment",          prompt: "How would you describe overall client sentiment?" },
];

const MARKET_INSIGHT_QUESTIONS = [
  { id: "region_info",              prompt: "Which region or country is this insight focused on?" },
  { id: "topic_area",               prompt: "Which market or industry segment does this insight cover?" },
  { id: "key_trends",               prompt: "What are the most important trends shaping this market right now?" },
  { id: "competitive_landscape",    prompt: "What competitive moves, new entrants or M&A activity are notable?" },
  { id: "regulatory_signals",       prompt: "Any regulatory, compliance or macro risk changes affecting buyers?" },
  { id: "buyer_priorities",         prompt: "What are buyers prioritising this quarter (cost, growth, risk, etc.)?" },
  { id: "opportunity_implications", prompt: "What opportunities does this insight unlock for our team?" },
  { id: "recommended_action",       prompt: "What actions or follow-ups should the team take based on this?" },
  { id: "confidence_level",         prompt: "How confident are you in this assessment (high / medium / low) and why?" },
];

function initials(name) {
  if (!name) return "?";
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase())
    .join("");
}

function colorIndex(name) {
  if (!name) return 0;
  let h = 0;
  for (let i = 0; i < name.length; i += 1) h = (h * 31 + name.charCodeAt(i)) | 0;
  return Math.abs(h) % 5;
}

function formatDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return d.toLocaleDateString([], {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

function formatTime(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function prettifyKey(key = "") {
  return key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function recordTypeMeta(recordType) {
  if (recordType === "market_insight") {
    return { label: "Market insight", icon: "globe", className: "wiki-type-pill wiki-type-pill-insight" };
  }
  return { label: "Client meeting", icon: "briefcase", className: "wiki-type-pill wiki-type-pill-meeting" };
}

function buildConversation(detail) {
  const answers = detail?.answers || {};
  const schema =
    detail?.record_type === "market_insight"
      ? MARKET_INSIGHT_QUESTIONS
      : CLIENT_MEETING_QUESTIONS;
  const used = new Set();
  const turns = [];

  turns.push({
    role: "assistant",
    text:
      detail?.record_type === "market_insight"
        ? "Let's capture this market insight. I'll ask a few quick questions."
        : "Great — let's capture the client context. I'll ask a few quick questions.",
  });
  turns.push({
    role: "assistant",
    text: `Which client is this ${
      detail?.record_type === "market_insight" ? "insight" : "meeting"
    } about?`,
  });
  turns.push({ role: "user", text: detail?.client_name || "—" });

  schema.forEach((q) => {
    const value = answers[q.id];
    if (typeof value === "string" && value.trim().length > 0) {
      turns.push({ role: "assistant", text: q.prompt });
      turns.push({ role: "user", text: value });
      used.add(q.id);
    }
  });

  Object.entries(answers).forEach(([key, value]) => {
    if (used.has(key)) return;
    if (typeof value !== "string" || !value.trim()) return;
    turns.push({ role: "assistant", text: prettifyKey(key) + "?" });
    turns.push({ role: "user", text: value });
  });

  turns.push({
    role: "assistant",
    text:
      detail?.record_type === "market_insight"
        ? "Thanks — the market insight has been saved to the wiki."
        : "Thanks — the meeting has been saved to the client wiki.",
  });
  return turns;
}

function FolderRow({ icon, expanded, label, count, hint, depth, onToggle, onClick, isActive, accent }) {
  return (
    <button
      type="button"
      className={`wiki-tree-row ${isActive ? "is-active" : ""}`}
      style={{ paddingLeft: 8 + depth * 14 }}
      onClick={onClick || onToggle}
    >
      <span className="wiki-tree-chevron" onClick={(e) => { if (onToggle) { e.stopPropagation(); onToggle(); } }}>
        <Icon name={expanded ? "chevronDown" : "chevronRight"} size={11} strokeWidth={2.25} />
      </span>
      <span className={`wiki-tree-icon wiki-tree-icon-${accent || "neutral"}`}>
        <Icon name={icon} size={13} strokeWidth={1.85} />
      </span>
      <span className="wiki-tree-label">{label}</span>
      {hint && <span className="wiki-tree-hint">{hint}</span>}
      {typeof count === "number" && (
        <span className="wiki-tree-count">{count}</span>
      )}
    </button>
  );
}

function FileRow({ record, depth, isActive, onClick }) {
  const meta = recordTypeMeta(record.record_type);
  return (
    <button
      type="button"
      className={`wiki-tree-row wiki-tree-file ${isActive ? "is-active" : ""}`}
      style={{ paddingLeft: 8 + depth * 14 }}
      onClick={onClick}
      title={record.headline || meta.label}
    >
      <span className="wiki-tree-chevron is-empty" aria-hidden="true" />
      <span
        className={`wiki-tree-icon ${
          record.record_type === "market_insight"
            ? "wiki-tree-icon-insight"
            : "wiki-tree-icon-meeting"
        }`}
      >
        <Icon name="fileText" size={13} strokeWidth={1.75} />
      </span>
      <span className="wiki-tree-label wiki-tree-file-label">
        <span className="wiki-tree-file-date">{formatDate(record.timestamp)}</span>
        <span className="wiki-tree-file-type">
          {record.record_type === "market_insight" ? "Insight" : "Meeting"}
        </span>
      </span>
    </button>
  );
}

function ChatReplay({ detail }) {
  const turns = useMemo(() => buildConversation(detail), [detail]);
  const containerRef = useRef(null);

  useEffect(() => {
    if (containerRef.current) {
      containerRef.current.scrollTop = 0;
    }
  }, [detail?.meeting_id]);

  return (
    <div className="wiki-replay-stream" ref={containerRef}>
      <div className="wiki-replay-inner">
        <div className="wiki-replay-meta-banner">
          <Icon name="info" size={12} strokeWidth={2} />
          <span>
            Replay of the original intake on{" "}
            <strong>{formatDate(detail?.timestamp)}</strong>
            {formatTime(detail?.timestamp) ? (
              <> at <strong>{formatTime(detail?.timestamp)}</strong></>
            ) : null}
            .
          </span>
        </div>
        {turns.map((turn, idx) => {
          const isUser = turn.role === "user";
          const isLast =
            idx === turns.length - 1 ||
            turns[idx + 1]?.role !== turn.role;
          return (
            <div
              key={idx}
              className={`message-group ${isUser ? "user" : "assistant"} wiki-replay-group`}
            >
              {!isUser && (
                <div className="chat-avatar assistant-avatar" aria-hidden="true">
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none">
                    <path d="M12 3 L17 12 L12 21 L7 12 Z" fill="currentColor" opacity="0.95" />
                    <circle cx="12" cy="12" r="2" fill="white" />
                  </svg>
                </div>
              )}
              <div className="message-stack">
                <div className="message-sender">
                  {isUser ? "Sales rep" : "Sales Assistant"}
                </div>
                <div
                  className={`chat-bubble ${
                    isUser ? "user-bubble" : "assistant-bubble"
                  } ${isLast ? "last" : ""}`}
                >
                  <div className="chat-text" style={{ whiteSpace: "pre-wrap" }}>
                    {turn.text}
                  </div>
                </div>
              </div>
              {isUser && (
                <div className="chat-avatar user-avatar" aria-hidden="true">
                  <Icon name="user" size={14} strokeWidth={2.25} />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function SummaryPane({ detail }) {
  const summary = detail?.summary_markdown?.trim();
  if (!summary) {
    return (
      <div className="wiki-replay-empty">
        <Icon name="info" size={14} />
        <span>No AI summary available for this record.</span>
      </div>
    );
  }
  return (
    <div className="wiki-replay-summary chat-text markdown-content">
      <ReactMarkdown>{summary}</ReactMarkdown>
    </div>
  );
}

function RawJsonPane({ detail }) {
  const payload = useMemo(() => {
    if (!detail) return "";
    const { meeting_id, client_name, region, timestamp, record_type, answers } = detail;
    return JSON.stringify(
      { meeting_id, client_name, region, timestamp, record_type, answers },
      null,
      2
    );
  }, [detail]);
  return <pre className="wiki-replay-raw">{payload}</pre>;
}

export default function Wiki() {
  const toast = useToast();

  const [tree, setTree] = useState([]);
  const [treeLoading, setTreeLoading] = useState(true);
  const [treeError, setTreeError] = useState(null);
  const [reindexing, setReindexing] = useState(false);
  const [search, setSearch] = useState("");

  const [expandedRegions, setExpandedRegions] = useState({});
  const [expandedClients, setExpandedClients] = useState({});
  const [clientRecords, setClientRecords] = useState({});
  const [loadingClients, setLoadingClients] = useState({});

  const [selectedRecordKey, setSelectedRecordKey] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [tab, setTab] = useState("conversation");

  const loadTree = useCallback(async () => {
    setTreeLoading(true);
    try {
      const data = await apiGet("/api/wiki/tree");
      setTree(Array.isArray(data) ? data : []);
      setTreeError(null);
    } catch (err) {
      console.error("Failed to load wiki tree", err);
      setTree([]);
      setTreeError(err?.message || "Could not reach the backend.");
    } finally {
      setTreeLoading(false);
    }
  }, []);

  const fetchClientRecords = useCallback(async (region, clientName) => {
    const key = `${region}::${clientName}`;
    setLoadingClients((prev) => ({ ...prev, [key]: true }));
    try {
      const params = new URLSearchParams({ region, client_name: clientName });
      const data = await apiGet(`/api/wiki/records?${params.toString()}`);
      setClientRecords((prev) => ({
        ...prev,
        [key]: Array.isArray(data) ? data : [],
      }));
    } catch (err) {
      console.error(err);
      setClientRecords((prev) => ({ ...prev, [key]: [] }));
    } finally {
      setLoadingClients((prev) => ({ ...prev, [key]: false }));
    }
  }, []);

  useEffect(() => {
    loadTree();
  }, [loadTree]);

  useEffect(() => {
    const handleFocus = () => loadTree();
    window.addEventListener("focus", handleFocus);
    return () => window.removeEventListener("focus", handleFocus);
  }, [loadTree]);

  useEffect(() => {
    if (!selectedRecordKey) {
      setDetail(null);
      return;
    }
    const [region, clientName, recordType, recordId] = selectedRecordKey;
    setDetailLoading(true);
    setTab("conversation");
    apiGet(
      `/api/wiki/record/${encodeURIComponent(region)}/${encodeURIComponent(
        clientName
      )}/${encodeURIComponent(recordType)}/${encodeURIComponent(recordId)}`
    )
      .then((data) => setDetail(data))
      .catch((err) => {
        console.error(err);
        toast.push({
          kind: "error",
          title: "Could not load record",
          message: "Try reindexing the wiki and selecting again.",
        });
        setDetail(null);
      })
      .finally(() => setDetailLoading(false));
  }, [selectedRecordKey, toast]);

  // Auto-expand regions/clients matching search
  useEffect(() => {
    const q = search.trim().toLowerCase();
    if (!q) return;
    const nextRegions = {};
    const nextClients = {};
    tree.forEach((region) => {
      const regionMatches = region.region.toLowerCase().includes(q);
      const matchingClients = region.clients.filter((c) =>
        c.name.toLowerCase().includes(q)
      );
      if (regionMatches || matchingClients.length > 0) {
        nextRegions[region.region] = true;
      }
      matchingClients.forEach((c) => {
        nextClients[`${c.region}::${c.name}`] = true;
      });
    });
    setExpandedRegions((prev) => ({ ...prev, ...nextRegions }));
    setExpandedClients((prev) => ({ ...prev, ...nextClients }));
  }, [search, tree]);

  const filteredTree = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return tree;
    return tree
      .map((region) => ({
        ...region,
        clients: region.clients.filter(
          (c) =>
            c.name.toLowerCase().includes(q) ||
            region.region.toLowerCase().includes(q)
        ),
      }))
      .filter(
        (region) =>
          region.clients.length > 0 ||
          region.region.toLowerCase().includes(q)
      );
  }, [tree, search]);

  const toggleRegion = (regionName) => {
    setExpandedRegions((prev) => ({
      ...prev,
      [regionName]: !prev[regionName],
    }));
  };

  const toggleClient = (region, clientName) => {
    const key = `${region}::${clientName}`;
    const willOpen = !expandedClients[key];
    setExpandedClients((prev) => ({ ...prev, [key]: willOpen }));
    if (willOpen && !clientRecords[key]) {
      fetchClientRecords(region, clientName);
    }
  };

  const handleSelectRecord = (record) => {
    setSelectedRecordKey([
      record.region,
      record.client_name,
      record.record_type,
      record.meeting_id,
    ]);
  };

  const closeDetail = () => setSelectedRecordKey(null);

  const handleReindex = async () => {
    setReindexing(true);
    try {
      await apiPost("/api/wiki/rebuild", {});
      try {
        await apiPost("/api/wiki/reindex", {});
      } catch (err) {
        console.warn("Search index rebuild failed (non-fatal):", err);
      }
      const refreshes = [loadTree()];
      Object.entries(clientRecords).forEach(([key]) => {
        const [region, clientName] = key.split("::");
        refreshes.push(fetchClientRecords(region, clientName));
      });
      await Promise.all(refreshes);
      toast.push({
        kind: "success",
        title: "Wiki reindexed",
        message: "Index, log and search index were rebuilt.",
      });
    } catch (err) {
      toast.push({
        kind: "error",
        title: "Reindex failed",
        message: "Check that the API service is running.",
      });
      console.error(err);
    } finally {
      setReindexing(false);
    }
  };

  const breadcrumb = useMemo(() => {
    if (!detail) return null;
    return [
      { icon: "book",     label: "Wiki" },
      { icon: "globe",    label: detail.region },
      { icon: "users",    label: detail.client_name },
      {
        icon: detail.record_type === "market_insight" ? "globe" : "briefcase",
        label: formatDate(detail.timestamp),
      },
    ];
  }, [detail]);

  const totalRecords = useMemo(
    () =>
      tree.reduce(
        (acc, region) => acc + region.meetings_count + region.insights_count,
        0
      ),
    [tree]
  );

  return (
    <div className="page wiki-page wiki-page-explorer">
      <header className="page-header">
        <div className="page-header-text">
          <div className="page-eyebrow">
            <span className="eyebrow-dot" />
            Knowledge base · {totalRecords} records
          </div>
          <h1 className="page-title">Wiki</h1>
          <p className="page-subtitle">
            Browse the wiki as a folder structure. Open any record to replay
            its original intake conversation.
          </p>
        </div>

        <div className="page-actions">
          <button
            className="button-secondary"
            onClick={handleReindex}
            disabled={reindexing}
            title="Rebuild the wiki index, log and full-text search index"
          >
            <span className={reindexing ? "spin" : ""}>
              <Icon name="wand" size={15} strokeWidth={2} />
            </span>
            {reindexing ? "Reindexing…" : "Reindex"}
          </button>
        </div>
      </header>

      <section className="wiki-explorer">
        <aside className="wiki-explorer-sidebar" aria-label="Wiki folder tree">
          <div className="wiki-explorer-search">
            <Icon name="search" size={13} strokeWidth={2} />
            <input
              className="wiki-explorer-search-input"
              placeholder="Search regions, clients…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            {search && (
              <button
                type="button"
                className="wiki-search-clear"
                onClick={() => setSearch("")}
                aria-label="Clear search"
              >
                <Icon name="x" size={11} strokeWidth={2.5} />
              </button>
            )}
          </div>

          <div className="wiki-tree-scroll">
            {treeLoading ? (
              <div className="wiki-tree-loading">
                {Array.from({ length: 6 }).map((_, idx) => (
                  <div
                    key={idx}
                    className="skeleton skeleton-line full"
                    style={{ height: 14, marginBottom: 6, marginLeft: 8 + (idx % 3) * 14 }}
                  />
                ))}
              </div>
            ) : filteredTree.length === 0 ? (
              <div className={`wiki-tree-empty ${treeError ? "is-error" : ""}`}>
                <Icon name={treeError ? "alert" : "search"} size={16} />
                <span>
                  {treeError
                    ? "Couldn't load the wiki. Make sure the backend is running on port 8000, then click Reindex."
                    : search
                    ? "No regions or clients match."
                    : "No data yet — capture an intake to populate the wiki."}
                </span>
              </div>
            ) : (
              <div className="wiki-tree-list">
                {filteredTree.map((region) => {
                  const isRegionOpen = !!expandedRegions[region.region];
                  return (
                    <div key={region.region} className="wiki-tree-region-block">
                      <FolderRow
                        depth={0}
                        icon={isRegionOpen ? "folderOpen" : "folder"}
                        expanded={isRegionOpen}
                        label={region.region}
                        count={region.clients_count}
                        hint={`${region.meetings_count + region.insights_count} files`}
                        accent="region"
                        onToggle={() => toggleRegion(region.region)}
                      />
                      {isRegionOpen &&
                        region.clients.map((client) => {
                          const ckey = `${client.region}::${client.name}`;
                          const isClientOpen = !!expandedClients[ckey];
                          const records = clientRecords[ckey] || [];
                          const isLoadingClient = loadingClients[ckey];
                          return (
                            <div key={ckey} className="wiki-tree-client-block">
                              <FolderRow
                                depth={1}
                                icon={isClientOpen ? "folderOpen" : "folder"}
                                expanded={isClientOpen}
                                label={client.name}
                                count={
                                  client.meetings_count + client.insights_count
                                }
                                accent={`avatar-${colorIndex(client.name)}`}
                                onToggle={() =>
                                  toggleClient(client.region, client.name)
                                }
                              />
                              {isClientOpen && (
                                <div className="wiki-tree-records">
                                  {isLoadingClient ? (
                                    <div className="wiki-tree-records-loading">
                                      <span className="spinner wiki-spinner" />
                                      Loading records…
                                    </div>
                                  ) : records.length === 0 ? (
                                    <div className="wiki-tree-records-empty">
                                      No records yet for this client.
                                    </div>
                                  ) : (
                                    records.map((record) => {
                                      const isActive =
                                        selectedRecordKey?.[3] ===
                                        record.meeting_id;
                                      return (
                                        <FileRow
                                          key={record.meeting_id}
                                          record={record}
                                          depth={2}
                                          isActive={isActive}
                                          onClick={() =>
                                            handleSelectRecord(record)
                                          }
                                        />
                                      );
                                    })
                                  )}
                                </div>
                              )}
                            </div>
                          );
                        })}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </aside>

        <section className="wiki-explorer-main">
          {!detail && !detailLoading ? (
            <div className="wiki-replay-empty-state">
              <div className="wiki-replay-empty-icon">
                <Icon name="fileText" size={26} strokeWidth={1.6} />
              </div>
              <div className="wiki-replay-empty-title">
                Pick a record to replay it
              </div>
              <p className="wiki-replay-empty-desc">
                Open a region in the sidebar, expand a client, then click a
                file to see the original intake conversation, the AI summary
                and the raw JSON.
              </p>
            </div>
          ) : detailLoading || !detail ? (
            <div className="wiki-replay-loading">
              <span className="spinner wiki-spinner-large" />
              Loading record…
            </div>
          ) : (
            <>
              <div className="wiki-replay-header">
                <nav className="wiki-breadcrumb" aria-label="breadcrumb">
                  {breadcrumb.map((crumb, i) => (
                    <span key={i} className="wiki-breadcrumb-item">
                      {i > 0 && (
                        <Icon
                          name="chevronRight"
                          size={11}
                          strokeWidth={2.25}
                          className="wiki-breadcrumb-sep"
                        />
                      )}
                      <Icon name={crumb.icon} size={12} strokeWidth={1.85} />
                      <span>{crumb.label}</span>
                    </span>
                  ))}
                </nav>
                <div className="wiki-replay-header-right">
                  <span className={recordTypeMeta(detail.record_type).className}>
                    <Icon
                      name={recordTypeMeta(detail.record_type).icon}
                      size={11}
                      strokeWidth={2}
                    />
                    {recordTypeMeta(detail.record_type).label}
                  </span>
                  <button
                    type="button"
                    className="icon-button"
                    onClick={closeDetail}
                    aria-label="Close record"
                    title="Close"
                  >
                    <Icon name="x" size={13} strokeWidth={2.25} />
                  </button>
                </div>
              </div>

              <div className="wiki-replay-tabs" role="tablist">
                <button
                  role="tab"
                  aria-selected={tab === "conversation"}
                  className={`wiki-replay-tab ${tab === "conversation" ? "active" : ""}`}
                  onClick={() => setTab("conversation")}
                >
                  <Icon name="chat" size={12} strokeWidth={2} />
                  Conversation
                </button>
                <button
                  role="tab"
                  aria-selected={tab === "summary"}
                  className={`wiki-replay-tab ${tab === "summary" ? "active" : ""}`}
                  onClick={() => setTab("summary")}
                >
                  <Icon name="sparkle" size={12} strokeWidth={2} />
                  Summary
                </button>
                <button
                  role="tab"
                  aria-selected={tab === "json"}
                  className={`wiki-replay-tab ${tab === "json" ? "active" : ""}`}
                  onClick={() => setTab("json")}
                >
                  <Icon name="fileText" size={12} strokeWidth={2} />
                  Raw JSON
                </button>
              </div>

              <div className="wiki-replay-body">
                {tab === "conversation" && <ChatReplay detail={detail} />}
                {tab === "summary" && (
                  <div className="wiki-replay-stream">
                    <div className="wiki-replay-inner">
                      <SummaryPane detail={detail} />
                    </div>
                  </div>
                )}
                {tab === "json" && (
                  <div className="wiki-replay-stream">
                    <div className="wiki-replay-inner">
                      <RawJsonPane detail={detail} />
                    </div>
                  </div>
                )}
              </div>
            </>
          )}
        </section>
      </section>
    </div>
  );
}

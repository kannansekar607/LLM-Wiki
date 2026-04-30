import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ChatPanel from "../components/ChatPanel";
import Icon from "../components/Icon";
import SessionStartModal from "../components/SessionStartModal";
import { useToast } from "../components/Toast";
import { apiGet, apiPost, apiPostStream } from "../api";

export default function Chat() {
  const toast = useToast();
  const [chatMode, setChatMode] = useState("intake");
  const [sessionIntent, setSessionIntent] = useState(null);
  const [clientType, setClientType] = useState("");
  const [clientName, setClientName] = useState("");
  const [intakeMessages, setIntakeMessages] = useState([]);
  const [askMessages, setAskMessages] = useState([]);
  const [input, setInput] = useState("");
  const [clients, setClients] = useState([]);
  const [selectedClientOption, setSelectedClientOption] = useState("");
  const [newClientName, setNewClientName] = useState("");
  const [sessionId, setSessionId] = useState(null);
  const [isStarting, setIsStarting] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  const [expectingClientName, setExpectingClientName] = useState(false);
  const [expectingClientPicker, setExpectingClientPicker] = useState(false);
  const [showStartModal, setShowStartModal] = useState(false);

  const stateRef = useRef({});
  stateRef.current = {
    chatMode,
    sessionId,
    expectingClientName,
    expectingClientPicker,
  };

  useEffect(() => {
    setInput("");
    setIsTyping(false);
  }, [chatMode]);

  const loadClients = useCallback(() => {
    apiGet("/api/clients")
      .then(setClients)
      .catch(() => setClients([]));
  }, []);

  useEffect(() => {
    loadClients();
  }, [loadClients]);

  const syncExpectations = (question) => {
    setExpectingClientName(question?.id === "client_name");
    setExpectingClientPicker(question?.id === "client_picker");
  };

  const isExistingClient = useMemo(
    () => clientType.toLowerCase().includes("exist"),
    [clientType]
  );

  // ── Full state reset helpers ──────────────────────────────────────────────
  const resetIntakeState = useCallback(() => {
    setSessionId(null);
    setSessionIntent(null);
    setClientName("");
    setClientType("");
    setSelectedClientOption("");
    setNewClientName("");
    setInput("");
    setIsTyping(false);
    syncExpectations(null);
  }, []);

  const handleResetIntake = useCallback(() => {
    resetIntakeState();
    setIntakeMessages([]);
    toast.push({
      kind: "info",
      title: "Session reset",
      message: "Start a new session whenever you're ready.",
    });
  }, [resetIntakeState, toast]);

  const handleResetAsk = useCallback(() => {
    setAskMessages([]);
    setInput("");
    setIsTyping(false);
    toast.push({ kind: "info", title: "Conversation cleared" });
  }, [toast]);

  // ── Begin intake (now triggered after modal selection) ────────────────────
  const startSession = useCallback(
    async ({ intent, client_type }) => {
      try {
        setIsStarting(true);
        const payload = { intent, client_type: client_type || null };
        const response = await apiPost("/api/intake/start", payload);
        setSessionId(response.session_id);
        setSessionIntent(intent);
        setClientType(client_type || "");
        syncExpectations(response.question);
        setClientName("");
        setSelectedClientOption("");
        setNewClientName("");

        const introText =
          intent === "market_insight"
            ? "Let's capture this market insight. I'll ask a few quick questions."
            : "Great — let's capture the client context. I'll ask a few quick questions.";

        setIntakeMessages([
          { role: "assistant", text: introText, timestamp: new Date() },
          {
            role: "assistant",
            text: response.question.prompt,
            timestamp: new Date(),
          },
        ]);
        setShowStartModal(false);
        toast.push({
          kind: "success",
          title: intent === "market_insight" ? "Insight session started" : "Intake session started",
          message: "Answer each question — the assistant structures the data automatically.",
        });
      } catch (err) {
        toast.push({
          kind: "error",
          title: "Could not start session",
          message: "Check that the API service is running.",
        });
        console.error(err);
      } finally {
        setIsStarting(false);
      }
    },
    [toast]
  );

  const handleBeginSession = useCallback(() => {
    setShowStartModal(true);
  }, []);

  // ── Send message ──────────────────────────────────────────────────────────
  const sendMessage = useCallback(
    async (messageText) => {
      const userMessage = messageText.trim();
      if (!userMessage) return;

      const {
        chatMode: mode,
        sessionId: sid,
        expectingClientName: expName,
        expectingClientPicker: expPicker,
      } = stateRef.current;

      const ts = new Date();
      if (mode === "intake") {
        setIntakeMessages((prev) => [...prev, { role: "user", text: userMessage, timestamp: ts }]);
      } else {
        setAskMessages((prev) => [...prev, { role: "user", text: userMessage, timestamp: ts }]);
      }
      setInput("");

      if (mode === "intake") {
        if (!sid) return;
        if (expName || expPicker) setClientName(userMessage);

        try {
          setIsTyping(true);
          const response = await apiPost("/api/intake/next", {
            session_id: sid,
            answer: userMessage,
          });
          if (response.completed) {
            const completionText =
              sessionIntent === "market_insight"
                ? "Thanks — the market insight has been saved to the wiki."
                : "Thanks — the meeting has been saved to the client wiki.";
            setIntakeMessages((prev) => [
              ...prev,
              { role: "assistant", text: completionText, timestamp: new Date() },
            ]);
            setSessionId(null);
            syncExpectations(null);
            loadClients();
            toast.push({
              kind: "success",
              title: sessionIntent === "market_insight" ? "Insight saved" : "Meeting saved",
              message: "Now searchable in Ask Wiki.",
            });
          } else {
            syncExpectations(response.question);
            setIntakeMessages((prev) => [
              ...prev,
              { role: "assistant", text: response.question.prompt, timestamp: new Date() },
            ]);
          }
        } catch (err) {
          toast.push({
            kind: "error",
            title: "Could not save response",
            message: "Check the API and try again.",
          });
          console.error(err);
        } finally {
          setIsTyping(false);
        }
      } else {
        try {
          setIsTyping(true);
          const response = await apiPostStream("/api/wiki/query/stream", {
            question: userMessage,
            client_name: null,
          });

          const reader = response.body.getReader();
          const decoder = new TextDecoder();
          const streamId =
            typeof crypto !== "undefined" && crypto.randomUUID
              ? crypto.randomUUID()
              : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
          let accumulated = "";
          let hasStarted = false;

          const ensureMessage = () => {
            if (hasStarted) return;
            hasStarted = true;
            setAskMessages((prev) => [
              ...prev,
              {
                id: streamId,
                role: "assistant",
                text: "",
                format: "markdown",
                timestamp: new Date(),
              },
            ]);
            setIsTyping(false);
          };

          while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            if (!value) continue;
            ensureMessage();
            accumulated += decoder.decode(value, { stream: true });
            setAskMessages((prev) =>
              prev.map((msg) => (msg.id === streamId ? { ...msg, text: accumulated } : msg))
            );
          }
          const tail = decoder.decode();
          if (tail) {
            ensureMessage();
            accumulated += tail;
            setAskMessages((prev) =>
              prev.map((msg) => (msg.id === streamId ? { ...msg, text: accumulated } : msg))
            );
          }

          if (!hasStarted) {
            setAskMessages((prev) => [
              ...prev,
              {
                role: "assistant",
                text: "No response received.",
                format: "markdown",
                timestamp: new Date(),
              },
            ]);
          }
        } catch (err) {
          toast.push({
            kind: "error",
            title: "Wiki query failed",
            message: "Check the API and try again.",
          });
          console.error(err);
        } finally {
          setIsTyping(false);
        }
      }
    },
    [toast, sessionIntent, loadClients]
  );

  const handleSend = useCallback(() => sendMessage(input), [input, sendMessage]);
  const handleQuickSend = useCallback((value) => sendMessage(value), [sendMessage]);

  const handleClientSelect = useCallback(() => {
    if (!selectedClientOption) return;
    handleQuickSend(selectedClientOption);
  }, [selectedClientOption, handleQuickSend]);

  const handleClientPickerSubmit = useCallback(() => {
    const trimmed = newClientName.trim();
    const value = selectedClientOption || trimmed;
    if (!value) return;
    handleQuickSend(value);
  }, [selectedClientOption, newClientName, handleQuickSend]);

  // ── Action area (chips / dropdown shown instead of free typing) ───────────
  const actionArea = useMemo(() => {
    if (chatMode !== "intake" || !sessionId) return null;

    if (expectingClientPicker) {
      const canSubmit = Boolean(selectedClientOption || newClientName.trim());
      return (
        <div className="quick-replies">
          <span className="quick-replies-label">
            Pick an existing client or enter a new one
          </span>
          <div className="picker-grid">
            <div className="picker-field">
              <label className="picker-label">Existing clients</label>
              <select
                className="select"
                value={selectedClientOption}
                onChange={(e) => {
                  setSelectedClientOption(e.target.value);
                  if (e.target.value) setNewClientName("");
                }}
              >
                <option value="">Choose a client…</option>
                {clients.map((client) => (
                  <option
                    key={`${client.region}-${client.name}`}
                    value={client.name}
                  >
                    {client.name} · {client.region}
                  </option>
                ))}
              </select>
            </div>
            <div className="picker-or">or</div>
            <div className="picker-field">
              <label className="picker-label">New client</label>
              <input
                className="input"
                value={newClientName}
                onChange={(e) => {
                  setNewClientName(e.target.value);
                  if (e.target.value) setSelectedClientOption("");
                }}
                placeholder="Type a new client name…"
              />
            </div>
          </div>
          <div className="picker-submit-row">
            <button
              className="button-primary"
              onClick={handleClientPickerSubmit}
              disabled={!canSubmit}
            >
              Continue
              <Icon name="arrowRight" size={14} strokeWidth={2.5} />
            </button>
          </div>
        </div>
      );
    }

    if (expectingClientName && isExistingClient) {
      return (
        <div className="quick-replies">
          <span className="quick-replies-label">Pick an existing client</span>
          <div className="client-select-row">
            <select
              className="select"
              value={selectedClientOption}
              onChange={(e) => setSelectedClientOption(e.target.value)}
            >
              <option value="">Choose a client…</option>
              {clients.map((client) => (
                <option
                  key={`${client.region}-${client.name}`}
                  value={client.name}
                >
                  {client.name} · {client.region}
                </option>
              ))}
            </select>
            <button
              className="button-primary send-client-btn"
              onClick={handleClientSelect}
              disabled={!selectedClientOption}
            >
              Confirm
              <Icon name="arrowRight" size={14} strokeWidth={2.5} />
            </button>
          </div>
        </div>
      );
    }

    return null;
  }, [
    chatMode,
    sessionId,
    expectingClientName,
    expectingClientPicker,
    isExistingClient,
    clients,
    selectedClientOption,
    newClientName,
    handleClientSelect,
    handleClientPickerSubmit,
  ]);

  const messages = chatMode === "intake" ? intakeMessages : askMessages;

  const inputLocked =
    (chatMode === "intake" && !sessionId) ||
    (chatMode === "intake" && !!actionArea);

  const lockReason =
    !sessionId && chatMode === "intake"
      ? "begin-session"
      : actionArea
      ? "select-option"
      : null;

  return (
    <div className="chat-page">
      <div className="chat-page-topbar">
        <div className="chat-page-title-area">
          <h1 className="page-title chat-page-heading">Sales Workspace</h1>
          <p className="page-subtitle chat-page-desc">
            Capture meetings, log market insights, or query the client knowledge base.
          </p>
        </div>

        <div className="chat-mode-switcher" role="tablist" aria-label="Chat mode">
          <button
            role="tab"
            aria-selected={chatMode === "intake"}
            className={`mode-tab ${chatMode === "intake" ? "active" : ""}`}
            onClick={() => setChatMode("intake")}
          >
            <Icon name="briefcase" size={14} strokeWidth={2} />
            Intake
          </button>
          <button
            role="tab"
            aria-selected={chatMode === "ask"}
            className={`mode-tab ${chatMode === "ask" ? "active" : ""}`}
            onClick={() => setChatMode("ask")}
          >
            <Icon name="search" size={14} strokeWidth={2} />
            Ask Wiki
          </button>
        </div>
      </div>

      <div className="chat-workspace-full">
        <ChatPanel
          messages={messages}
          input={input}
          onInputChange={setInput}
          onSend={handleSend}
          actionArea={actionArea}
          isTyping={isTyping}
          chatMode={chatMode}
          sessionIntent={sessionIntent}
          inputLocked={inputLocked}
          lockReason={lockReason}
          onBeginSession={handleBeginSession}
          isStarting={isStarting}
          onReset={chatMode === "intake" ? handleResetIntake : handleResetAsk}
          placeholder={
            chatMode === "intake"
              ? "Share your response…"
              : "Ask the client wiki a question…"
          }
        />
      </div>

      <SessionStartModal
        open={showStartModal}
        onClose={() => setShowStartModal(false)}
        onConfirm={startSession}
        isStarting={isStarting}
      />
    </div>
  );
}

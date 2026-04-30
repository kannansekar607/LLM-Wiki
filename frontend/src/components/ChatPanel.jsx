import { useEffect, useRef, useState, useCallback, useMemo } from "react";
import ReactMarkdown from "react-markdown";
import Icon from "./Icon";

function formatTime(date) {
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function formatDateLabel(date) {
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const msgDate = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  const diff = (today - msgDate) / (1000 * 60 * 60 * 24);
  if (diff === 0) return "Today";
  if (diff === 1) return "Yesterday";
  return date.toLocaleDateString([], { month: "long", day: "numeric" });
}

function groupMessages(messages) {
  const groups = [];
  let lastDate = null;
  let lastRole = null;
  let currentGroup = null;

  messages.forEach((msg, idx) => {
    const ts = msg.timestamp;
    const dateLabel = formatDateLabel(ts);

    if (dateLabel !== lastDate) {
      if (currentGroup) groups.push(currentGroup);
      groups.push({ type: "date-separator", label: dateLabel });
      currentGroup = null;
      lastDate = dateLabel;
      lastRole = null;
    }

    if (msg.role !== lastRole || !currentGroup) {
      if (currentGroup) groups.push(currentGroup);
      currentGroup = { type: "message-group", role: msg.role, messages: [] };
      lastRole = msg.role;
    }

    currentGroup.messages.push({ ...msg, idx, time: formatTime(ts) });
  });

  if (currentGroup) groups.push(currentGroup);
  return groups;
}

function AssistantAvatar() {
  return (
    <div className="chat-avatar assistant-avatar" aria-hidden="true">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none">
        <path d="M12 3 L17 12 L12 21 L7 12 Z" fill="currentColor" opacity="0.95" />
        <circle cx="12" cy="12" r="2" fill="white" />
      </svg>
    </div>
  );
}

function UserAvatar() {
  return (
    <div className="chat-avatar user-avatar" aria-hidden="true">
      <Icon name="user" size={14} strokeWidth={2.25} />
    </div>
  );
}

function TypingIndicator() {
  return (
    <div className="message-group assistant">
      <AssistantAvatar />
      <div className="message-stack">
        <div className="message-sender">Sales Assistant</div>
        <div className="chat-bubble assistant-bubble last typing-bubble">
          <div className="typing-dots">
            <span /><span /><span />
          </div>
        </div>
      </div>
    </div>
  );
}

function MessageGroup({ group }) {
  const isUser = group.role === "user";
  return (
    <div className={`message-group ${isUser ? "user" : "assistant"}`}>
      {!isUser && <AssistantAvatar />}
      <div className="message-stack">
        <div className="message-sender">{isUser ? "You" : "Sales Assistant"}</div>
        {group.messages.map((msg, i) => {
          const isLast = i === group.messages.length - 1;
          return (
            <div
              key={msg.idx}
              className={`chat-bubble ${isUser ? "user-bubble" : "assistant-bubble"} ${isLast ? "last" : ""}`}
            >
              {msg.format === "markdown" ? (
                <div className="chat-text markdown-content">
                  <ReactMarkdown>{msg.text}</ReactMarkdown>
                </div>
              ) : (
                <div className="chat-text">{msg.text}</div>
              )}
              {isLast && <div className="message-time">{msg.time}</div>}
            </div>
          );
        })}
      </div>
      {isUser && <UserAvatar />}
    </div>
  );
}

export default function ChatPanel({
  messages,
  input,
  onInputChange,
  onSend,
  placeholder = "Type your response…",
  actionArea = null,
  isTyping = false,
  chatMode = "intake",
  sessionIntent = null,    // "client_meeting" | "market_insight" | null
  inputLocked = false,
  lockReason = null,       // "begin-session" | "select-option" | null
  onBeginSession,
  isStarting = false,
  onReset,                 // callback to clear/restart the session
}) {
  const messagesEndRef = useRef(null);
  const messagesContainerRef = useRef(null);
  const textareaRef = useRef(null);
  const [isAtBottom, setIsAtBottom] = useState(true);
  const [showScrollBtn, setShowScrollBtn] = useState(false);
  const [isFocused, setIsFocused] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);

  const groups = useMemo(() => groupMessages(messages), [messages]);

  const scrollToBottom = useCallback((behavior = "smooth") => {
    messagesEndRef.current?.scrollIntoView({ behavior });
  }, []);

  const handleScroll = useCallback(() => {
    const el = messagesContainerRef.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 60;
    setIsAtBottom(atBottom);
    setShowScrollBtn(!atBottom);
  }, []);

  useEffect(() => {
    if (isAtBottom) scrollToBottom();
  }, [messages, isTyping, isAtBottom, scrollToBottom]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [input]);

  // Cancel confirm-reset when mode changes
  useEffect(() => {
    setConfirmReset(false);
  }, [chatMode]);

  const handleKeyDown = useCallback(
    (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        if (input.trim() && !inputLocked) onSend();
      }
    },
    [input, onSend, inputLocked]
  );

  const handleResetClick = () => {
    if (confirmReset) {
      setConfirmReset(false);
      onReset?.();
    } else {
      setConfirmReset(true);
      // Auto-cancel the confirm state after 4 seconds
      setTimeout(() => setConfirmReset(false), 4000);
    }
  };

  const isEmpty = messages.length === 0;
  const canSend = input.trim().length > 0 && !inputLocked;
  // Show reset button when there's conversation history or an active session
  const showReset = messages.length > 0 || (chatMode === "intake" && lockReason !== "begin-session");
  const isSessionCompleted = chatMode === "intake" && messages.length > 0 && lockReason === "begin-session";

  return (
    // flex: 1 ensures this fills all remaining height in chat-workspace-full,
    // so the input bar is always pinned to the bottom of the viewport.
    <div className="chat-panel">
      {/* ── Header ── */}
      <div className="chat-panel-header">
        <div className="chat-panel-header-left">
          <div className="chat-panel-icon">
            <Icon
              name={
                chatMode === "ask"
                  ? "search"
                  : sessionIntent === "market_insight"
                  ? "globe"
                  : "briefcase"
              }
              size={16}
              strokeWidth={2}
            />
          </div>
          <div>
            <div className="chat-panel-title">
              {chatMode === "ask"
                ? "Wiki Query"
                : sessionIntent === "market_insight"
                ? "Market Insight Intake"
                : "Meeting Intake"}
            </div>
            <div className="chat-panel-subtitle">
              {isTyping ? (
                <span className="typing-status">
                  <span className="typing-dot-status" />
                  Sales Assistant is typing…
                </span>
              ) : chatMode === "ask" ? (
                "Ask anything about your clients"
              ) : sessionIntent === "market_insight" ? (
                "AI-guided market intelligence capture"
              ) : (
                "AI-guided meeting capture"
              )}
            </div>
          </div>
        </div>

        <div className="chat-panel-header-right">
          {/* Restart / Reset button */}
          {showReset && (
            <button
              className={`restart-btn ${confirmReset ? "restart-btn-confirm" : ""}`}
              onClick={handleResetClick}
              title={confirmReset ? "Click again to confirm reset" : chatMode === "intake" ? "Restart intake session" : "Clear conversation"}
            >
              {confirmReset ? (
                <>
                  <Icon name="alert" size={13} strokeWidth={2.25} />
                  Confirm reset?
                </>
              ) : (
                <>
                  <Icon name="refresh" size={13} strokeWidth={2.25} />
                  {chatMode === "intake"
                    ? isSessionCompleted ? "New session" : "Restart"
                    : "Clear chat"}
                </>
              )}
            </button>
          )}

          <span className={`status-pill ${lockReason === "begin-session" ? "status-pill-idle" : "status-pill-online"}`}>
            <span className="pulse-dot" />
            {lockReason === "begin-session" ? "Idle" : "Live"}
          </span>
        </div>
      </div>

      {/* ── Messages area ── */}
      <div
        className="chat-messages-area"
        ref={messagesContainerRef}
        onScroll={handleScroll}
      >
        {isEmpty && chatMode === "intake" && lockReason === "begin-session" ? (
          /* Intake: Begin Session CTA */
          <div className="chat-empty-state">
            <div className="session-cta-card">
              <div className="session-cta-icon">
                <Icon name="bolt" size={26} strokeWidth={1.75} />
              </div>
              <div className="session-cta-title">Ready to start a session?</div>
              <p className="session-cta-desc">
                Pick whether you're capturing a client meeting or logging a market insight —
                we'll guide you through the rest with structured questions.
              </p>
              <ul className="session-cta-steps">
                <li><Icon name="check" size={13} strokeWidth={2.5} /> Choose Client Meeting or Market Insight</li>
                <li><Icon name="check" size={13} strokeWidth={2.5} /> Answer a few guided questions</li>
                <li><Icon name="check" size={13} strokeWidth={2.5} /> Saved to the searchable wiki</li>
              </ul>
              <button
                className="button-primary session-cta-btn"
                onClick={onBeginSession}
                disabled={isStarting}
              >
                {isStarting ? (
                  <><span className="spinner" /> Starting…</>
                ) : (
                  <><Icon name="bolt" size={15} strokeWidth={2.25} /> Begin session</>
                )}
              </button>
            </div>
          </div>
        ) : isEmpty && chatMode === "ask" ? (
          /* Ask Wiki: empty state */
          <div className="chat-empty-state">
            <div className="empty-icon">
              <Icon name="search" size={28} strokeWidth={1.5} />
            </div>
            <div className="empty-title">Ask the client wiki</div>
            <div className="empty-subtitle">
              Type a question below. The assistant searches across all captured
              meeting notes to give you a sourced answer.
            </div>
          </div>
        ) : (
          /* Message list */
          <div className="chat-messages-inner">
            {/* After a completed intake session, show a "Start new session" inline prompt */}
            {isSessionCompleted && messages.length > 0 && (
              <div className="session-completed-banner">
                <Icon name="check" size={14} strokeWidth={2.5} />
                <span>Session complete — meeting saved to the wiki.</span>
                <button className="button-primary btn-sm" onClick={onBeginSession} disabled={isStarting}>
                  {isStarting ? <><span className="spinner" /> Starting…</> : <><Icon name="bolt" size={13} /> New session</>}
                </button>
              </div>
            )}
            {groups.map((group, gi) =>
              group.type === "date-separator" ? (
                <div key={`sep-${gi}`} className="date-separator">
                  <span>{group.label}</span>
                </div>
              ) : (
                <MessageGroup key={`grp-${gi}`} group={group} />
              )
            )}
            {isTyping && <TypingIndicator />}
            <div ref={messagesEndRef} />
          </div>
        )}

        {showScrollBtn && (
          <div className="scroll-btn-wrapper">
            <button
              className="scroll-to-bottom-btn"
              onClick={() => { scrollToBottom(); setShowScrollBtn(false); }}
              aria-label="Scroll to latest"
            >
              <Icon name="arrowDown" size={14} strokeWidth={2.5} />
              Latest
            </button>
          </div>
        )}
      </div>

      {/* ── Action chips / dropdown ── */}
      {actionArea && (
        <>
          {inputLocked && lockReason !== "begin-session" && (
            <div className="options-hint-bar">
              <span className="options-hint-icon">
                <Icon name="arrowDown" size={13} strokeWidth={2.25} />
              </span>
              <span className="options-hint-text">Select an option below to continue</span>
            </div>
          )}
          <div className="chat-suggestions-area">
            {actionArea}
          </div>
        </>
      )}

      {/* ── Input area ── */}
      <div className={`chat-input-area ${!inputLocked && isFocused ? "focused" : ""} ${inputLocked ? "is-locked" : ""}`}>
        {inputLocked ? null : (
          <>
            <div className="chat-input-shell">
              <textarea
                ref={textareaRef}
                className="chat-textarea"
                value={input}
                onChange={(e) => onInputChange(e.target.value)}
                onKeyDown={handleKeyDown}
                onFocus={() => setIsFocused(true)}
                onBlur={() => setIsFocused(false)}
                placeholder={placeholder}
                rows={1}
                aria-label="Message"
              />
              <button
                className={`send-button ${canSend ? "active" : ""}`}
                onClick={onSend}
                disabled={!canSend}
                aria-label="Send message"
                title="Send (Enter)"
              >
                <Icon name="send" size={16} strokeWidth={2.25} />
              </button>
            </div>
            <div className="chat-input-footer">
              <span className="chat-input-hint">
                <kbd>Enter</kbd> to send · <kbd>Shift</kbd>+<kbd>Enter</kbd> for newline
              </span>
              <span className="chat-input-counter">
                {input.length > 0 ? `${input.length} chars` : ""}
              </span>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

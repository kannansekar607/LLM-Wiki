import { useEffect, useState } from "react";
import Icon from "./Icon";

const INTENT_OPTIONS = [
  {
    id: "client_meeting",
    label: "Client Meeting",
    description: "Capture a structured meeting summary for a specific client.",
    icon: "briefcase",
    accent: "indigo",
  },
  {
    id: "market_insight",
    label: "Market Insight",
    description: "Log market-level intelligence — trends, competitors, regulatory shifts.",
    icon: "globe",
    accent: "violet",
  },
];

const CLIENT_TYPE_OPTIONS = [
  {
    id: "new",
    label: "New Client",
    description: "First-time engagement — we'll capture their region first.",
    icon: "plus",
    accent: "emerald",
  },
  {
    id: "existing",
    label: "Existing Client",
    description: "Pick a client from the wiki and continue with their history.",
    icon: "users",
    accent: "indigo",
  },
];

export default function SessionStartModal({
  open,
  onClose,
  onConfirm,
  isStarting = false,
}) {
  const [step, setStep] = useState("intent");
  const [intent, setIntent] = useState(null);

  useEffect(() => {
    if (!open) {
      setStep("intent");
      setIntent(null);
    }
  }, [open]);

  if (!open) return null;

  const handleIntent = (chosenIntent) => {
    setIntent(chosenIntent);
    if (chosenIntent === "market_insight") {
      onConfirm({ intent: "market_insight", client_type: null });
      return;
    }
    setStep("client_type");
  };

  const handleClientType = (clientType) => {
    onConfirm({ intent: "client_meeting", client_type: clientType });
  };

  const handleBackdropClick = (e) => {
    if (e.target === e.currentTarget && !isStarting) onClose?.();
  };

  const isIntentStep = step === "intent";
  const stepTitle = isIntentStep
    ? "What would you like to capture?"
    : "Is this a new or existing client?";
  const stepSubtitle = isIntentStep
    ? "Choose the type of session to begin."
    : "Pick the option that fits — we'll guide you from there.";

  const options = isIntentStep ? INTENT_OPTIONS : CLIENT_TYPE_OPTIONS;
  const onSelect = isIntentStep ? handleIntent : handleClientType;

  return (
    <div
      className="modal-backdrop"
      onClick={handleBackdropClick}
      role="dialog"
      aria-modal="true"
      aria-labelledby="session-modal-title"
    >
      <div className="modal-card">
        <div className="modal-header">
          <div className="modal-step-indicator">
            <span className={`step-dot ${isIntentStep ? "active" : "done"}`} />
            <span className="step-line" />
            <span className={`step-dot ${!isIntentStep ? "active" : ""}`} />
          </div>
          <button
            className="modal-close"
            onClick={onClose}
            disabled={isStarting}
            aria-label="Close"
          >
            <Icon name="x" size={16} strokeWidth={2.25} />
          </button>
        </div>

        <div className="modal-title-block">
          <h2 id="session-modal-title" className="modal-title">{stepTitle}</h2>
          <p className="modal-subtitle">{stepSubtitle}</p>
        </div>

        <div className="modal-options">
          {options.map((opt) => (
            <button
              key={opt.id}
              className={`modal-option modal-option-${opt.accent}`}
              onClick={() => onSelect(opt.id)}
              disabled={isStarting}
            >
              <div className="modal-option-icon">
                <Icon name={opt.icon} size={20} strokeWidth={1.9} />
              </div>
              <div className="modal-option-body">
                <div className="modal-option-label">{opt.label}</div>
                <div className="modal-option-desc">{opt.description}</div>
              </div>
              <div className="modal-option-arrow">
                <Icon name="arrowRight" size={16} strokeWidth={2.25} />
              </div>
            </button>
          ))}
        </div>

        {!isIntentStep && (
          <div className="modal-footer">
            <button
              className="modal-back-btn"
              onClick={() => setStep("intent")}
              disabled={isStarting}
            >
              <Icon name="arrowLeft" size={14} strokeWidth={2} />
              Back
            </button>
            <span className="modal-meta">
              Selected: <strong>Client Meeting</strong>
            </span>
          </div>
        )}

        {isStarting && (
          <div className="modal-loading-overlay">
            <span className="spinner" />
            <span>Starting session…</span>
          </div>
        )}
      </div>
    </div>
  );
}

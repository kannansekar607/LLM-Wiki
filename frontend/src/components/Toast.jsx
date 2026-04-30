import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import Icon from "./Icon";

const ToastCtx = createContext({ push: () => {}, dismiss: () => {} });

export function useToast() {
  return useContext(ToastCtx);
}

const ICON_BY_KIND = {
  success: "check",
  error: "alert",
  info: "info",
};

function ToastItem({ toast, onDismiss }) {
  const timer = useRef(null);

  useEffect(() => {
    if (toast.duration === Infinity) return;
    timer.current = setTimeout(() => onDismiss(toast.id), toast.duration ?? 4500);
    return () => clearTimeout(timer.current);
  }, [toast, onDismiss]);

  return (
    <div className={`toast toast-${toast.kind || "info"}`} role="status">
      <div className="toast-icon">
        <Icon name={ICON_BY_KIND[toast.kind] || "info"} size={16} strokeWidth={2.25} />
      </div>
      <div className="toast-body">
        {toast.title ? <div className="toast-title">{toast.title}</div> : null}
        {toast.message ? <div className="toast-message">{toast.message}</div> : null}
      </div>
      <button
        className="toast-dismiss"
        onClick={() => onDismiss(toast.id)}
        aria-label="Dismiss notification"
      >
        <Icon name="x" size={14} strokeWidth={2.25} />
      </button>
    </div>
  );
}

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const dismiss = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const push = useCallback((toast) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    setToasts((prev) => [...prev, { id, kind: "info", ...toast }]);
    return id;
  }, []);

  return (
    <ToastCtx.Provider value={{ push, dismiss }}>
      {children}
      <div className="toast-stack" aria-live="polite" aria-atomic="false">
        {toasts.map((t) => (
          <ToastItem key={t.id} toast={t} onDismiss={dismiss} />
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import Sidebar from "./components/Sidebar";
import Dashboard from "./pages/Dashboard";
import Chat from "./pages/Chat";
import Wiki from "./pages/Wiki";
import { ToastProvider } from "./components/Toast";

function AppContent() {
  const location = useLocation();
  const isChat = location.pathname === "/chat";
  return (
    <main className={`app-main ${isChat ? "is-chat" : ""}`}>
      <Routes>
        <Route path="/" element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/chat" element={<Chat />} />
        <Route path="/wiki" element={<Wiki />} />
      </Routes>
    </main>
  );
}

export default function App() {
  return (
    <ToastProvider>
      <div className="app-shell">
        <Sidebar />
        <AppContent />
      </div>
    </ToastProvider>
  );
}

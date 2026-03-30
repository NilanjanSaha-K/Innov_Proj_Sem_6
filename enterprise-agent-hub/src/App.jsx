import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ChatProvider } from "./context/ChatContext";
import Login from "./pages/Login";
import Layout from "./components/Layout";
import Chat from "./pages/Chat";
import Analytics from "./pages/Analytics";
import CompanyDashboard from "./pages/CompanyDashboard";
import CreateUser from "./pages/CreateUser";
import UploadKnowledge from "./pages/UploadKnowledge";
import BrandCollaborationForm from "./pages/BrandCollaborationForm";
import PlatformAdminDashboard from "./pages/PlatformAdminDashboard";
import BrandCollaborations from "./pages/BrandCollaborations";

// Regular user guard
const ProtectedRoute = ({ children }) => {
  const { user, role, loading } = useAuth();
  if (loading) return <div className="p-10">Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  // Platform admins get their own dedicated page
  if (role === "PLATFORM_ADMIN") return <Navigate to="/platform" replace />;
  return children;
};

// Platform Admin guard – rejects non-platform admins
const PlatformRoute = ({ children }) => {
  const { user, role, loading } = useAuth();
  if (loading) return <div className="p-10">Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (role !== "PLATFORM_ADMIN") return <Navigate to="/" replace />;
  return children;
};

function App() {
  return (
    <AuthProvider>
      <ChatProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/bc_form" element={<BrandCollaborationForm />} />

            {/* Platform Admin's exclusive dashboard */}
            <Route
              path="/platform"
              element={<PlatformRoute><PlatformAdminDashboard /></PlatformRoute>}
            />

            {/* Regular authenticated users */}
            <Route element={<ProtectedRoute><Layout /></ProtectedRoute>}>
              <Route path="/" element={<Chat />} />
              <Route path="/chat/:sessionId" element={<Chat />} />
              <Route path="/dashboard" element={<CompanyDashboard />} />
              <Route path="/analytics" element={<Analytics />} />
              <Route path="/admin/create-user" element={<CreateUser />} />
              <Route path="/admin/knowledge" element={<UploadKnowledge />} />
              <Route path="/admin/collaborations" element={<BrandCollaborations />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </ChatProvider>
    </AuthProvider>
  );
}

export default App;
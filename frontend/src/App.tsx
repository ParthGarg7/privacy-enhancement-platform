// Root component: provides auth context and shows either the login page or the dashboard.
import { AuthProvider, useAuth } from "./context/AuthContext";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";

function Gate() {
  const { user, loading } = useAuth();
  if (loading) return <div className="placeholder">Loading…</div>;
  return user ? <Dashboard /> : <Login />;
}

export default function App() {
  return (
    <AuthProvider>
      <Gate />
    </AuthProvider>
  );
}

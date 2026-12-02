// Root component: provides auth context and shows login, or the mode page that matches the
// signed-in user's domain (hospital -> Mode 1, university -> Mode 2, banking -> Mode 3).
import { AuthProvider, useAuth } from "./context/AuthContext";
import LandingFlow from "./pages/LandingFlow";
import Dashboard from "./pages/Dashboard";
import SharingWorkflow from "./pages/SharingWorkflow";
import SyntheticData from "./pages/SyntheticData";

function Gate() {
  const { user, loading } = useAuth();
  if (loading) return <div className="placeholder">Loading…</div>;
  if (!user) return <LandingFlow />;

  // Each demo domain showcases one mode.
  switch (user.domain_type) {
    case "university":
      return <SharingWorkflow />;
    case "banking":
      return <SyntheticData />;
    case "hospital":
    default:
      return <Dashboard />;
  }
}

export default function App() {
  return (
    <AuthProvider>
      <Gate />
    </AuthProvider>
  );
}

import { useEffect, useState } from "react";

// Placeholder root component for the scaffold.
// Real pages (Login, Dashboard, the three modes, Admin) land in later commits.
// For now this just confirms the frontend builds and can reach the backend health check.
function App() {
  const [apiStatus, setApiStatus] = useState<string>("checking...");

  useEffect(() => {
    // The Vite dev server proxies /api -> http://localhost:8000
    fetch("/api/health")
      .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then((data) => setApiStatus(data.status ?? "unknown"))
      .catch(() => setApiStatus("backend not reachable (is it running?)"));
  }, []);

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem", maxWidth: 720 }}>
      <h1>AI Privacy Enhancement Platform</h1>
      <p>Frontend scaffold is running.</p>
      <p>
        Backend health: <strong>{apiStatus}</strong>
      </p>
      <p style={{ color: "#666" }}>
        Pages for login, the three privacy modes, and the admin panel will appear here as the
        project progresses.
      </p>
    </main>
  );
}

export default App;

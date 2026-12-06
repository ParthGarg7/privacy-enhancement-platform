// Main Mode 1 demo page: pick a record and see it rendered through the privacy pipeline
// for the signed-in role. The same record shown to different roles looks different.
import { useEffect, useState } from "react";
import Layout from "../components/Layout";
import AccessControl from "./AccessControl";
import { useAuth } from "../context/AuthContext";
import {
  getDatasets,
  getRecords,
  viewRecord,
} from "../api/client";
import type { Dataset, RecordSummary, RecordView } from "../api/client";

const DECISION_LABEL: Record<string, string> = {
  allow: "Shown",
  mask: "Masked",
  restrict: "Restricted",
  deny: "No access",
};

export default function Dashboard() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [records, setRecords] = useState<RecordSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [view, setView] = useState<RecordView | null>(null);
  const [loading, setLoading] = useState(false);
  const { user } = useAuth();
  const isAdmin = !!user?.roles.some((r) => r.toLowerCase().includes("admin"));
  const [adminView, setAdminView] = useState(false);

  // Load datasets, then the first dataset's records.
  useEffect(() => {
    getDatasets().then((ds) => {
      setDatasets(ds);
      if (ds[0]) getRecords(ds[0].id).then(setRecords);
    });
  }, []);

  // A self-service login (e.g. Patient) only ever has one record to pick from — jump
  // straight to it instead of making them click the one item in the list.
  useEffect(() => {
    if (records.length === 1 && !selectedId) setSelectedId(records[0].id);
  }, [records, selectedId]);

  // Load the protected view whenever a record is selected.
  useEffect(() => {
    if (!selectedId) return;
    setLoading(true);
    viewRecord(selectedId)
      .then(setView)
      .finally(() => setLoading(false));
  }, [selectedId]);

  return (
    <Layout modeLabel="Mode 1 · Internal Privacy Protection">
      {isAdmin && (
        <div className="mode1-tabs">
          <button className={!adminView ? "tab active" : "tab"} onClick={() => setAdminView(false)}>Record view</button>
          <button className={adminView ? "tab active" : "tab"} onClick={() => setAdminView(true)}>Access control</button>
        </div>
      )}
      {isAdmin && adminView ? (
        <AccessControl />
      ) : (
      <div className="layout">
        <aside className="sidebar">
          <div className="sidebar-title">
            {datasets[0]?.name ?? "Records"}
          </div>
          <div className="record-list">
            {records.map((r) => (
              <button
                key={r.id}
                className={"record-item" + (r.id === selectedId ? " active" : "")}
                onClick={() => setSelectedId(r.id)}
              >
                {r.label}
              </button>
            ))}
            {records.length === 0 && <div className="subtle">No records.</div>}
          </div>
        </aside>

        <main className="content">
          {!selectedId && (
            <div className="placeholder">
              Select a record on the left to see how it appears for your role.
            </div>
          )}

          {selectedId && loading && <div className="placeholder">Loading…</div>}

          {selectedId && view && !loading && (
            <>
              <div className="view-header">
                <div>
                  <h2>Record view</h2>
                  <div className="subtle">
                    Viewing as <strong>{view.viewer_roles.join(", ")}</strong> · purpose:{" "}
                    <strong>{view.purpose}</strong> · domain: {view.domain_type}
                  </div>
                </div>
                <div className="summary">
                  <span className="chip chip-allow">{view.summary.allow ?? 0} shown</span>
                  <span className="chip chip-mask">{view.summary.mask ?? 0} masked</span>
                  <span className="chip chip-restrict">{view.summary.restrict ?? 0} restricted</span>
                  {!!view.summary.deny && (
                    <span className="chip chip-deny">{view.summary.deny} no access</span>
                  )}
                </div>
              </div>

              <table className="fields">
                <thead>
                  <tr>
                    <th>Field</th>
                    <th>Value</th>
                    <th>Risk</th>
                    <th>Access</th>
                  </tr>
                </thead>
                <tbody>
                  {view.fields.map((f) => (
                    <tr key={f.field_name} className={`row-${f.decision}`}>
                      <td className="field-name">{f.field_name}</td>
                      <td className={`value value-${f.decision}`} title={f.reason}>
                        {f.display_value}
                      </td>
                      <td>
                        <span className={`risk risk-${f.risk_level}`}>{f.risk_level}</span>
                      </td>
                      <td>
                        <span className={`access access-${f.decision}`}>
                          {DECISION_LABEL[f.decision]}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <p className="note">
                Every field is decided server-side from your role, the access purpose, and the
                field's risk level — then masked or withheld before it ever reaches this screen.
                This access was recorded in the audit log.
              </p>
            </>
          )}
        </main>
      </div>
      )}
    </Layout>
  );
}

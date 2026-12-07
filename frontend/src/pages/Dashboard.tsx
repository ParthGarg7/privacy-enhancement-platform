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
  createPatientRecord,
  extractErrorMessage,
} from "../api/client";
import type { Dataset, RecordSummary, RecordView, PatientIntake } from "../api/client";

const EMPTY_INTAKE: PatientIntake = {
  full_name: "",
  date_of_birth: "",
  gender: "Female",
  phone: "",
  email: "",
  aadhaar_number: "",
  emergency_contact: "",
  room_ward: "",
  admission_date: "",
};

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
  const canRegisterPatients = !!user?.roles.some(
    (r) => r === "Receptionist" || r.toLowerCase().includes("admin")
  );
  const [showIntake, setShowIntake] = useState(false);
  const [intake, setIntake] = useState<PatientIntake>(EMPTY_INTAKE);
  const [intakeBusy, setIntakeBusy] = useState(false);
  const [intakeError, setIntakeError] = useState<string | null>(null);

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

  async function submitIntake() {
    if (!datasets[0]) return;
    setIntakeError(null);
    setIntakeBusy(true);
    try {
      const created = await createPatientRecord(datasets[0].id, intake);
      const fresh = await getRecords(datasets[0].id);
      setRecords(fresh);
      setSelectedId(created.id);
      setIntake(EMPTY_INTAKE);
      setShowIntake(false);
    } catch (e: unknown) {
      setIntakeError(extractErrorMessage(e, "Could not register patient"));
    } finally {
      setIntakeBusy(false);
    }
  }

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
          {canRegisterPatients && (
            <button
              className="secondary-btn intake-toggle"
              onClick={() => { setShowIntake((v) => !v); setIntakeError(null); }}
            >
              {showIntake ? "Cancel" : "+ Add new patient"}
            </button>
          )}
          {showIntake && (
            <div className="intake-form">
              <label>Full name
                <input value={intake.full_name} required
                  onChange={(e) => setIntake({ ...intake, full_name: e.target.value })} />
              </label>
              <label>Date of birth
                <input type="date" value={intake.date_of_birth} required
                  onChange={(e) => setIntake({ ...intake, date_of_birth: e.target.value })} />
              </label>
              <label>Gender
                <select value={intake.gender}
                  onChange={(e) => setIntake({ ...intake, gender: e.target.value })}>
                  <option>Female</option>
                  <option>Male</option>
                  <option>Other</option>
                </select>
              </label>
              <label>Phone
                <input value={intake.phone} required
                  onChange={(e) => setIntake({ ...intake, phone: e.target.value })} />
              </label>
              <label>Email
                <input type="email" value={intake.email} required
                  onChange={(e) => setIntake({ ...intake, email: e.target.value })} />
              </label>
              <label>Aadhaar number
                <input value={intake.aadhaar_number} required
                  onChange={(e) => setIntake({ ...intake, aadhaar_number: e.target.value })} />
              </label>
              <label>Emergency contact
                <input value={intake.emergency_contact} required
                  onChange={(e) => setIntake({ ...intake, emergency_contact: e.target.value })} />
              </label>
              <label>Room / ward
                <input value={intake.room_ward} required
                  onChange={(e) => setIntake({ ...intake, room_ward: e.target.value })} />
              </label>
              <label>Admission date (optional, defaults to today)
                <input type="date" value={intake.admission_date}
                  onChange={(e) => setIntake({ ...intake, admission_date: e.target.value })} />
              </label>
              <button
                onClick={submitIntake}
                disabled={
                  intakeBusy ||
                  !intake.full_name.trim() ||
                  !intake.date_of_birth ||
                  !intake.phone.trim() ||
                  !intake.email.trim() ||
                  !intake.aadhaar_number.trim() ||
                  !intake.emergency_contact.trim() ||
                  !intake.room_ward.trim()
                }
              >
                {intakeBusy ? "Registering…" : "Register patient"}
              </button>
              {intakeError && <div className="error">{intakeError}</div>}
              <p className="subtle small">
                Clinical, insurance and billing fields aren't collected here — they're outside
                what this role can view, and are recorded later by the relevant staff.
              </p>
            </div>
          )}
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

              <div className="fields-scroll">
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
              </div>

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

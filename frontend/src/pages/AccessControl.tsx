// Mode 1 admin panel: edit the per-role, per-field access matrix for this organization.
// Rows = fields (with their risk level), columns = roles. Each cell sets what that role sees:
// Shown / Masked / Restricted / Hidden, or "Inherit" to fall back to the role's risk ceiling.
// Cells marked "auto" are inherited (no explicit override). Saving writes the overrides, and
// the change is reflected immediately the next time that role views a record.
import { useEffect, useState } from "react";
import { getFieldMatrix, updateFieldMatrix } from "../api/client";
import type { FieldMatrix } from "../api/client";

const ACTION_LABEL: Record<string, string> = {
  show: "Shown",
  mask: "Masked",
  restrict: "Restricted",
  deny: "Hidden",
  inherit: "Inherit (default)",
};

export default function AccessControl() {
  const [data, setData] = useState<FieldMatrix | null>(null);
  const [changes, setChanges] = useState<Record<string, string>>({}); // "role||field" -> action
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getFieldMatrix().then(setData).catch((e) =>
      setError((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? "Failed to load matrix")
    );
  }, []);

  const changeCount = Object.keys(changes).length;

  function cellValue(role: string, field: string): string {
    const key = `${role}||${field}`;
    if (key in changes) return changes[key];
    return data?.matrix[role]?.[field]?.action ?? "show";
  }

  function isAuto(role: string, field: string): boolean {
    const key = `${role}||${field}`;
    if (key in changes) return changes[key] === "inherit";
    return !data?.matrix[role]?.[field]?.explicit;
  }

  function setCell(role: string, field: string, action: string) {
    setSaved(false);
    setChanges((c) => ({ ...c, [`${role}||${field}`]: action }));
  }

  async function save() {
    if (!changeCount) return;
    setBusy(true);
    setError(null);
    const updates = Object.entries(changes).map(([k, action]) => {
      const [role_name, field_name] = k.split("||");
      return { role_name, field_name, action };
    });
    try {
      const fresh = await updateFieldMatrix(updates);
      setData(fresh);
      setChanges({});
      setSaved(true);
    } catch (e) {
      setError((e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? "Save failed");
    } finally {
      setBusy(false);
    }
  }


  if (error && !data) return <div className="content"><div className="error">{error}</div></div>;
  if (!data) return <div className="content"><div className="placeholder">Loading access matrix…</div></div>;

  return (
    <div className="content wide">
      <div className="view-header">
        <div>
          <h2>Access control</h2>
          <div className="subtle">
            Set what each role sees for <strong>{data.organization}</strong> ({data.dataset_type}).
            Cells marked <span className="auto-tag">auto</span> are inherited from the role&rsquo;s
            risk ceiling; pick an action to override, or <em>Inherit</em> to clear an override.
          </div>
        </div>
        <div className="matrix-actions">
          <button className="primary-btn" style={{ width: "auto" }} onClick={save} disabled={busy || !changeCount}>
            {busy ? "Saving…" : changeCount ? `Save ${changeCount} change${changeCount > 1 ? "s" : ""}` : "No changes"}
          </button>
          {changeCount > 0 && (
            <button className="secondary-btn" onClick={() => { setChanges({}); setSaved(false); }}>Reset</button>
          )}
          {saved && <span className="saved-note">Saved ✓</span>}
        </div>
      </div>
      {error && <div className="error">{error}</div>}

      <div className="data-scroll matrix-scroll">
        <table className="matrix-table">
          <thead>
            <tr>
              <th className="matrix-field-head">Field</th>
              <th>Risk</th>
              {data.roles.map((r) => <th key={r}>{r}</th>)}
            </tr>
          </thead>
          <tbody>
            {data.fields.map((f) => (
              <tr key={f.name}>
                <td className="field-name">{f.name}</td>
                <td><span className={`risk risk-${f.risk_level}`}>{f.risk_level}</span></td>
                {data.roles.map((role) => {
                  const val = cellValue(role, f.name);
                  const auto = isAuto(role, f.name);
                  return (
                    <td key={role}>
                      <div className="matrix-cell">
                        <select
                          className={`cell-select cell-${val}`}
                          value={val}
                          onChange={(e) => setCell(role, f.name, e.target.value)}
                        >
                          {["show", "mask", "restrict", "deny", "inherit"].map((a) => (
                            <option key={a} value={a}>{ACTION_LABEL[a]}</option>
                          ))}
                        </select>
                        {auto && val !== "inherit" && <span className="auto-tag">auto</span>}
                      </div>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="note">
        Highest-to-lowest sensitivity is colour-coded on the left. Every override is recorded in
        the audit log. Changes take effect the next time a user with that role opens a record.
      </p>
    </div>
  );
}

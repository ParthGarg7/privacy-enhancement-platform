// Step 2 of onboarding: pick your institution for the chosen mode.
// Mirrors the familiar "Select your institution" pattern (one institution per mode for now).
import { useEffect, useState } from "react";
import { getInstitutions } from "../api/client";
import type { Institution } from "../api/client";

export default function InstitutionSelect({
  mode,
  onPick,
  onBack,
}: {
  mode: string;
  onPick: (inst: Institution) => void;
  onBack: () => void;
}) {
  const [institutions, setInstitutions] = useState<Institution[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");

  useEffect(() => {
    getInstitutions(mode).then((list) => {
      setInstitutions(list);
      if (list.length === 1) setSelectedId(list[0].id); // preselect when only one
    });
  }, [mode]);

  function cont() {
    const inst = institutions.find((i) => i.id === selectedId);
    if (inst) onPick(inst);
  }

  return (
    <div className="login-wrap">
      <div className="login-card">
        <button className="back-link" onClick={onBack}>&larr; Back to modes</button>
        <h1>Select your institution</h1>
        <p className="subtle">Choose the organization you belong to.</p>

        <select
          className="institution-select"
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
        >
          <option value="">— Select your institution —</option>
          {institutions.map((i) => (
            <option key={i.id} value={i.id}>{i.name}</option>
          ))}
        </select>

        <button className="primary-btn" disabled={!selectedId} onClick={cont}>
          Continue
        </button>
      </div>
    </div>
  );
}

// Orchestrates the pre-login onboarding: choose mode -> choose institution -> log in / sign up.
// Once authenticated, AuthContext.user becomes set and App routes to the mode page.
import { useState } from "react";
import Landing from "./Landing";
import InstitutionSelect from "./InstitutionSelect";
import AuthPanel from "./AuthPanel";
import type { Institution } from "../api/client";

const DOMAIN_TO_MODE: Record<string, string> = {
  hospital: "mode1",
  university: "mode2",
  banking: "mode3",
};

function readLastInstitution(): Institution | null {
  try {
    return JSON.parse(sessionStorage.getItem("last_institution") || "null");
  } catch {
    return null;
  }
}

export default function LandingFlow() {
  // After sign-out we land back on the last institution's login (pick another demo role),
  // not the mode picker. The back links still lead to institution/mode selection.
  const last = readLastInstitution();
  const [mode, setMode] = useState<string | null>(last ? DOMAIN_TO_MODE[last.domain_type] ?? null : null);
  const [institution, setInstitution] = useState<Institution | null>(last);

  if (!mode) return <Landing onPick={setMode} />;
  if (!institution) {
    return (
      <InstitutionSelect
        mode={mode}
        onPick={setInstitution}
        onBack={() => setMode(null)}
      />
    );
  }
  return <AuthPanel institution={institution} onBack={() => setInstitution(null)} />;
}

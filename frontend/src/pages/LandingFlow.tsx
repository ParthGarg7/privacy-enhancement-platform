// Orchestrates the pre-login onboarding: choose mode -> choose institution -> log in / sign up.
// Once authenticated, AuthContext.user becomes set and App routes to the mode page.
import { useState } from "react";
import Landing from "./Landing";
import InstitutionSelect from "./InstitutionSelect";
import AuthPanel from "./AuthPanel";
import type { Institution } from "../api/client";

export default function LandingFlow() {
  const [mode, setMode] = useState<string | null>(null);
  const [institution, setInstitution] = useState<Institution | null>(null);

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

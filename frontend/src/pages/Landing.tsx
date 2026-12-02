// Hero / landing page: choose which mode to demonstrate before signing in.
// Each mode maps to a demo domain (hospital / university / banking).

const MODES = [
  {
    id: "mode1",
    n: "1",
    title: "Internal Privacy Protection",
    domain: "Hospital",
    blurb: "View a record with fields masked or restricted based on your role and purpose.",
  },
  {
    id: "mode2",
    n: "2",
    title: "Privacy-Preserving Sharing",
    domain: "University",
    blurb: "Transform a dataset into a safe release candidate for an external partner.",
  },
  {
    id: "mode3",
    n: "3",
    title: "Privacy-Preserving AI / Analytics",
    domain: "Banking",
    blurb: "Generate synthetic data and run differential-privacy aggregate queries.",
  },
];

export default function Landing({ onPick }: { onPick: (mode: string) => void }) {
  return (
    <div className="landing">
      <div className="landing-head">
        <h1>Privacy Enhancement Platform</h1>
        <p className="subtle">Choose a mode to demonstrate</p>
      </div>
      <div className="mode-grid">
        {MODES.map((m) => (
          <button key={m.id} className="mode-card" onClick={() => onPick(m.id)}>
            <div className="mode-number">Mode {m.n}</div>
            <div className="mode-title">{m.title}</div>
            <div className="mode-domain">{m.domain}</div>
            <div className="mode-blurb">{m.blurb}</div>
            <div className="mode-cta">Select &rarr;</div>
          </button>
        ))}
      </div>
    </div>
  );
}

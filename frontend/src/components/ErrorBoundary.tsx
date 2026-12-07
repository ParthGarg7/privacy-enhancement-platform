// Top-level safety net: if any component throws during render (an unexpected bug, a
// malformed API response, etc.), React normally unmounts the whole tree, which the user
// experiences as the page silently going blank with no explanation. This catches that and
// shows a plain, recoverable message instead, with a way back to the start.
import { Component, ReactNode } from "react";

interface Props {
  children: ReactNode;
}
interface State {
  error: Error | null;
}

export default class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: { componentStack: string }) {
    // Visible in the browser console for debugging; never anything sensitive is logged here.
    console.error("Unexpected UI error:", error, info.componentStack);
  }

  render() {
    if (this.state.error) {
      return (
        <div className="login-wrap">
          <div className="login-card">
            <h1>Something went wrong</h1>
            <p className="subtle">
              This screen hit an unexpected error and couldn&rsquo;t continue. Reloading
              usually fixes it.
            </p>
            <button className="primary-btn" onClick={() => window.location.reload()}>
              Reload
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

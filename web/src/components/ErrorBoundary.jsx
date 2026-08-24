import { Component } from "react";

/** A blank panel is the worst possible failure mode for a dashboard about honest measurement. */
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="rounded-xl border border-fail/25 bg-fail/10 p-5 text-sm">
        <p className="font-medium text-fail">This panel failed to render</p>
        <pre className="mt-2 overflow-x-auto text-xs whitespace-pre-wrap text-slate">
          {String(this.state.error?.stack || this.state.error)}
        </pre>
        <p className="mt-2 text-muted-foreground">
          Every number here is also available from the CLI — see the runbook.
        </p>
      </div>
    );
  }
}

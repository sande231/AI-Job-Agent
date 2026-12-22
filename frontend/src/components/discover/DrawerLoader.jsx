import { Component } from "react";

import ConfirmDialog from "../ui/ConfirmDialog";

// Phase 4D.1: the Discover drawers (Trends, Duplicate review, Manage
// sources) load their code only when opened. If that code cannot be loaded
// (offline, a dropped connection) or the drawer fails while showing, a
// small dialog says so - with Close and a manual Try again - instead of the
// whole page failing. Nothing retries on its own, and a retry only loads
// the drawer again: it never repeats a change (grouping, hiding...). The
// page behind it - the selected job, filters, scroll position - is not
// touched. Escape or Close returns focus to the button that opened it.

export function DrawerUnavailable({ name, onClose, onRetry }) {
  return (
    <ConfirmDialog
      open
      title={`${name} could not open`}
      message="This part of the page could not be loaded. Check your connection, then try again. Nothing was changed."
      confirmLabel="Try again"
      cancelLabel="Close"
      onConfirm={onRetry}
      onCancel={onClose}
    />
  );
}

// A drawer that fails while showing is replaced by the same message; the rest
// of the page keeps working.
export class DrawerBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { failed: false };
  }

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch() {
    // Nothing is sent anywhere; the message below is the whole report.
  }

  render() {
    const { failed } = this.state;
    const { name, onClose, onRetry, children } = this.props;
    if (!failed) return children;
    return (
      <DrawerUnavailable
        name={name}
        onClose={onClose}
        onRetry={() => {
          this.setState({ failed: false });
          onRetry?.();
        }}
      />
    );
  }
}

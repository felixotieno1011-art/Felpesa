import { useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth";

type Result = {
  checked: number;
  outcomes: Record<string, number>;
  withdrawals_without_payout: string[];
  withdrawals_retried: Record<string, number>;
};

export default function ReconcilePayments() {
  const { token } = useAuth();
  const [res, setRes] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run() {
    setBusy(true);
    setError("");
    try {
      setRes(await api<Result>("/admin/reconcile-payments", { method: "POST", token }));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <h3 style={{ marginTop: 0 }}>Payment reconciliation</h3>
      <p className="muted">
        Re-checks stuck top-ups and withdrawals (older than 5 minutes) with the provider.
        It only acts on clear answers. Safe to run repeatedly.
      </p>
      <button className="primary" onClick={run} disabled={busy}>
        {busy ? "Running..." : "Run now"}
      </button>
      {error && <div className="error">{error}</div>}
      {res && (
        <div style={{ marginTop: 16 }}>
          <div className="muted">Checked {res.checked} stuck attempt(s).</div>
          {Object.entries(res.outcomes).map(([k, v]) => (
            <div className="row" key={k}><span>{k.replace(":", " → ")}</span><b>{v}</b></div>
          ))}
          {Object.entries(res.withdrawals_retried ?? {}).map(([k, v]) => (
            <div className="row" key={k}><span>unsent withdrawal {k}</span><b>{v}</b></div>
          ))}
          {res.checked === 0 && res.withdrawals_without_payout.length === 0 && (
            <div className="success">Nothing was stuck.</div>
          )}
        </div>
      )}
    </div>
  );
}

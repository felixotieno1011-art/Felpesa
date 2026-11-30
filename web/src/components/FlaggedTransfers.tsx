import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth";

type Item = {
  id: string; amount: string; type: string; risk_score: number;
  signals: string | null; reason: string | null; initiated_by: string; created_at: string;
};

export default function FlaggedTransfers() {
  const { token } = useAuth();
  const [items, setItems] = useState<Item[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setItems((await api<{ items: Item[] }>("/admin/flagged", { token })).items);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => { if (token) void load(); }, [token, load]);

  async function review(id: string) {
    try {
      await api(`/admin/flagged/${id}/review`, { method: "POST", token });
      setItems((xs) => xs.filter((x) => x.id !== id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Review failed");
    }
  }

  return (
    <div className="card">
      <div className="flex-between">
        <h3 style={{ marginTop: 0 }}>Flagged transfers</h3>
        <button onClick={() => void load()}>Refresh</button>
      </div>
      <p className="muted">
        Transfers that scored 40 or more. They already completed. Marking one reviewed moves no money.
      </p>
      {error && <div className="error">{error}</div>}
      {loading ? (
        <p className="muted">Loading...</p>
      ) : items.length === 0 ? (
        <p className="muted">Nothing waiting for review.</p>
      ) : (
        items.map((t) => (
          <div className="row" key={t.id}>
            <div style={{ minWidth: 0, flex: 1 }}>
              <div className="row-main">
                KES {Number(t.amount).toLocaleString("en-KE", { minimumFractionDigits: 2 })}
                {" "}<span className="badge flag">score {t.risk_score}</span>
              </div>
              <div className="row-sub" style={{ overflowWrap: "anywhere" }}>
                {(t.signals ?? t.reason ?? "").split(",").join(" · ")}
              </div>
              <div className="row-sub">
                user {t.initiated_by.slice(0, 8)} ·{" "}
                {new Date(t.created_at).toLocaleString("en-KE", {
                  day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
              </div>
            </div>
            <button onClick={() => review(t.id)}>Mark reviewed</button>
          </div>
        ))
      )}
    </div>
  );
}

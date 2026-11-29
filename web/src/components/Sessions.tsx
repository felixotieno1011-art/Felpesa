import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth";

type S = { id: string; user_agent: string; last_active: string; current: boolean };

export default function Sessions() {
  const { token, logout } = useAuth();
  const [items, setItems] = useState<S[]>([]);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setItems((await api<{ items: S[] }>("/auth/sessions", { token })).items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load");
    }
  }, [token]);
  useEffect(() => { if (token) void load(); }, [token, load]);

  async function revoke(s: S) {
    await api(`/auth/sessions/${s.id}`, { method: "DELETE", token }).catch(() => {});
    if (s.current) logout();
    else void load();
  }
  async function revokeAll() {
    await api("/auth/sessions/revoke-all", { method: "POST", token }).catch(() => {});
    logout();
  }

  return (
    <div className="card">
      <h3>Devices</h3>
      <p className="muted">Where you're signed in. A removed device is signed out within about 15 minutes.</p>
      {error && <div className="error">{error}</div>}
      {items.map((s) => (
        <div className="row" key={s.id}>
          <div style={{ minWidth: 0, flex: 1 }}>
            <div className="row-main" style={{ overflowWrap: "anywhere" }}>
              {s.user_agent.slice(0, 60)} {s.current && <span className="badge completed">this device</span>}
            </div>
            <div className="row-sub">
              Last active {new Date(s.last_active).toLocaleString("en-KE", {
                day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
            </div>
          </div>
          <button onClick={() => revoke(s)}>Remove</button>
        </div>
      ))}
      {items.length > 1 && (
        <button className="mt-4" style={{ width: "100%" }} onClick={revokeAll}>Log out everywhere</button>
      )}
    </div>
  );
}

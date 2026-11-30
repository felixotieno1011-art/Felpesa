"""A revoked session's access token dies at once, not after 15 minutes."""
from tests.test_sessions import C, _h, _logins, _refresh


async def _me(client, tok):
    return (await client.get("/wallets/me", headers={"Authorization": f"Bearer {tok}"})).status_code


async def test_revoking_one_session_kills_only_its_token(client):
    (t1, raw1), (t2, raw2) = await _logins(client, "+254799902700")
    items = (await client.get("/auth/sessions", headers=_h(t2, raw2))).json()["items"]
    phone = next(i["id"] for i in items if i["user_agent"] == "TestPhone/1")
    assert await _me(client, t1) == 200 and await _me(client, t2) == 200
    assert (await client.delete(f"/auth/sessions/{phone}", headers=_h(t2))).status_code == 200
    assert await _me(client, t1) == 401
    assert await _me(client, t2) == 200


async def test_revoke_all_kills_every_token(client):
    (t1, _), (t2, _) = await _logins(client, "+254799902701")
    assert (await client.post("/auth/sessions/revoke-all", headers=_h(t1))).status_code == 200
    assert await _me(client, t1) == 401 and await _me(client, t2) == 401


async def test_logout_kills_the_token(client):
    (t1, raw1), _ = await _logins(client, "+254799902702")
    assert await _me(client, t1) == 200
    client.cookies.clear()
    r = await client.post("/auth/logout", headers={"Cookie": f"{C}={raw1}"})
    assert r.status_code == 200
    assert await _me(client, t1) == 401


async def test_refreshed_token_carries_the_session(client):
    (t1, raw1), _ = await _logins(client, "+254799902703")
    r = await _refresh(client, raw1)
    assert r.status_code == 200
    new_tok, new_raw = r.json()["access_token"], r.cookies.get(C)
    assert await _me(client, new_tok) == 200
    items = (await client.get("/auth/sessions", headers=_h(new_tok, new_raw))).json()["items"]
    current = next(i["id"] for i in items if i["current"])
    assert (await client.delete(f"/auth/sessions/{current}", headers=_h(new_tok))).status_code == 200
    assert await _me(client, new_tok) == 401

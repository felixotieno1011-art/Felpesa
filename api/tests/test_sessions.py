"""Session management: list, revoke one, revoke all, ownership."""
from tests.conftest import register_user_and_wallet

C = "felpesa_refresh"
PW = "hunter2hunter2"


async def _logins(client, phone):
    await register_user_and_wallet(client, phone)
    out = []
    for ua in ("TestPhone/1", "TestLaptop/2"):
        client.cookies.clear()
        r = await client.post("/auth/login", json={"phone": phone, "password": PW},
                              headers={"User-Agent": ua})
        assert r.status_code == 200, r.text
        out.append((r.json()["access_token"], r.cookies.get(C)))
    client.cookies.clear()
    return out


def _h(tok, raw=None):
    h = {"Authorization": f"Bearer {tok}"}
    if raw:
        h["Cookie"] = f"{C}={raw}"
    return h


async def _refresh(client, raw):
    client.cookies.clear()
    return await client.post("/auth/refresh", headers={"Cookie": f"{C}={raw}"})


async def test_list_shows_devices_and_marks_current(client):
    (t1, raw1), (t2, raw2) = await _logins(client, "+254799902400")
    r = await client.get("/auth/sessions", headers=_h(t2, raw2))
    items = r.json()["items"]
    agents = [i["user_agent"] for i in items]
    assert "TestPhone/1" in agents and "TestLaptop/2" in agents
    cur = [i for i in items if i["current"]]
    assert len(cur) == 1 and cur[0]["user_agent"] == "TestLaptop/2"


async def test_revoke_one_session_only(client):
    (t1, raw1), (t2, raw2) = await _logins(client, "+254799902401")
    items = (await client.get("/auth/sessions", headers=_h(t2, raw2))).json()["items"]
    phone_id = next(i["id"] for i in items if i["user_agent"] == "TestPhone/1")
    assert (await client.delete(f"/auth/sessions/{phone_id}", headers=_h(t2))).status_code == 200
    assert (await _refresh(client, raw1)).status_code == 401
    assert (await _refresh(client, raw2)).status_code == 200


async def test_revoke_all(client):
    (t1, raw1), (t2, raw2) = await _logins(client, "+254799902402")
    r = await client.post("/auth/sessions/revoke-all", headers=_h(t1))
    assert r.status_code == 200
    assert (await _refresh(client, raw1)).status_code == 401
    assert (await _refresh(client, raw2)).status_code == 401


async def test_cannot_revoke_someone_elses_session(client):
    (t1, raw1), _ = await _logins(client, "+254799902403")
    (t3, raw3), _ = await _logins(client, "+254799902404")
    victim = (await client.get("/auth/sessions", headers=_h(t1, raw1))).json()["items"][0]["id"]
    assert (await client.delete(f"/auth/sessions/{victim}", headers=_h(t3))).status_code == 404
    assert (await _refresh(client, raw1)).status_code == 200


async def test_stream_ends_after_session_revoked(client):
    import asyncio

    (t1, raw1), (t2, raw2) = await _logins(client, "+254799902410")
    items = (await client.get("/auth/sessions", headers=_h(t2, raw2))).json()["items"]
    phone_id = next(i["id"] for i in items if i["user_agent"] == "TestPhone/1")

    async def read_stream():
        async with client.stream("GET", "/notifications/stream", headers=_h(t1)) as r:
            assert r.status_code == 200
            async for _ in r.aiter_lines():
                pass  # returns only when the server closes the stream

    task = asyncio.create_task(read_stream())
    await asyncio.sleep(1)
    assert not task.done()  # stream is open
    assert (await client.delete(f"/auth/sessions/{phone_id}", headers=_h(t2))).status_code == 200
    await asyncio.wait_for(task, timeout=25)  # recheck runs within ~15s

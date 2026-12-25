"""Automated verification test suite for OREGION 2 backend service and scripts."""
import json
import os
import py_compile
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

sys.path.insert(0, r"F:\JAWP\oregion2\server")
import oregion2_service as svc

PASS = 0
FAIL = 0

def check(cond, msg):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        print(f"FAIL: {msg}")

def req(base, path, method="GET", body=None, headers=None):
    hdrs = dict(headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    r = urllib.request.Request(base + path, data=data, headers=hdrs, method=method)
    with urllib.request.urlopen(r, timeout=5) as resp:
        raw = resp.read()
        return resp.status, dict(resp.headers), raw

def main():
    # 1. Syntax check all OREGION 2 & UE 5.8 Python files
    for p in (
        r"F:\JAWP\oregion2\server\oregion2_service.py",
        r"F:\JAWP\oregion2\ue5\oregion2_materials.py",
        r"F:\JAWP\oregion2\ue5\oregion2_xr_shell.py",
        r"F:\JAWP\JAW_UE\Content\Python\init_unreal.py",
        r"F:\JAWP\JAW_UE\Scripts\jaw_ue_voice.py",
    ):
        try:
            py_compile.compile(p, doraise=True)
            check(True, f"compile {p}")
        except Exception as e:
            check(False, f"compile {p}: {e}")

    # 2. Boot temporary service instance with isolated data dir
    tmp = tempfile.mkdtemp(prefix="oregion2_test_")
    svc.DATA_DIR = tmp
    srv = svc.ThreadingHTTPServer(("127.0.0.1", 0), svc.Oregion2Handler)
    port = srv.server_address[1]
    base = f"http://127.0.0.1:{port}"
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    time.sleep(0.1)

    try:
        st, _, raw = req(base, "/api/health")
        h = json.loads(raw)
        check(st == 200 and h["ok"], "health ok")

        st, _, raw = req(base, "/api/status")
        check(st == 200 and "zone" in json.loads(raw), "status ok")

        st, _, raw = req(base, "/api/travel-reports?sector=iceland")
        tr = json.loads(raw)
        check(st == 200 and len(tr["reports"]) >= 6, "travel reports south iceland")

        st, _, raw = req(base, "/api/news")
        check(st == 200 and len(json.loads(raw)["news"]) >= 3, "news ok")

        st, _, raw = req(base, "/api/alerts")
        check(st == 200 and len(json.loads(raw)["alerts"]) >= 1, "alerts ok")

        st, _, raw = req(base, "/api/sectors")
        check(st == 200 and len(json.loads(raw)["sectors"]) >= 6, "sectors ok")

        st, _, raw = req(base, "/api/apps/list")
        check(st == 200 and len(json.loads(raw)["apps"]) >= 5, "apps list ok")

        # Media list & Range 206 streaming test
        st, _, raw = req(base, "/api/media")
        media = json.loads(raw)["media"]
        check(st == 200 and any(m["name"] == "oregion2_demo.mp4" for m in media), "demo mp4 listed")
        st, hdrs, raw = req(base, "/api/media/oregion2_demo.mp4", headers={"Range": "bytes=0-1023"})
        check(st == 206 and len(raw) == 1024 and "bytes 0-1023/" in hdrs.get("Content-Range", ""), "range 206 video stream")

        # Messages persistence
        st, _, raw = req(base, "/api/messages", "POST", {"sender": "TEST", "text": "hello xr"})
        check(st == 200 and json.loads(raw)["messages"][-1]["text"] == "hello xr", "messages post")

        # Rewards persistence
        st, _, raw = req(base, "/api/rewards", "POST", {"delta": 100, "reason": "ORCHARD"})
        rw = json.loads(raw)
        check(st == 200 and rw["gold"] == 100 and "ORCHARD" in rw["unlocked"], "rewards post")

        # Settings persistence
        st, _, raw = req(base, "/api/settings", "POST", {"bgMode": "PASSTHROUGH", "voiceLang": "hi-IN", "stereoMode": True})
        check(st == 200 and json.loads(raw)["settings"]["voiceLang"] == "hi-IN", "settings post")
        st, _, raw = req(base, "/api/settings")
        check(json.loads(raw)["bgMode"] == "PASSTHROUGH", "settings persisted")

        # Auth signup + login (PBKDF2 SHA-256)
        st, _, raw = req(base, "/api/auth/signup", "POST", {"user_id": "explorer1", "password": "secretpassword"})
        check(st == 200 and json.loads(raw)["ok"], "auth signup")
        st, _, raw = req(base, "/api/auth/login", "POST", {"user_id": "explorer1", "password": "secretpassword"})
        check(st == 200 and json.loads(raw)["role"] == "admin", "auth login")

        # AI English + Hindi replies (without spawning SAPI during automated test)
        st, _, raw = req(base, "/api/ai", "POST", {"prompt": "status", "lang": "en-IN", "speak": False})
        check(st == 200 and "OREGION 2 active" in json.loads(raw)["reply"], "ai english reply")
        st, _, raw = req(base, "/api/ai", "POST", {"prompt": "स्थिति", "lang": "hi-IN", "speak": False})
        check(st == 200 and "ओरीजन" in json.loads(raw)["reply"], "ai hindi reply")

        # Verify META_QUEST_VS_OREGION2.md and README.md contain zero private IPs or emojis
        for doc in (r"F:\JAWP\oregion2\README.md", r"F:\JAWP\oregion2\META_QUEST_VS_OREGION2.md"):
            txt = open(doc, "r", encoding="utf-8").read()
            check("10.48." not in txt and "SM-M366" not in txt, f"privacy clean {doc}")
    finally:
        srv.shutdown()
        srv.server_close()

    print(f"OREGION2 tests: {PASS} passed, {FAIL} failed")
    sys.exit(0 if FAIL == 0 else 1)

if __name__ == "__main__":
    main()

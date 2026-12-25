"""OREGION 2 Spatial XR Local Backend Service (port 11245).
Pure Python stdlib HTTP/JSON + Range media streaming server (zero web framework overhead).
Brings every Grape OS feature alive natively for BOTH Android OREGION 2 and UE 5.8:
  - /api/health
  - /api/status          (live JAWS OREGION telemetry from jaw_live_state.txt)
  - /api/travel-reports  (South Iceland + India mock + optional ?sector= filter)
  - /api/news            (XR + South Iceland + system news for Browse Hub)
  - /api/alerts          (live alerts derived from zone/sensor/UE state)
  - /api/media           (lists MP4/WebM/MP3 from oregion2/media + Grape static/media)
  - /api/media/<name>    (HTTP 206 Range streaming for VideoView & MediaPlayer)
  - /api/messages        (GET list / POST append persisted locally)
  - /api/rewards         (GET balance / POST add points persisted locally)
  - /api/settings        (GET / POST all Grape OS + XR settings persisted locally)
  - /api/auth/login, /api/auth/signup  (local salted SHA-256 profile store)
  - /api/sectors         (keyless South Iceland tactical map waypoints + distances)
  - /api/voice           (headless ElevenLabs eleven_multilingual_v2 EN/HI or Windows SAPI + floating caption)
  - /api/ai              (local smart XR command brain + optional HF_TOKEN remote LLM)
  - /api/apps/list, /api/apps/launch (safe allowlisted desktop app launcher)
"""
import hashlib
import hmac
import json
import math
import mimetypes
import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("OREGION2_PORT", "11245"))
BASE_DIR = r"F:\JAWP\oregion2"
DATA_DIR = os.path.join(BASE_DIR, "data")
MEDIA_DIRS = [
    os.path.join(BASE_DIR, "media"),
    r"F:\JAWP\grape-of-apple\static\media",
]
UE_STATE_FILE = r"F:\JAWP\JAW_UE\Saved\jaw_live_state.txt"
VOICE_CAP_FILE = r"F:\JAWP\JAW_UE\Saved\jaw_voice_caption.txt"
VOICE_SCRIPT = r"F:\JAWP\JAW_UE\Scripts\jaw_ue_voice.py"
UE_CMD_FILE = r"F:\JAWP\JAW_UE\Saved\jaw_live_cmd.txt"

_LOCK = threading.Lock()

DEFAULT_SETTINGS = {
    "bgMode": "WORLD",          # WORLD | PASSTHROUGH | VOID
    "stereoMode": False,        # Cardboard dual-eye split
    "ipdOffset": 0,             # -100..100 px
    "verticalOffset": 0,        # -50..50 px
    "viewScale": 1.0,           # 0.7..1.4
    "activeTheme": "VISION",    # VISION | LEGACY | ARES_RB | ARES_RW | ARES_BW
    "activeSkin": "GLASS",      # GLASS | ARES_RB | ARES_BLUE | ARES_RW | LEGACY
    "borderColor": "#5ad6ff",
    "panelScale": 1.0,
    "textSize": 14,
    "mirrorFlip": False,
    "hideCamera": False,
    "gridVibe": False,
    "cockpitOverlay": False,
    "captionsEnabled": True,
    "captionSize": 18,
    "captionOpacity": 0.92,
    "captionBg": "none",        # none (pure graffiti text) | glass | solid
    "voiceLang": "en-IN",       # en-IN | hi-IN | en-US
    "sensitivity": 0.33,
}

DEFAULT_REPORTS = [
    {"id": "TR-ISL-00", "sector": "Dream House", "region": "South Iceland", "status": "CLEAR",
     "summary": "Dream Glass & Cedar House ready. Hearth lit, rooftop deck accessible.", "reward": 50, "lat": 63.631, "lon": -19.622},
    {"id": "TR-ISL-01", "sector": "Stone Bridge", "region": "South Iceland", "status": "CLEAR",
     "summary": "DeLorean road links straight to the basalt stone bridge crossing the glacial river.", "reward": 50, "lat": 63.635, "lon": -19.615},
    {"id": "TR-ISL-02", "sector": "Nordic Village", "region": "South Iceland", "status": "ACTIVE",
     "summary": "Four timber cabins with central campfire. Safe rally zone for multiplayer tests.", "reward": 50, "lat": 63.640, "lon": -19.608},
    {"id": "TR-ISL-03", "sector": "Golden Orchard", "region": "South Iceland", "status": "RELIC",
     "summary": "Six apple trees with hanging golden apple relics. Pinch or walk close to claim +100G.", "reward": 100, "lat": 63.627, "lon": -19.603},
    {"id": "TR-ISL-04", "sector": "Basalt Watchtower", "region": "South Iceland", "status": "LOOKOUT",
     "summary": "Elevated ridge tower with beacon light overlooking the entire South Iceland valley.", "reward": 75, "lat": 63.645, "lon": -19.596},
    {"id": "TR-ISL-05", "sector": "Glacier Lookout", "region": "South Iceland", "status": "CLEAR",
     "summary": "High mountain overlook facing the snowfields. Clear visibility and low wind.", "reward": 75, "lat": 63.652, "lon": -19.588},
    {"id": "TR-IND-01", "sector": "Mumbai Sector", "region": "India", "status": "MOCK",
     "summary": "Coastal corridor telemetry relay online. Sample report synced for Grape OS parity.", "reward": 25, "lat": 19.076, "lon": 72.877},
    {"id": "TR-IND-02", "sector": "Bengaluru Hub", "region": "India", "status": "MOCK",
     "summary": "Developer lab waypoint active. All local XR services responsive.", "reward": 25, "lat": 12.971, "lon": 77.594},
]

DEFAULT_NEWS = [
    {"id": "NW-1", "title": "OREGION 2 Spatial Shell Online", "tag": "XR", "body": "Curved dock, frosted visionOS panels, Range video streaming, and live UE 5.8 fusion are active."},
    {"id": "NW-2", "title": "Close-Range Zone Guard Patched", "tag": "FIX", "body": "Standing or leaning close to the camera now stays locked in GREEN SAFE mode instead of flipping orange/red."},
    {"id": "NW-3", "title": "South Iceland Orchard Relics Live", "tag": "WORLD", "body": "Six golden apple relics are placed across the orchard. Pinch within 4.2m or step inside 2.1m to claim +100G."},
    {"id": "NW-4", "title": "Headless Multilingual Voice Active", "tag": "AI", "body": "ElevenLabs multilingual v2 supports Hindi and English with floating graffiti captions and SAPI fallback."},
]

DEFAULT_MESSAGES = [
    {"id": "MSG-1", "sender": "SYSTEM", "text": "OREGION 2 Spatial Comms ready. Use the virtual keyboard or voice.", "ts": "LIVE"},
    {"id": "MSG-2", "sender": "GUIDE", "text": "Visit the Golden Orchard for +100G relics and test the DeLorean door beacon.", "ts": "WORLD"},
]

SECTORS = [
    {"name": "Dream House", "code": "ISL-00", "x": 0.28, "y": 0.56, "ue_x": 9180.0, "ue_y": 24720.0, "reward": 50},
    {"name": "Stone Bridge", "code": "ISL-01", "x": 0.44, "y": 0.48, "ue_x": 14500.0, "ue_y": 24500.0, "reward": 50},
    {"name": "Nordic Village", "code": "ISL-02", "x": 0.62, "y": 0.40, "ue_x": 20500.0, "ue_y": 24300.0, "reward": 50},
    {"name": "Golden Orchard", "code": "ISL-03", "x": 0.52, "y": 0.72, "ue_x": 16800.0, "ue_y": 29200.0, "reward": 100},
    {"name": "Basalt Watchtower", "code": "ISL-04", "x": 0.78, "y": 0.28, "ue_x": 25800.0, "ue_y": 21500.0, "reward": 75},
    {"name": "Glacier Lookout", "code": "ISL-05", "x": 0.84, "y": 0.58, "ue_x": 28905.0, "ue_y": 24232.0, "reward": 75},
]

SAFE_APPS = {
    "oregion2_ue": {"label": "OREGION 2 UE 5.8", "type": "exe", "path": r"E:\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe", "args": [r"F:\JAWP\oregion2\Oregion2.uproject"], "cwd": r"F:\JAWP\oregion2"},
    "jawcore": {"label": "JAWcore Tracker", "type": "exe", "path": r"F:\JAWP\JAWcore\build\jaw.exe", "args": ["--auto-start"], "cwd": r"F:\JAWP\JAWcore\build"},
    "ue5": {"label": "UE 5.8 JAW World", "type": "exe", "path": r"E:\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe", "args": [r"F:\JAWP\JAW_UE\JAW.uproject"], "cwd": r"F:\JAWP\JAW_UE"},
    "explorer": {"label": "File Explorer", "type": "cmd", "path": "explorer.exe", "args": [r"F:\JAWP\oregion2"]},
    "notepad": {"label": "Notes", "type": "cmd", "path": "notepad.exe", "args": []},
    "calc": {"label": "Calculator", "type": "cmd", "path": "calc.exe", "args": []},
    "delorean_enter": {"label": "Enter DeLorean", "type": "ue_cmd", "cmd": "ENTER"},
    "delorean_exit": {"label": "Exit DeLorean", "type": "ue_cmd", "cmd": "EXIT"},
    "drive_demo": {"label": "DeLorean Drive Demo", "type": "ue_cmd", "cmd": "DRIVE_DEMO"},
    "house_in": {"label": "Dream House Inside", "type": "ue_cmd", "cmd": "HOUSE_IN"},
    "house_roof": {"label": "Dream House Roof", "type": "ue_cmd", "cmd": "HOUSE_ROOF"},
}

def _ensure_data_dir():
    os.makedirs(DATA_DIR, exist_ok=True)

def _load_json(name, default):
    _ensure_data_dir()
    path = os.path.join(DATA_DIR, name)
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default

def _save_json(name, obj):
    _ensure_data_dir()
    path = os.path.join(DATA_DIR, name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)

def _hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120000).hex()

def read_ue_status():
    res = {
        "online": False, "mode": "OFFLINE", "gear": 1, "speed": 0.0,
        "px": 0.0, "py": 0.0, "pz": 0.0, "zone": "IDLE", "ring_r": 0.0,
        "gold": 0, "oreg_sync": 0.0, "oreg_mask": "0x000", "oreg_steps": 0,
        "zupt": 1, "notif": "", "caption": "",
        "elevenlabs_configured": bool(os.environ.get("ELEVENLABS_API_KEY", "").strip()),
        "hf_configured": bool(os.environ.get("HF_TOKEN", "").strip()),
    }
    try:
        if os.path.exists(UE_STATE_FILE):
            raw = open(UE_STATE_FILE, "r", encoding="utf-8", errors="ignore").read().strip()
            if raw:
                res["online"] = True
                for part in raw.split():
                    if "=" not in part:
                        continue
                    k, v = part.split("=", 1)
                    if k in ("mode", "zone", "oreg_mask", "notif"):
                        res[k] = v
                    elif k in ("gear", "gold", "oreg_steps", "zupt"):
                        try: res[k] = int(v)
                        except ValueError: pass
                    elif k in ("speed", "px", "py", "pz", "ring_r", "oreg_sync"):
                        try: res[k] = float(v)
                        except ValueError: pass
        if os.path.exists(VOICE_CAP_FILE):
            res["caption"] = open(VOICE_CAP_FILE, "r", encoding="utf-8", errors="ignore").read().strip()
    except Exception:
        pass
    return res

def list_media_files():
    items = []
    seen = set()
    allowed = (".mp4", ".webm", ".mkv", ".mov", ".mp3", ".wav", ".m4a")
    for d in MEDIA_DIRS:
        if not os.path.isdir(d):
            continue
        for fname in sorted(os.listdir(d)):
            ext = os.path.splitext(fname)[1].lower()
            if ext not in allowed or fname in seen:
                continue
            full = os.path.join(d, fname)
            if not os.path.isfile(full):
                continue
            seen.add(fname)
            kind = "video" if ext in (".mp4", ".webm", ".mkv", ".mov") else "audio"
            items.append({
                "name": fname,
                "kind": kind,
                "size": os.path.getsize(full),
                "url": "/api/media/" + urllib.parse.quote(fname),
            })
    return items

def find_media_path(name):
    safe = os.path.basename(urllib.parse.unquote(name))
    if not safe or safe != urllib.parse.unquote(name):
        return None
    for d in MEDIA_DIRS:
        cand = os.path.join(d, safe)
        if os.path.isfile(cand):
            return cand
    return None

def write_voice_caption(text):
    try:
        os.makedirs(os.path.dirname(VOICE_CAP_FILE), exist_ok=True)
        with open(VOICE_CAP_FILE, "w", encoding="utf-8") as f:
            f.write(text)
    except Exception:
        pass

def generate_ai_reply(prompt, lang="en-IN"):
    q = (prompt or "").strip()
    ql = q.lower()
    st = read_ue_status()
    is_hi = lang.lower().startswith("hi") or any("\u0900" <= ch <= "\u097f" for ch in q)

    if any(k in ql for k in ("status", "zone", "sensor", "स्थिति", "ज़ोन")):
        if is_hi:
            return f"ओरीजन टू सक्रिय है। मोड {st['mode']}, ज़ोन {st['zone']}, स्टेप्स {st['oreg_steps']}, गोल्ड {st['gold']}G।"
        return f"OREGION 2 active. Mode {st['mode']}, zone {st['zone']}, steps {st['oreg_steps']}, sync {int(st['oreg_sync']*100)}%, gold {st['gold']}G."
    if any(k in ql for k in ("car", "delorean", "drive", "कार", "गाड़ी")):
        return "गाड़ी का दरवाज़ा लाल डॉट से चुनें और पिंच या E दबाएं।" if is_hi else "Look at the DeLorean driver door dot and pinch or press E to enter."
    if any(k in ql for k in ("orchard", "apple", "gold", "सेब", "गोल्ड")):
        return "गोल्डन ऑर्चर्ड में छह सेब रेलिक्स हैं, हर एक +100G देता है।" if is_hi else "The Golden Orchard holds six apple relics worth +100G each. Pinch close to collect."
    if any(k in ql for k in ("map", "village", "bridge", "tower", "नक्शा")):
        return "मैप में ड्रीम हाउस, स्टोन ब्रिज, नॉर्डिक विलेज और वॉचटावर उपलब्ध हैं।" if is_hi else "South Iceland sectors ready: Dream House, Stone Bridge, Nordic Village, Golden Orchard, Watchtower, Glacier Lookout."

    hf_token = os.environ.get("HF_TOKEN", "").strip()
    if hf_token and q:
        try:
            body = json.dumps({
                "model": os.environ.get("HF_MODEL", "meta-llama/Llama-3.2-1B-Instruct"),
                "messages": [
                    {"role": "system", "content": "You are OREGION 2, a concise spatial XR voice assistant. Reply in under 25 words without emojis."},
                    {"role": "user", "content": q},
                ],
                "max_tokens": 60,
            }).encode("utf-8")
            req = urllib.request.Request(
                "https://router.huggingface.co/v1/chat/completions",
                data=body,
                headers={"Authorization": f"Bearer {hf_token}", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                txt = data["choices"][0]["message"]["content"].strip()
                if txt:
                    return txt
        except Exception:
            pass

    if is_hi:
        return "ओरीजन टू सुन रहा है। मैप, वीडियो, म्यूज़िक या ट्रैवल रिपोर्ट्स खोलने के लिए कहें।"
    return f"OREGION 2 heard: {q[:60]}. Ready for map, video, music, travel reports, or UE 5.8 control." if q else "OREGION 2 voice ready in English and Hindi."

def speak_async(text):
    def _run():
        write_voice_caption(text)
        if os.path.exists(VOICE_SCRIPT):
            try:
                subprocess.run([sys.executable, VOICE_SCRIPT, text], check=False, creationflags=0x08000000 if os.name == "nt" else 0)
                return
            except Exception:
                pass
        time.sleep(3.5)
        write_voice_caption("")
    threading.Thread(target=_run, daemon=True).start()

class Oregion2Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        # Quiet clean logging (only errors or explicit stdout)
        return

    def _send_json(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self):
        ln = int(self.headers.get("Content-Length", "0") or "0")
        if ln <= 0 or ln > 1024 * 1024:
            return {}
        try:
            return json.loads(self.rfile.read(ln).decode("utf-8"))
        except Exception:
            return {}

    def _serve_media(self, path):
        fsize = os.path.getsize(path)
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        rng = self.headers.get("Range")
        start, end = 0, fsize - 1
        code = 200
        if rng and rng.startswith("bytes="):
            spec = rng[6:].split(",")[0].strip()
            if "-" in spec:
                s0, s1 = spec.split("-", 1)
                if s0.isdigit():
                    start = int(s0)
                if s1.isdigit():
                    end = min(fsize - 1, int(s1))
                code = 206
        if start > end or start >= fsize:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{fsize}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        length = end - start + 1
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Access-Control-Allow-Origin", "*")
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{fsize}")
        self.send_header("Content-Length", str(length))
        self.end_headers()
        with open(path, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                chunk = f.read(min(65536, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    break
                left -= len(chunk)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if p == "/api/health":
            self._send_json(200, {"ok": True, "service": "oregion2", "port": PORT, "media_count": len(list_media_files())})
            return
        if p == "/api/status":
            st = read_ue_status()
            with _LOCK:
                rew = _load_json("rewards.json", {"gold": 0, "xp": 0, "unlocked": []})
            st["gold_saved"] = rew.get("gold", 0)
            st["gold_total"] = max(st.get("gold", 0), rew.get("gold", 0))
            self._send_json(200, st)
            return
        if p == "/api/travel-reports":
            sector_q = (qs.get("sector", [""])[0] or "").strip().lower()
            items = [r for r in DEFAULT_REPORTS if (not sector_q or sector_q in r["sector"].lower() or sector_q in r["region"].lower() or sector_q in r["summary"].lower())]
            self._send_json(200, {"reports": items, "source": "local_south_iceland_seed"})
            return
        if p == "/api/news":
            self._send_json(200, {"news": DEFAULT_NEWS})
            return
        if p == "/api/alerts":
            st = read_ue_status()
            alerts = [{"level": "INFO", "text": f"OREGION 2 active | zone={st['zone']} | sync={int(st['oreg_sync']*100)}%"}]
            if st["zone"] == "EDGE":
                alerts.append({"level": "WARN", "text": "Approaching outer room boundary. Step slightly forward into GREEN SAFE zone."})
            if not st["online"]:
                alerts.append({"level": "INFO", "text": "UE 5.8 state offline; launch UE 5.8 JAW World from Apps."})
            self._send_json(200, {"alerts": alerts})
            return
        if p == "/api/sectors":
            st = read_ue_status()
            out = []
            for s in SECTORS:
                dm = round(math.hypot(st["px"] - s["ue_x"], st["py"] - s["ue_y"]) / 100.0, 1) if st["online"] else 0.0
                item = dict(s)
                item["dist_m"] = dm
                out.append(item)
            self._send_json(200, {"sectors": out, "player_px": st["px"], "player_py": st["py"]})
            return
        if p == "/api/media":
            self._send_json(200, {"media": list_media_files()})
            return
        if p.startswith("/api/media/"):
            mpath = find_media_path(p[len("/api/media/"):])
            if not mpath:
                self._send_json(404, {"error": "media_not_found"})
                return
            self._serve_media(mpath)
            return
        if p == "/api/messages":
            with _LOCK:
                msgs = _load_json("messages.json", DEFAULT_MESSAGES)
            self._send_json(200, {"messages": msgs})
            return
        if p == "/api/rewards":
            with _LOCK:
                rew = _load_json("rewards.json", {"gold": 0, "xp": 0, "unlocked": []})
            self._send_json(200, rew)
            return
        if p == "/api/settings":
            with _LOCK:
                cur = dict(DEFAULT_SETTINGS)
                cur.update(_load_json("settings.json", {}))
            self._send_json(200, cur)
            return
        if p == "/api/apps/list":
            apps = [{"id": k, "label": v["label"], "type": v["type"]} for k, v in SAFE_APPS.items()]
            self._send_json(200, {"apps": apps})
            return
        self._send_json(404, {"error": "not_found"})

    def do_POST(self):
        p = urllib.parse.urlparse(self.path).path
        body = self._read_json()

        if p == "/api/messages":
            txt = str(body.get("text", "")).strip()[:280]
            sender = str(body.get("sender", "USER")).strip()[:24] or "USER"
            if not txt:
                self._send_json(400, {"error": "empty_text"})
                return
            with _LOCK:
                msgs = _load_json("messages.json", list(DEFAULT_MESSAGES))
                entry = {"id": f"MSG-{len(msgs)+1}", "sender": sender, "text": txt, "ts": time.strftime("%H:%M")}
                msgs.append(entry)
                msgs = msgs[-50:]
                _save_json("messages.json", msgs)
            self._send_json(200, {"ok": True, "message": entry, "messages": msgs})
            return

        if p == "/api/rewards":
            delta = int(body.get("delta", 0))
            reason = str(body.get("reason", "")).strip()[:48]
            with _LOCK:
                rew = _load_json("rewards.json", {"gold": 0, "xp": 0, "unlocked": []})
                rew["gold"] = max(0, int(rew.get("gold", 0)) + delta)
                rew["xp"] = max(0, int(rew.get("xp", 0)) + max(0, delta))
                if reason and reason not in rew.get("unlocked", []):
                    rew.setdefault("unlocked", []).append(reason)
                _save_json("rewards.json", rew)
            self._send_json(200, {"ok": True, **rew})
            return

        if p == "/api/settings":
            with _LOCK:
                cur = dict(DEFAULT_SETTINGS)
                cur.update(_load_json("settings.json", {}))
                for k in DEFAULT_SETTINGS:
                    if k in body:
                        cur[k] = body[k]
                _save_json("settings.json", cur)
            self._send_json(200, {"ok": True, "settings": cur})
            return

        if p == "/api/auth/signup":
            uid = str(body.get("user_id", "")).strip()[:32]
            pw = str(body.get("password", ""))
            if not uid or len(pw) < 4:
                self._send_json(400, {"error": "invalid_credentials"})
                return
            with _LOCK:
                users = _load_json("users.json", {})
                if uid.lower() in users:
                    self._send_json(409, {"error": "user_exists"})
                    return
                salt = secrets.token_hex(12)
                role = "guide" if len(users) > 0 else "admin"
                users[uid.lower()] = {"user_id": uid, "salt": salt, "hash": _hash_password(pw, salt), "role": role}
                _save_json("users.json", users)
            self._send_json(200, {"ok": True, "user_id": uid, "role": role})
            return

        if p == "/api/auth/login":
            uid = str(body.get("user_id", "")).strip()[:32]
            pw = str(body.get("password", ""))
            with _LOCK:
                users = _load_json("users.json", {})
                u = users.get(uid.lower())
            if not u or not hmac.compare_digest(_hash_password(pw, u["salt"]), u["hash"]):
                self._send_json(401, {"error": "invalid_login"})
                return
            self._send_json(200, {"ok": True, "user_id": u["user_id"], "role": u.get("role", "explorer")})
            return

        if p == "/api/ai":
            prompt = str(body.get("prompt", "")).strip()
            lang = str(body.get("lang", "en-IN")).strip()
            speak_flag = bool(body.get("speak", True))
            reply = generate_ai_reply(prompt, lang)
            if speak_flag:
                speak_async(reply)
            self._send_json(200, {"ok": True, "reply": reply, "lang": lang})
            return

        if p == "/api/voice":
            text = str(body.get("text", "")).strip()
            lang = str(body.get("lang", "en-IN")).strip()
            if not text:
                text = generate_ai_reply("status", lang)
            speak_async(text)
            self._send_json(200, {"ok": True, "caption": text, "lang": lang, "engine": "elevenlabs_or_sapi"})
            return

        if p == "/api/apps/launch":
            app_id = str(body.get("id", "")).strip()
            spec = SAFE_APPS.get(app_id)
            if not spec:
                self._send_json(400, {"error": "unknown_app"})
                return
            try:
                if spec["type"] == "ue_cmd":
                    os.makedirs(os.path.dirname(UE_CMD_FILE), exist_ok=True)
                    with open(UE_CMD_FILE, "w", encoding="utf-8") as f:
                        f.write(spec["cmd"])
                else:
                    subprocess.Popen([spec["path"], *spec.get("args", [])], cwd=spec.get("cwd"),
                                     creationflags=0x08000000 if os.name == "nt" else 0)
                self._send_json(200, {"ok": True, "launched": app_id})
            except Exception as e:
                self._send_json(500, {"error": str(e)})
            return

        self._send_json(404, {"error": "not_found"})

def main():
    _ensure_data_dir()
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Oregion2Handler)
    print(f"[OREGION2] Service listening on http://0.0.0.0:{PORT} (media={len(list_media_files())})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()

if __name__ == "__main__":
    main()

"""OREGION 2 Spatial XR Shell for Unreal Engine 5.8.
Combines Meta Quest Horizon OS curved dock + Apple Vision Pro frosted glass panels
inside the live South Iceland UE 5.8 world with zero per-tick raytrace/disk stalls.

Controls:
  Tab : Toggle curved dock and active spatial panel
  1-9 : Open XR App window (Apps, Video, Music, Map, Travel, AI Voice, Messages, Settings, Identity)
  P   : Play / pause spatial video (via OREGION 2 service / MediaPlayer)
  Esc : Close active panel
"""
import json
import math
import os
import threading
import urllib.request
import unreal

_SERVICE_URL = "http://127.0.0.1:11245"

class Oregion2Shell:
    APPS = [
        ("1", "APPS",     "App Library",      (108, 224, 255)),
        ("2", "VIDEO",    "Spatial Cinema",   (255, 198, 108)),
        ("3", "MUSIC",    "Media & Music",    (168, 255, 192)),
        ("4", "MAP",      "Tactical Map",     (128, 212, 255)),
        ("5", "TRAVEL",   "Travel Reports",   (255, 224, 148)),
        ("6", "AI",       "AI Voice Hub",     (198, 168, 255)),
        ("7", "MESSAGES", "Comms & Msgs",     (138, 240, 220)),
        ("8", "SETTINGS", "Control Center",   (220, 232, 248)),
        ("9", "IDENTITY", "Identity & Gold",  (255, 214, 96)),
    ]

    def __init__(self, state):
        self.state = state
        self.level_lib = unreal.EditorLevelLibrary
        self.visible = False
        self.active_idx = 0
        self.open_anim = 0.0
        self.panel_body = None
        self.panel_header = None
        self.panel_text = None
        self.dock_bar = None
        self.dock_labels = []
        self.video_screen = None
        self.video_playing = False
        self.cached_lines = {}
        self.fetch_timer = 0.0
        self.prev_keys = {}
        self.perf_applied = False
        self._apply_smooth_cvars()
        self._spawn_actors()
        self._refresh_async()

    def _apply_smooth_cvars(self):
        if self.perf_applied:
            return
        self.perf_applied = True
        try:
            world = self.level_lib.get_editor_world()
            if world:
                for cmd in (
                    "t.MaxFPS 90",
                    "r.VSync 0",
                    "r.MotionBlurQuality 0",
                    "r.BloomQuality 2",
                    "r.OneFrameThreadLag 1",
                ):
                    unreal.SystemLibrary.execute_console_command(world, cmd)
            unreal.log("[OREGION2] Applied smooth XR CVars (MaxFPS=90, MotionBlur=0)")
        except Exception as e:
            unreal.log_warning(f"[OREGION2] CVars skipped: {e}")

    def _destroy_old(self):
        prefixes = ("OR2_Dock", "OR2_Panel", "OR2_Video", "OR2_Txt_")
        for a in list(self.level_lib.get_all_level_actors()):
            lbl = a.get_actor_label()
            if any(lbl.startswith(p) for p in prefixes):
                self.level_lib.destroy_actor(a)

    def _mk_mesh(self, lbl, mesh, mat, sc):
        a = self.level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, -5000))
        a.set_actor_label(lbl)
        if mesh:
            a.static_mesh_component.set_static_mesh(mesh)
        if mat:
            a.static_mesh_component.set_material(0, mat)
        a.set_actor_scale3d(unreal.Vector(sc[0], sc[1], sc[2]))
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        a.set_is_temporarily_hidden_in_editor(True)
        self.state.walk_ignore.append(a)
        return a

    def _mk_text(self, lbl, rgb, size_cm, align=unreal.HorizTextAligment.EHTA_CENTER):
        a = self.level_lib.spawn_actor_from_class(unreal.TextRenderActor, unreal.Vector(0, 0, -5000))
        a.set_actor_label(lbl)
        tc = a.text_render
        tc.set_horizontal_alignment(align)
        tc.set_vertical_alignment(unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
        tc.set_world_size(size_cm)
        tc.set_text_render_color(unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=235))
        tc.set_text("")
        a.set_is_temporarily_hidden_in_editor(True)
        self.state.walk_ignore.append(a)
        return a

    def _spawn_actors(self):
        self._destroy_old()
        cube = unreal.load_asset("/Engine/BasicShapes/Cube")
        m_glass = unreal.load_asset("/Game/Oregion2/Materials/M_Oregion2Glass") or unreal.load_asset("/Game/JAWS/Materials/M_QuestHand")
        m_dock = unreal.load_asset("/Game/Oregion2/Materials/M_Oregion2Dock") or m_glass
        m_vid = unreal.load_asset("/Game/Oregion2/Materials/M_Oregion2VideoScreen") or m_glass

        self.dock_bar = self._mk_mesh("OR2_DockBar", cube, m_dock, (0.04, 1.95, 0.16))
        self.panel_body = self._mk_mesh("OR2_PanelBody", cube, m_glass, (0.03, 1.75, 0.98))
        self.video_screen = self._mk_mesh("OR2_VideoScreen", cube, m_vid, (0.02, 1.56, 0.88))
        self.panel_header = self._mk_text("OR2_Txt_Header", (132, 232, 255), 8.5)
        self.panel_text = self._mk_text("OR2_Txt_Body", (236, 244, 255), 5.6)

        self.dock_labels = []
        for idx, (_k, code, _title, rgb) in enumerate(self.APPS):
            self.dock_labels.append(self._mk_text(f"OR2_Txt_Dock_{idx}", rgb, 4.4))
        unreal.log("[OREGION2] Spawned curved dock + Vision Pro glass XR shell (Tab to toggle)")

    def _fetch_json(self, path):
        try:
            with urllib.request.urlopen(_SERVICE_URL + path, timeout=1.5) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            return None

    def _refresh_async(self):
        def _run():
            st = self._fetch_json("/api/status") or {}
            tr = self._fetch_json("/api/travel-reports") or {}
            md = self._fetch_json("/api/media") or {}
            ms = self._fetch_json("/api/messages") or {}
            rw = self._fetch_json("/api/rewards") or {}
            sc = self._fetch_json("/api/sectors") or {}
            ap = self._fetch_json("/api/apps/list") or {}

            self.cached_lines["APPS"] = "\n".join(
                f"[{i+1}] {a.get('label','?')}" for i, a in enumerate((ap.get("apps") or [])[:7])
            ) or "1:Apps 2:Video 3:Music 4:Map 5:Travel\n6:AI Voice 7:Messages 8:Settings 9:ID\nStart oregion2_service.py for PC apps"

            vids = [m["name"] for m in (md.get("media") or []) if m.get("kind") == "video"]
            auds = [m["name"] for m in (md.get("media") or []) if m.get("kind") == "audio"]
            self.cached_lines["VIDEO"] = (
                f"CINEMA: {vids[0] if vids else 'oregion2_demo.mp4'}\n"
                f"STATE: {'PLAYING' if self.video_playing else 'PAUSED'}  [P: TOGGLE]\n"
                "Range-streamed via :11245 to Phone + UE5"
            )
            self.cached_lines["MUSIC"] = "\n".join(a[:40] for a in auds[:4]) or "Grape OS MP3 library via :11245/api/media"
            self.cached_lines["MAP"] = "\n".join(
                f"{s['code']} {s['name']} ({s.get('dist_m',0):.0f}m)" for s in (sc.get("sectors") or [])[:6]
            ) or "South Iceland offline waypoints ready\n[M] cycles sky-pillar beacon"
            self.cached_lines["TRAVEL"] = "\n".join(
                f"{r['id']} {r['sector']} [{r['status']}] +{r['reward']}G" for r in (tr.get("reports") or [])[:5]
            ) or "TR-ISL-00..05 South Iceland CLEAR"
            self.cached_lines["AI"] = (
                "EN/HI MULTILINGUAL VOICE (NO MODAL)\n"
                f"ElevenLabs: {'READY' if st.get('elevenlabs_configured') else 'SAPI FALLBACK'}\n"
                "Press [V] for floating graffiti caption"
            )
            self.cached_lines["MESSAGES"] = "\n".join(
                f"{m['sender']}: {m['text'][:42]}" for m in (ms.get("messages") or [])[-4:]
            ) or "Comms ready via :11245/api/messages"
            self.cached_lines["SETTINGS"] = (
                f"ZONE: {st.get('zone','IDLE')}  SYNC: {int(st.get('oreg_sync',0)*100)}%\n"
                f"STEPS: {st.get('oreg_steps',0)}  SENSORS: {st.get('oreg_mask','0x000')}\n"
                "FPS Target: 90 | Close-Range Guard: ON"
            )
            self.cached_lines["IDENTITY"] = (
                f"GOLD: {rw.get('gold', self.state.gold_points)}G  XP: {rw.get('xp', 0)}\n"
                "Grape OS Identity + Rewards Synced"
            )
        threading.Thread(target=_run, daemon=True).start()

    def _edge(self, vk):
        now = self.state.key_down(vk)
        prev = self.prev_keys.get(vk, False)
        self.prev_keys[vk] = now
        return now and not prev

    def tick(self, dt, cx, cy, cz, yaw, pitch):
        if self._edge(0x09):  # Tab
            self.visible = not self.visible
            unreal.log(f"[OREGION2] Spatial shell {'OPEN' if self.visible else 'HIDDEN'}")
        if self._edge(0x1B) and self.visible:  # Esc
            self.visible = False
        if self._edge(0x50):  # P
            self.video_playing = not self.video_playing
            self.state.last_notif = "VIDEO PLAYING" if self.video_playing else "VIDEO PAUSED"
            self.state.notif_timer = 2.2
            self._refresh_async()
        for idx in range(len(self.APPS)):
            if self._edge(0x31 + idx):  # Keys 1..9
                self.active_idx = idx
                self.visible = True
                self._refresh_async()

        target = 1.0 if self.visible else 0.0
        self.open_anim += (target - self.open_anim) * min(1.0, dt * 10.0)
        if self.open_anim < 0.02:
            for a in [self.dock_bar, self.panel_body, self.video_screen, self.panel_header, self.panel_text] + self.dock_labels:
                if a:
                    a.set_is_temporarily_hidden_in_editor(True)
            return

        self.fetch_timer += dt
        if self.fetch_timer >= 2.0:
            self.fetch_timer = 0.0
            self._refresh_async()

        yr = math.radians(yaw)
        pr = math.radians(pitch)
        fx, fy, fz = math.cos(pr) * math.cos(yr), math.cos(pr) * math.sin(yr), math.sin(pr)
        rx, ry = -math.sin(yr), math.cos(yr)
        ux, uy, uz = -math.sin(pr) * math.cos(yr), -math.sin(pr) * math.sin(yr), math.cos(pr)
        face_rot = unreal.Rotator(pitch=-pitch, yaw=yaw + 180.0, roll=0.0)
        box_rot = unreal.Rotator(pitch=pitch, yaw=yaw, roll=0.0)

        sc = self.open_anim
        d_pan = 215.0 + (1.0 - sc) * 32.0
        px = cx + fx * d_pan
        py = cy + fy * d_pan
        pz = cz + fz * d_pan + ux * 0.0 + uz * 4.0

        _k, code, title, rgb = self.APPS[self.active_idx]
        is_video = (code == "VIDEO")

        if self.panel_body:
            self.panel_body.set_actor_location_and_rotation(unreal.Vector(px, py, pz), box_rot, False, False)
            self.panel_body.set_actor_scale3d(unreal.Vector(0.03, 1.75 * sc, 0.98 * sc))
            self.panel_body.set_is_temporarily_hidden_in_editor(False)
        if self.video_screen:
            self.video_screen.set_actor_location_and_rotation(
                unreal.Vector(px - fx * 3.0, py - fy * 3.0, pz - fz * 3.0), box_rot, False, False)
            self.video_screen.set_actor_scale3d(unreal.Vector(0.02, 1.50 * sc, 0.72 * sc))
            self.video_screen.set_is_temporarily_hidden_in_editor(not is_video)
        if self.panel_header:
            self.panel_header.set_actor_location_and_rotation(
                unreal.Vector(px - fx * 4.5 + ux * 36.0, py - fy * 4.5 + uy * 36.0, pz - fz * 4.5 + uz * 36.0),
                face_rot, False, False)
            self.panel_header.text_render.set_text(f"OREGION 2  |  {title.upper()}")
            self.panel_header.set_is_temporarily_hidden_in_editor(False)
        if self.panel_text:
            body = self.cached_lines.get(code, "Loading...")
            if is_video:
                body = f"{'PLAYING' if self.video_playing else 'PAUSED'}  [P: TOGGLE]\n{body}"
            self.panel_text.set_actor_location_and_rotation(
                unreal.Vector(px - fx * 5.0 - ux * 4.0, py - fy * 5.0 - uy * 4.0, pz - fz * 5.0 - uz * 4.0),
                face_rot, False, False)
            self.panel_text.text_render.set_text(body)
            self.panel_text.set_is_temporarily_hidden_in_editor(False)

        # Curved Quest-style bottom dock
        d_dock = 195.0
        dx = cx + fx * d_dock - ux * 60.0
        dy = cy + fy * d_dock - uy * 60.0
        dz = cz + fz * d_dock - uz * 60.0
        if self.dock_bar:
            self.dock_bar.set_actor_location_and_rotation(unreal.Vector(dx, dy, dz), box_rot, False, False)
            self.dock_bar.set_actor_scale3d(unreal.Vector(0.04, 1.98 * sc, 0.16 * sc))
            self.dock_bar.set_is_temporarily_hidden_in_editor(False)
        n = len(self.dock_labels)
        for i, lbl_act in enumerate(self.dock_labels):
            if not lbl_act:
                continue
            off = (i - (n - 1) * 0.5) * 19.5
            curve_fwd = (off * off) * 0.0022
            lx = dx + rx * off - fx * (4.0 + curve_fwd)
            ly = dy + ry * off - fy * (4.0 + curve_fwd)
            lz = dz - fz * (4.0 + curve_fwd) + (4.0 if i == self.active_idx else 0.0)
            lbl_act.set_actor_location_and_rotation(unreal.Vector(lx, ly, lz), face_rot, False, False)
            tag = self.APPS[i][1][:4]
            lbl_act.text_render.set_text(f"[{tag}]" if i == self.active_idx else tag)
            lbl_act.set_is_temporarily_hidden_in_editor(False)

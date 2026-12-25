"""OREGION 2 Standalone Apple Vision Pro MR Passthrough Controller (UE 5.8).
- Displays live real-world camera feed from JAWcore (F:\\JAWP\\oregion2\\Saved\\live_cam.bmp)
  on OR2_PassthroughBG right behind the floating rounded Vision Pro glass UI panels.
- Analyzes live room brightness + ambient RGB color temperature to adapt passthrough tint.
- Receives JORG (UDP :11242) for gimbal-lock-free head-look & live Ring Manager scaling.
- Receives JAWH (UDP :11236) for 3D glowing hand pointer + pinch ring directly in front of apps.
- Always uses explicit keyword args on unreal.Rotator(roll=..., pitch=..., yaw=...).
"""
import ctypes
import json
import math
import os
import socket
import struct
import subprocess
import sys
import unreal

_LIVE_BMP = r"F:\JAWP\oregion2\Saved\live_cam.bmp"
_SETTINGS_JSON = r"F:\JAWP\oregion2\data\settings.json"
_VOICE_SCRIPT = r"F:\JAWP\JAW_UE\Scripts\jaw_ue_voice.py"
_JAWH_MAGIC = 0x4A415748  # "JAWH" little-endian (b"HWAJ")
_JAWH_LANDMARKS_OFFSET = 32  # magic(4)+ver(2)+hi(1)+grab(1)+seq(4)+ts(8)+conf(4)+gs(4)+pinch(4)
_SKINS = (
    ("PASSTHROUGH", None),
    ("GLASS_DARK", (0.04, 0.06, 0.11)),
    ("AURORA", (0.03, 0.12, 0.18)),
    ("ICELAND_MIST", (0.16, 0.21, 0.26)),
    ("WARM_CEDAR", (0.16, 0.10, 0.07)),
)
_guard = False

def _is_headless():
    cmd = " ".join(sys.argv).lower()
    return ("-nullrhi" in cmd) or ("-unattended" in cmd) or ("unrealeditor-cmd" in sys.executable.lower())

def _sample_bmp_stats(path):
    """Fast pure-Python sample of 24-bit top-down BMP ambient luminance & RGB tint (zero deps)."""
    try:
        with open(path, "rb") as f:
            hdr = f.read(54)
            if len(hdr) < 54 or hdr[:2] != b"BM":
                return None
            w = struct.unpack_from("<i", hdr, 18)[0]
            h = abs(struct.unpack_from("<i", hdr, 22)[0])
            off = struct.unpack_from("<I", hdr, 10)[0]
            if w <= 0 or h <= 0:
                return None
            row_b = ((w * 3 + 3) // 4) * 4
            r_sum = g_sum = b_sum = cnt = 0
            for sy in range(0, h, max(1, h // 8)):
                f.seek(off + sy * row_b)
                row = f.read(w * 3)
                for sx in range(0, w, max(1, w // 12)):
                    i = sx * 3
                    if i + 2 < len(row):
                        b_sum += row[i]
                        g_sum += row[i + 1]
                        r_sum += row[i + 2]
                        cnt += 1
            if cnt == 0:
                return None
            return (r_sum / (cnt * 255.0), g_sum / (cnt * 255.0), b_sum / (cnt * 255.0))
    except Exception:
        return None

class Oregion2VisionApp:
    def __init__(self):
        self.ue_sub = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
        self.level_lib = unreal.EditorLevelLibrary
        self.user32 = ctypes.windll.user32 if sys.platform == "win32" else None
        self.initialized = False
        self.init_delay = 1.0
        self.passthrough_actor = None
        self.cam_mid = None
        self.rings = {}
        self.hand_dots = [None, None]
        self.prev_keys = {}
        self.cam_timer = 0.0
        self.settings_timer = 0.0
        self.last_bmp_mtime = 0.0
        self.last_settings_mtime = 0.0
        self.default_bg_tex = None
        self.hide_camera = False
        self.skin_index = 0
        self.cam_yaw = 0.0
        self.cam_pitch = 0.0
        self.oreg_ring_scale = 1.0
        self.oreg_zone = 0
        self.show_ui = True
        self.ui_actors = []
        self.media_player = None
        self.video_playing = False

        self.sock_org = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock_org.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock_org.bind(("127.0.0.1", 11242))
            self.sock_org.setblocking(False)
        except Exception:
            self.sock_org = None

        self.sock_hand = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock_hand.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock_hand.bind(("127.0.0.1", 11236))
            self.sock_hand.setblocking(False)
            unreal.log("[OR2_VOS] Listening for JAWcore hand/pinch packets on UDP :11236")
        except Exception:
            self.sock_hand = None

    def key_down(self, vk):
        return bool(self.user32 and (self.user32.GetAsyncKeyState(vk) & 0x8000) != 0)

    def edge(self, vk):
        now = self.key_down(vk)
        prev = self.prev_keys.get(vk, False)
        self.prev_keys[vk] = now
        return now and not prev

    def init_scene(self):
        world = self.level_lib.get_editor_world()
        if world:
            for cmd in ("t.MaxFPS 90", "r.VSync 0", "r.MotionBlurQuality 0"):
                unreal.SystemLibrary.execute_console_command(world, cmd)

        self.ui_actors = []
        self.rings = {}
        for a in list(self.level_lib.get_all_level_actors()):
            lbl = a.get_actor_label()
            if lbl == "OR2_PassthroughBG":
                self.passthrough_actor = a
                try:
                    m_base = unreal.load_asset("/Game/Oregion2/Materials/M_VOS_Passthrough")
                    if m_base:
                        self.cam_mid = a.static_mesh_component.create_and_set_material_instance_dynamic_from_material(0, m_base)
                        self.cam_mid.set_vector_parameter_value("CamTint", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
                except Exception as e:
                    unreal.log_warning(f"[OR2_VOS] Dynamic cam material skipped: {e}")
            elif lbl.startswith("OR2_VOS_"):
                self.ui_actors.append(a)
            elif lbl.startswith("OR2_FloorRing_"):
                self.rings[lbl] = a
            elif lbl.startswith("OR2_HandDot_"):
                self.level_lib.destroy_actor(a)

        # Spawn sleek glowing L/R hand pointer beads (driven live by JAWH UDP :11236!)
        sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
        m_safe = unreal.load_asset("/Game/Oregion2/Materials/M_Or2RingSafe")
        m_walk = unreal.load_asset("/Game/Oregion2/Materials/M_Or2RingWalk")
        for i in range(2):
            hd = self.level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(280.0, 0.0, 162.0))
            hd.set_actor_label(f"OR2_HandDot_{i}")
            if sphere:
                hd.static_mesh_component.set_static_mesh(sphere)
            if i == 0 and m_walk:
                hd.static_mesh_component.set_material(0, m_walk)
            elif i == 1 and m_safe:
                hd.static_mesh_component.set_material(0, m_safe)
            hd.set_actor_scale3d(unreal.Vector(0.08, 0.08, 0.08))
            hd.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            hd.set_is_temporarily_hidden_in_editor(True)
            self.hand_dots[i] = hd

        # Frame the entire Vision Pro Home View + Sidebar + Dock + Status + Side Cards cleanly!
        self.ue_sub.set_level_viewport_camera_info(
            unreal.Vector(0.0, 0.0, 162.0),
            unreal.Rotator(roll=0.0, pitch=0.0, yaw=0.0))

        # Switch viewport cleanly into Game View (no gizmos or icons)
        try:
            les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
            if les and hasattr(les, "editor_set_game_view"):
                les.editor_set_game_view(True)
        except Exception:
            pass

        self.default_bg_tex = unreal.load_asset("/Engine/EngineResources/DefaultTexture")
        self._load_settings_if_changed()
        self._apply_skin_and_cam(force=True)
        self.initialized = True
        unreal.log("[OR2_VOS] Apple Vision Pro Passthrough Spatial OS READY! (H=HideCam, S=CycleSkin, Tab=ToggleUI, V=Voice)")

    def _load_settings_if_changed(self):
        if not os.path.exists(_SETTINGS_JSON):
            return
        try:
            mt = os.path.getmtime(_SETTINGS_JSON)
            if mt == self.last_settings_mtime:
                return
            self.last_settings_mtime = mt
            with open(_SETTINGS_JSON, "r", encoding="utf-8") as f:
                data = json.load(f)
            if "hideCamera" in data:
                self.hide_camera = bool(data["hideCamera"])
            skin_name = str(data.get("activeSkin", "")).upper()
            for idx, (name, _rgb) in enumerate(_SKINS):
                if name == skin_name:
                    self.skin_index = idx
                    break
        except Exception as e:
            unreal.log_warning(f"[OR2_VOS] Settings read skipped: {e}")

    def _apply_skin_and_cam(self, force=False):
        if not self.cam_mid:
            return
        skin_name, tint_rgb = _SKINS[self.skin_index]
        use_live_cam = (not self.hide_camera) and (tint_rgb is None)
        if not use_live_cam:
            rgb = tint_rgb if tint_rgb is not None else (0.04, 0.06, 0.11)
            if self.default_bg_tex:
                self.cam_mid.set_texture_parameter_value("CamTex", self.default_bg_tex)
            self.cam_mid.set_vector_parameter_value(
                "CamTint", unreal.LinearColor(rgb[0] * 12.0, rgb[1] * 12.0, rgb[2] * 12.0, 1.0))
            if force:
                unreal.log(f"[OR2_VOS] Background skin={skin_name} hide_camera={self.hide_camera}")
            return
        self._refresh_passthrough(force=force)

    def _refresh_passthrough(self, force=False):
        if not self.cam_mid or self.hide_camera or _SKINS[self.skin_index][1] is not None:
            return
        if not os.path.exists(_LIVE_BMP):
            return
        try:
            mt = os.path.getmtime(_LIVE_BMP)
            if not force and mt == self.last_bmp_mtime:
                return
            self.last_bmp_mtime = mt
            world = self.level_lib.get_editor_world()
            tex = unreal.RenderingLibrary.import_file_as_texture2d(world, _LIVE_BMP)
            if tex:
                self.cam_mid.set_texture_parameter_value("CamTex", tex)
                stats = _sample_bmp_stats(_LIVE_BMP)
                if stats:
                    avg_l = (stats[0] + stats[1] + stats[2]) / 3.0
                    boost = max(0.85, min(1.55, 0.55 / max(0.18, avg_l)))
                    self.cam_mid.set_vector_parameter_value("CamTint", unreal.LinearColor(boost, boost, boost, 1.0))
        except Exception as e:
            unreal.log_warning(f"[OR2_VOS] Passthrough refresh skipped: {e}")

    def poll_sensors_and_hands(self):
        if self.sock_org:
            for _ in range(12):
                try:
                    data, _ = self.sock_org.recvfrom(128)
                except Exception:
                    break
                if len(data) >= 68 and data[:4] == b"JORG":
                    _m, flags, _g = struct.unpack("<HBB", data[4:8])
                    _wx, _wy, _h, _vf, _vr, yaw_d, pitch_d, _rl, _by, _sq = struct.unpack("<10f", data[8:48])
                    self.oreg_zone = int(data[56])
                    rs = int(data[57])
                    if 40 <= rs <= 250:
                        self.oreg_ring_scale = rs * 0.01
                    if flags & 0x01:
                        self.cam_yaw = max(-50.0, min(50.0, yaw_d))
                        self.cam_pitch = max(-35.0, min(35.0, pitch_d))

        if self.sock_hand:
            for _ in range(8):
                try:
                    data, _ = self.sock_hand.recvfrom(1200)
                except Exception:
                    break
                if len(data) >= 32 and data[:4] == b"JAWM":
                    pass
                elif len(data) >= _JAWH_LANDMARKS_OFFSET + 21 * 12 and struct.unpack_from("<I", data, 0)[0] == _JAWH_MAGIC:
                    hi = int(data[6])
                    grab = (data[7] != 0)
                    if hi in (0, 1) and self.hand_dots[hi]:
                        # Map index tip (landmark 8) into front floating interaction plane
                        off = _JAWH_LANDMARKS_OFFSET + 8 * 12
                        lx, ly, lz = struct.unpack_from("<fff", data, off)
                        y_pos = max(-220.0, min(220.0, ly * 480.0))
                        z_pos = max(60.0, min(280.0, 162.0 + lz * 280.0))
                        sc = 0.14 if grab else 0.08
                        self.hand_dots[hi].set_actor_location(unreal.Vector(292.0, y_pos, z_pos), False, False)
                        self.hand_dots[hi].set_actor_scale3d(unreal.Vector(sc, sc, sc))
                        self.hand_dots[hi].set_is_temporarily_hidden_in_editor(False)

    def tick(self, dt):
        dt = max(0.001, min(0.08, float(dt)))
        if not self.initialized:
            self.init_delay -= dt
            if self.init_delay <= 0.0:
                self.init_scene()
            return

        if self.edge(0x09):  # Tab toggles UI visibility
            self.show_ui = not self.show_ui
            for a in self.ui_actors:
                a.set_is_temporarily_hidden_in_editor(not self.show_ui)

        if self.edge(0x48):  # H toggles Hide Camera passthrough
            self.hide_camera = not self.hide_camera
            self._apply_skin_and_cam(force=True)

        if self.edge(0x53):  # S cycles Apple Vision Pro-style environment skins
            self.skin_index = (self.skin_index + 1) % len(_SKINS)
            self._apply_skin_and_cam(force=True)

        if self.edge(0x56) and os.path.exists(_VOICE_SCRIPT):  # V triggers EN/HI headless voice
            try:
                subprocess.Popen([sys.executable, _VOICE_SCRIPT], creationflags=0x08000000)
            except Exception:
                pass

        self.settings_timer += dt
        if self.settings_timer >= 1.0:
            self.settings_timer = 0.0
            prev_state = (self.hide_camera, self.skin_index)
            self._load_settings_if_changed()
            if (self.hide_camera, self.skin_index) != prev_state:
                self._apply_skin_and_cam(force=True)

        self.cam_timer += dt
        if self.cam_timer >= 0.25:  # ~4 Hz smooth non-blocking room passthrough update
            self.cam_timer = 0.0
            self._apply_skin_and_cam(force=False)

        self.poll_sensors_and_hands()

        # Apply live Ring Manager scale to floor rings
        for lbl, bd in (("OR2_FloorRing_Edge", 2.40), ("OR2_FloorRing_Run", 1.45), ("OR2_FloorRing_Walk", 0.72), ("OR2_FloorRing_Safe", 0.38)):
            ra = self.rings.get(lbl)
            if ra:
                sd = bd * self.oreg_ring_scale
                ra.set_actor_scale3d(unreal.Vector(sd, sd, 0.01))

        self.ue_sub.set_level_viewport_camera_info(
            unreal.Vector(0.0, 0.0, 162.0),
            unreal.Rotator(roll=0.0, pitch=self.cam_pitch, yaw=self.cam_yaw))

if not _is_headless() and not _guard:
    _guard = True
    _or2_vos = Oregion2VisionApp()
    unreal.register_slate_post_tick_callback(_or2_vos.tick)
    unreal.log("[OR2_VOS] Installed Apple Vision Pro MR Passthrough controller!")

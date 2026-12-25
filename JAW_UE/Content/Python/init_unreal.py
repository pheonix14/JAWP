"""JAW Live Interactive World Controller (auto-loaded by UnrealEditor.exe).
Features:
- Real grounded Kara avatar (14 SkeletalMesh parts locked together) + Space jump + gravity
- Walkable Dream Glass & Cedar House (open doorway, wood floor, glowing hearth, interior stairs, rooftop deck, ladder)
- Smooth 1.25s gullwing-door Enter/Exit DeLorean animation on keyboard 'E' or phone pinch
- Visible L/R driver hands inside the DeLorean cockpit (grip steering wheel + R hand animates to gear shifter on shift!)
- Real drivable DeLorean with 5-speed + Reverse gears (W/S, A/D, G/LeftShift up, B/LeftCtrl down)
- Native phone gyroscope look via UDP :11242 (zero Windows mouse hijacking!)
- Autonomous demo/test command interface (ENTER, EXIT, DRIVE_DEMO, HOUSE_INSIDE, ROOF_VIEW, EXTERIOR_VIEW)
"""
import ctypes
import math
import os
import socket
import struct
import sys
import unreal

_running_guard = False

def _is_headless():
    cmd = " ".join(sys.argv).lower()
    return ("-nullrhi" in cmd) or ("-unattended" in cmd) or ("unrealeditor-cmd" in sys.executable.lower())

def _rot_xy(lx, ly, yaw_deg):
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return lx * c - ly * s, lx * s + ly * c

def _ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)

def _lerp(a, b, t):
    return a + (b - a) * t

def _lerp_angle(a, b, t):
    d = (b - a + 180.0) % 360.0 - 180.0
    return a + d * t

class JawLiveState:
    def __init__(self):
        self.ue_sub = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
        self.level_lib = unreal.EditorLevelLibrary
        self.car_parts = []
        self.kara_parts = []
        self.walk_ignore = []
        self.door_dot = None
        self.house_actor = None
        self.hand_l = None
        self.hand_r = None
        self.forearm_l = None
        self.forearm_r = None
        self.shifter_knob = None
        self.steer_glow = None
        self.door_glow_house = None
        self.house_door_open = False
        self.house_door_panel = None

        self.car_x = 9434.2
        self.car_y = 24434.6
        self.car_z = 8996.1
        self.car_yaw = -66.4
        self.car_speed = 0.0
        self.steer_angle = 0.0
        self.gear = 1  # 0=R, 1=N, 2=1..6=5
        self.gear_max_spd = [240.0, 0.0, 300.0, 520.0, 780.0, 1100.0, 1500.0]
        self.shift_anim_t = 0.0
        self.last_gear = 1

        # Player grounded state
        self.px = 9180.0
        self.py = 24720.0
        self.pz = 9000.0
        self.vz = 0.0
        self.on_ground = True
        self.cam_yaw = -58.0
        self.cam_pitch = -6.0
        self.gyro_yaw = 0.0
        self.gyro_pitch = 0.0
        self.raw_gyro_yaw = 0.0
        self.raw_gyro_pitch = 0.0
        self.gyro_ref_yaw = None
        self.gyro_ref_pitch = None
        self.base_cam_yaw = -58.0
        self.base_cam_pitch = 0.0  # Real-world horizon = 0 deg (+ up at sky, - down at ground rings)
        self.oreg_prev_x = None
        self.oreg_prev_y = None
        self.oreg_pending_fwd_cm = 0.0
        self.oreg_pending_right_cm = 0.0
        self.oreg_height_cm = 0.0
        self.oreg_sync = 0.0
        self.oreg_mask = 0
        self.oreg_steps = 0
        self.oreg_zupt = True
        self.oreg_zone = 0
        self.oreg_ring_scale = 1.0
        self.oreg_room_lat_m = 0.0
        self.oreg_room_dep_m = 0.0
        self.oreg_got_first = False
        self.car_toggle_cooldown = 0.0
        self.gold_points = 0
        self.collected_relics = set()
        self.visited_sectors = set()
        self.relic_actors = []
        self.sector_points = []
        self.last_notif = ""
        self.notif_timer = 0.0
        self.hud_compass = None
        self.hud_report = None
        self.hud_caption = None
        self.waypoint_beam = None
        self.waypoint_idx = 0
        self.waypoint_cached_idx = -1
        self.waypoint_cached_z = 9000.0
        self.voice_poll_timer = 0.0
        self.cached_voice_txt = ""
        self.or2_shell = None
        self.prev_m = False
        self.prev_v = False
        self.voice_caption_file = r"F:\JAWP\JAW_UE\Saved\jaw_voice_caption.txt"
        self.field_reports = [
            ("Nordic Village",      "TR-ISL-02: Stone Bridge -> Nordic Village | +50G"),
            ("Golden Orchard",      "TR-ISL-03: Apple Orchard -> Watchtower | +100G"),
            ("Stone Bridge",        "TR-ISL-01: DeLorean -> Stone Bridge -> Village"),
            ("Basalt Watchtower",   "TR-ISL-04: Watchtower Beacon | Ridge Lookout"),
            ("Glacier Lookout",     "TR-ISL-05: Glacier Ridge | Scenic Vista Clear"),
            ("Dream House",         "TR-ISL-00: Dream Glass House | Hearth Lit"),
        ]
        self.zone_rings = {}
        self.zone_dot = None
        self.zone_origin_xy = None
        self.did_immersive = False

        # Mode: OUTSIDE | ENTERING | SEATED | EXITING
        self.mode = "OUTSIDE"
        self.anim_t = 0.0
        self.anim_dur = 3.2  # calm smooth enter/exit animation
        self.anim_start_loc = (self.px, self.py, self.pz + 162.0)
        self.anim_start_rot = (self.cam_pitch, self.cam_yaw)

        # Automated drive demo state
        self.demo_drive_t = 0.0
        self.demo_driving = False

        self.prev_e = False
        self.prev_g = False
        self.prev_b = False
        self.prev_c = False
        self.third_person = False
        self.initialized = False
        self.init_delay = 1.6
        self.frame_count = 0

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.sock.bind(("127.0.0.1", 11242))
            self.sock.setblocking(False)
            unreal.log("[JAW_LIVE] Listening for JORG (JAWS OREGION) on UDP 127.0.0.1:11242")
        except Exception as e:
            unreal.log_warning(f"[JAW_LIVE] UDP bind :11242 skipped: {e}")
            self.sock = None

        self.user32 = ctypes.windll.user32 if sys.platform == "win32" else None
        self.cmd_file = r"F:\JAWP\JAW_UE\Saved\jaw_live_cmd.txt"
        self.state_file = r"F:\JAWP\JAW_UE\Saved\jaw_live_state.txt"

    def trace_walk_surface(self, x, y, from_z, fallback):
        """Trace terrain (and Dream House floor/stairs/roof ONLY when inside house footprint)."""
        world = self.level_lib.get_editor_world()
        if not world:
            return fallback
        ignore = list(self.walk_ignore)
        if self.house_actor:
            hl = self.house_actor.get_actor_location()
            in_house = (abs(x - float(hl.x)) < 560.0 and abs(y - float(hl.y)) < 480.0)
            if not in_house:
                ignore.append(self.house_actor)
        start_z = max(float(from_z) + 550.0, 14000.0)
        res = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, start_z), unreal.Vector(x, y, -5000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore,
            unreal.DrawDebugTrace.NONE, True)
        if res and res.to_tuple()[0]:
            return float(res.to_tuple()[4].z)
        return fallback

    def trace_terrain_only(self, x, y, fallback, ignore_list):
        world = self.level_lib.get_editor_world()
        if not world:
            return fallback
        res = unreal.SystemLibrary.line_trace_single(
            world, unreal.Vector(x, y, 42000.0), unreal.Vector(x, y, -5000.0),
            unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, ignore_list,
            unreal.DrawDebugTrace.NONE, True)
        if res and res.to_tuple()[0]:
            return float(res.to_tuple()[4].z)
        return fallback

    def spawn_cockpit_hands(self):
        # Clean visible L/R driver hands + forearms + glowing steering-wheel beacon + glowing gear knob!
        for lbl in ("JAW_Hand_L", "JAW_Hand_R", "JAW_ForeArm_L", "JAW_ForeArm_R", "JAW_GearKnob", "JAW_SteeringGlow", "DREAM_DoorGlow", "DREAM_WinGlow"):
            for a in list(self.level_lib.get_all_level_actors()):
                if a.get_actor_label() == lbl:
                    self.level_lib.destroy_actor(a)
        sphere = unreal.load_asset("/Engine/BasicShapes/Sphere")
        cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
        m_quest_hand = unreal.load_asset("/Game/JAWS/Materials/M_QuestHand")
        m_quest_ring = unreal.load_asset("/Game/JAWS/Materials/M_QuestPinchRing")
        m_skin = m_quest_hand if m_quest_hand else unreal.load_asset("/Game/SouthIceland/Materials/M_HeroSkin")
        m_sleeve = m_quest_hand if m_quest_hand else unreal.load_asset("/Game/SouthIceland/Materials/M_HeroJeans")
        m_knob = unreal.load_asset("/Game/JAWS/Materials/M_DoorRedDot")
        m_ember = m_quest_ring if m_quest_ring else unreal.load_asset("/Game/Dream/Materials/M_DreamEmber")

        def mk(lbl, mesh, mat, sc):
            a = self.level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(self.car_x, self.car_y, self.car_z + 100.0))
            a.set_actor_label(lbl)
            if mesh: a.static_mesh_component.set_static_mesh(mesh)
            if mat: a.static_mesh_component.set_material(0, mat)
            a.set_actor_scale3d(unreal.Vector(sc[0], sc[1], sc[2]))
            a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            return a

        self.hand_l = mk("JAW_Hand_L", sphere, m_skin, (0.095, 0.115, 0.065))
        self.hand_r = mk("JAW_Hand_R", sphere, m_skin, (0.095, 0.115, 0.065))
        self.forearm_l = mk("JAW_ForeArm_L", cyl, m_sleeve, (0.065, 0.065, 0.28))
        self.forearm_r = mk("JAW_ForeArm_R", cyl, m_sleeve, (0.065, 0.065, 0.28))
        self.shifter_knob = mk("JAW_GearKnob", sphere, m_knob, (0.055, 0.055, 0.055))
        # Glowing beacon right on the REAL driver-side steering wheel (local +X in UE left-handed coords!)
        self.steer_glow = mk("JAW_SteeringGlow", sphere, m_ember, (0.14, 0.14, 0.14))

        # Place glowing pinch beacons on the Dream House doorway & panoramic window
        if self.house_actor:
            hl = self.house_actor.get_actor_location()
            hr = self.house_actor.get_actor_rotation().yaw
            hx, hy, hz = float(hl.x), float(hl.y), float(hl.z)
            dx, dy = _rot_xy(0.0, -370.0, hr)
            self.door_glow_house = mk("DREAM_DoorGlow", sphere, m_ember, (0.28, 0.28, 0.28))
            self.door_glow_house.set_actor_location(unreal.Vector(hx + dx, hy + dy, hz + 140.0), False, False)
            wx, wy = _rot_xy(-290.0, -370.0, hr)
            wg = mk("DREAM_WinGlow", sphere, m_ember, (0.18, 0.18, 0.18))
            wg.set_actor_location(unreal.Vector(hx + wx, hy + wy, hz + 210.0), False, False)
            self.walk_ignore.extend([self.door_glow_house, wg])

    def spawn_zone_rings(self):
        """Spawn concentric flat ground-plane Walk/Run/Edge rings centered on player room origin."""
        for lbl in ("JAW_ZoneRing_Walk", "JAW_ZoneRing_Run", "JAW_ZoneRing_Edge", "JAW_ZoneDot_You"):
            for a in list(self.level_lib.get_all_level_actors()):
                if a.get_actor_label() == lbl:
                    self.level_lib.destroy_actor(a)
        cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
        m_hand = unreal.load_asset("/Game/JAWS/Materials/M_QuestHand")
        m_ring = unreal.load_asset("/Game/JAWS/Materials/M_QuestPinchRing")
        m_edge = unreal.load_asset("/Game/JAWS/Materials/M_DoorRedDot")
        specs = [
            ("JAW_ZoneRing_Walk", 0.50, m_hand),  # diameter 0.50m (radius 0.25m)
            ("JAW_ZoneRing_Run",  1.30, m_ring),  # diameter 1.30m (radius 0.65m)
            ("JAW_ZoneRing_Edge", 2.30, m_edge),  # diameter 2.30m (radius 1.15m)
        ]
        self.zone_rings = {}
        for lbl, diam_m, mat in specs:
            a = self.level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(self.px, self.py, self.pz + 4.0))
            a.set_actor_label(lbl)
            if cyl: a.static_mesh_component.set_static_mesh(cyl)
            if mat: a.static_mesh_component.set_material(0, mat)
            # BasicShapes/Cylinder is 100cm diameter -> scale = diam_m directly, super thin disc!
            a.set_actor_scale3d(unreal.Vector(diam_m, diam_m, 0.012))
            a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            self.zone_rings[lbl] = a
        dot = self.level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(self.px, self.py, self.pz + 6.0))
        dot.set_actor_label("JAW_ZoneDot_You")
        if cyl: dot.static_mesh_component.set_static_mesh(cyl)
        if m_ring: dot.static_mesh_component.set_material(0, m_ring)
        dot.set_actor_scale3d(unreal.Vector(0.14, 0.14, 0.03))
        dot.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        self.zone_dot = dot
        self.zone_origin_xy = (self.px, self.py)

    def sync_zone_rings(self):
        if not self.zone_rings:
            return
        vis = (self.mode == "OUTSIDE")
        # Keep rings centered around player's current UE ground position so you always see the room plane!
        ox, oy = self.px, self.py
        gz = self.pz
        base_diams = (("JAW_ZoneRing_Edge", 2.30), ("JAW_ZoneRing_Run", 1.30), ("JAW_ZoneRing_Walk", 0.50))
        for idx, (lbl, bd) in enumerate(base_diams):
            a = self.zone_rings.get(lbl)
            if a:
                sd = bd * self.oreg_ring_scale
                a.set_actor_scale3d(unreal.Vector(sd, sd, 0.012))
                a.set_actor_location(unreal.Vector(ox, oy, gz + 2.5 + idx * 1.2), False, False)
                a.set_is_temporarily_hidden_in_editor(not vis)
        if self.zone_dot:
            dx_cm, dy_cm = _rot_xy(self.oreg_room_dep_m * 100.0, self.oreg_room_lat_m * 100.0, self.base_cam_yaw)
            self.zone_dot.set_actor_location(unreal.Vector(ox + dx_cm, oy + dy_cm, gz + 7.0), False, False)
            self.zone_dot.set_is_temporarily_hidden_in_editor(not vis)

    def spawn_grape_world_hud(self):
        """Port Grape OS HUD natively into UE 5.8 as pure 3D floating text (NO boxes/backgrounds)
        plus a translucent 3D waypoint sky beam guiding exploration."""
        for lbl in ("JAW_HUD_Compass", "JAW_HUD_Report", "JAW_HUD_Caption", "JAW_WaypointBeam"):
            for a in list(self.level_lib.get_all_level_actors()):
                if a.get_actor_label() == lbl:
                    self.level_lib.destroy_actor(a)

        def mk_txt(lbl, rgb, size_cm):
            a = self.level_lib.spawn_actor_from_class(unreal.TextRenderActor, unreal.Vector(self.px, self.py, self.pz + 200.0))
            a.set_actor_label(lbl)
            tc = a.text_render
            tc.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
            tc.set_vertical_alignment(unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
            tc.set_world_size(size_cm)
            tc.set_text_render_color(unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=225))
            tc.set_text("")
            return a

        try:
            self.hud_compass = mk_txt("JAW_HUD_Compass", (128, 232, 255), 11.0)
            self.hud_report = mk_txt("JAW_HUD_Report", (255, 224, 148), 7.5)
            self.hud_caption = mk_txt("JAW_HUD_Caption", (175, 255, 198), 9.5)
        except Exception as e:
            unreal.log_warning(f"[JAW_LIVE] 3D HUD TextRender skipped: {e}")

        # Translucent cyan sky beam marking active exploration sector (Grape OS Map destination beacon)
        cyl = unreal.load_asset("/Engine/BasicShapes/Cylinder")
        m_hand = unreal.load_asset("/Game/JAWS/Materials/M_QuestHand")
        beam = self.level_lib.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(self.px, self.py, self.pz + 1200.0))
        beam.set_actor_label("JAW_WaypointBeam")
        if cyl: beam.static_mesh_component.set_static_mesh(cyl)
        if m_hand: beam.static_mesh_component.set_material(0, m_hand)
        beam.set_actor_scale3d(unreal.Vector(0.55, 0.55, 42.0))
        beam.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        self.waypoint_beam = beam
        unreal.log("[JAW_LIVE] Grape OS 3D Floating Graffiti HUD + Waypoint Beam active inside UE 5.8!")

    def sync_grape_world_hud(self, dt):
        if self.notif_timer > 0.0:
            self.notif_timer = max(0.0, self.notif_timer - dt)
            if self.notif_timer <= 0.0:
                self.last_notif = ""

        # Throttle voice caption file polling to ~6 Hz (zero per-tick disk stall!)
        self.voice_poll_timer += dt
        if self.voice_poll_timer >= 0.16:
            self.voice_poll_timer = 0.0
            try:
                if os.path.exists(self.voice_caption_file):
                    with open(self.voice_caption_file, "r", encoding="utf-8") as vf:
                        self.cached_voice_txt = vf.read().strip()
                else:
                    self.cached_voice_txt = ""
            except Exception:
                pass
        voice_txt = self.cached_voice_txt

        cur_loc, cur_rot = self.ue_sub.get_level_viewport_camera_info()
        cx, cy, cz = float(cur_loc.x), float(cur_loc.y), float(cur_loc.z)
        yaw = float(cur_rot.yaw)
        pitch = float(cur_rot.pitch)
        yr = math.radians(yaw)
        pr = math.radians(pitch)
        fx = math.cos(pr) * math.cos(yr)
        fy = math.cos(pr) * math.sin(yr)
        fz = math.sin(pr)
        # Camera up vector (approx upright) for crisp floating placement
        ux = -math.sin(pr) * math.cos(yr)
        uy = -math.sin(pr) * math.sin(yr)
        uz = math.cos(pr)
        face_rot = unreal.Rotator(pitch=-pitch, yaw=yaw + 180.0, roll=0.0)

        # Active heading + zone + gold string
        hdg = int(round(yaw % 360.0))
        cards = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
        cdir = cards[((hdg + 22) // 45) % 8]
        znames = ("SAFE", "WALK", "RUN", "EDGE")
        zstr = znames[max(0, min(3, self.oreg_zone))]

        # Pick nearest sector or cycled waypoint for beam + live field report
        active_wp = None
        if self.sector_points:
            active_wp = self.sector_points[self.waypoint_idx % len(self.sector_points)]
        if self.waypoint_beam and active_wp:
            wx, wy = active_wp[1], active_wp[2]
            if self.waypoint_cached_idx != self.waypoint_idx:
                self.waypoint_cached_z = self.trace_terrain_only(wx, wy, self.pz, self.walk_ignore)
                self.waypoint_cached_idx = self.waypoint_idx
            self.waypoint_beam.set_actor_location(unreal.Vector(wx, wy, self.waypoint_cached_z + 2100.0), False, False)
            self.waypoint_beam.set_is_temporarily_hidden_in_editor(self.mode == "SEATED")

        dist_str = ""
        rep_str = "TR-ISL-00: SOUTH ICELAND EXPLORATION ACTIVE  [M:NEXT  V:VOICE]"
        if active_wp:
            dm = math.hypot(self.px - active_wp[1], self.py - active_wp[2]) / 100.0
            dist_str = f"  [{active_wp[0].upper()} {dm:.0f}m]"
            for sname, rtxt in self.field_reports:
                if sname.lower() in active_wp[0].lower():
                    rep_str = f"{rtxt}  ({dm:.0f}m)"
                    break

        if self.hud_compass:
            d = 210.0
            self.hud_compass.set_actor_location_and_rotation(
                unreal.Vector(cx + fx * d + ux * 68.0, cy + fy * d + uy * 68.0, cz + fz * d + uz * 68.0),
                face_rot, False, False)
            self.hud_compass.text_render.set_text(f"{hdg:03d} {cdir}  |  {zstr}  |  {self.gold_points}G{dist_str}")
        if self.hud_report:
            d = 210.0
            self.hud_report.set_actor_location_and_rotation(
                unreal.Vector(cx + fx * d - ux * 66.0, cy + fy * d - uy * 66.0, cz + fz * d - uz * 66.0),
                face_rot, False, False)
            self.hud_report.text_render.set_text(rep_str)
        if self.hud_caption:
            d = 200.0
            cap = voice_txt if voice_txt else self.last_notif
            self.hud_caption.set_actor_location_and_rotation(
                unreal.Vector(cx + fx * d - ux * 42.0, cy + fy * d - uy * 42.0, cz + fz * d - uz * 42.0),
                face_rot, False, False)
            self.hud_caption.text_render.set_text(cap)

    def sync_cockpit_hands(self):
        vis = (self.mode == "SEATED")
        if not self.hand_l or not self.hand_r:
            return
        # Driver seat on real LEFT/DRIVER side behind "00" speedo & steering wheel (-X verified in screenshot!)
        st_rad = math.radians(self.steer_angle * 1.6)
        l_lx = -70.0 + math.sin(st_rad) * 4.0
        l_ly = 4.0 - math.cos(st_rad) * 2.0
        l_lz = 88.0 + math.sin(st_rad) * 8.0

        r_wheel = (-42.0, 4.0, 88.0 - math.sin(st_rad) * 8.0)
        # H-pattern gear positions on center console (right of -X driver!)
        g_offsets = [
            (-8.0, 2.0, 76.0),    # R
            (-14.0, 6.0, 78.0),   # N
            (-19.0, 12.0, 78.0),  # 1
            (-19.0, 0.0, 78.0),   # 2
            (-14.0, 12.0, 78.0),  # 3
            (-14.0, 0.0, 78.0),   # 4
            (-8.0, 12.0, 78.0),   # 5
        ]
        gk = g_offsets[max(0, min(6, self.gear))]
        sh = math.sin(min(1.0, max(0.0, self.shift_anim_t)) * math.pi)
        r_lx = _lerp(r_wheel[0], gk[0], sh)
        r_ly = _lerp(r_wheel[1], gk[1], sh)
        r_lz = _lerp(r_wheel[2], gk[2], sh)

        def place(act, lx, ly, lz, pitch=0.0, roll=0.0):
            if not act:
                return
            dx, dy = _rot_xy(lx, ly, self.car_yaw)
            act.set_actor_location_and_rotation(
                unreal.Vector(self.car_x + dx, self.car_y + dy, self.car_z + lz),
                unreal.Rotator(pitch=pitch, yaw=self.car_yaw + 90.0, roll=roll), False, False)
            act.set_is_temporarily_hidden_in_editor(not vis)

        place(self.hand_l, l_lx, l_ly, l_lz)
        place(self.hand_r, r_lx, r_ly, r_lz)
        place(self.forearm_l, l_lx - 4.0, l_ly - 14.0, l_lz - 6.0, pitch=66.0, roll=-14.0)
        place(self.forearm_r, r_lx + 4.0, r_ly - 14.0, r_lz - 6.0, pitch=66.0 + sh * 18.0, roll=14.0)
        place(self.shifter_knob, gk[0], gk[1], gk[2] + 3.0)
        # Glowing amber beacon right on the real driver-side steering wheel hub!
        if self.steer_glow:
            dx, dy = _rot_xy(-56.0, 8.0, self.car_yaw)
            self.steer_glow.set_actor_location(
                unreal.Vector(self.car_x + dx, self.car_y + dy, self.car_z + 88.0), False, False)
            self.steer_glow.set_is_temporarily_hidden_in_editor(False)

    def discover_actors(self):
        self.car_parts = []
        self.kara_parts = []
        self.walk_ignore = []
        self.door_dot = None
        self.house_actor = None
        non_terr = []
        pillars = []
        old_houses = []

        for act in self.level_lib.get_all_level_actors():
            lbl = act.get_actor_label()
            if lbl != "SouthIceland_Terrain_LandAndMountains":
                non_terr.append(act)
            if lbl == "JAWS_DeLorean_DoorRedDot":
                self.door_dot = act
                self.walk_ignore.append(act)
            elif lbl.startswith("JAWS_DeLorean_"):
                self.car_parts.append(act)
                self.walk_ignore.append(act)
            elif lbl.startswith("JAWS_Kara"):
                self.kara_parts.append(act)
                self.walk_ignore.append(act)
            elif lbl == "DREAM_GlassHouse":
                self.house_actor = act
            elif lbl.startswith("SouthIceland_BasaltPillar"):
                pillars.append(act)
            elif lbl.startswith("JAW_IcelandHouse") or lbl.startswith("JAW_WoodenStairs") or lbl.startswith("JAW_ClimbingLadder"):
                old_houses.append(act)
            elif lbl.startswith("EXPLORE_AppleRelic_"):
                self.relic_actors.append(act)
                self.walk_ignore.append(act)
            elif lbl.startswith("EXPLORE_Sector_"):
                loc = act.get_actor_location()
                sname = lbl.replace("EXPLORE_Sector_", "").replace("_", " ")
                self.sector_points.append((sname, float(loc.x), float(loc.y)))
                self.walk_ignore.append(act)

        for act in pillars:
            loc = act.get_actor_location()
            gz = self.trace_terrain_only(loc.x, loc.y, loc.z, non_terr)
            act.set_actor_location(unreal.Vector(loc.x, loc.y, gz - 200.0), False, False)
        for act in old_houses:
            loc = act.get_actor_location()
            gz = self.trace_terrain_only(loc.x, loc.y, loc.z, non_terr)
            off = -80.0 if act.get_actor_label().startswith("JAW_IcelandHouse") else -15.0
            act.set_actor_location(unreal.Vector(loc.x, loc.y, gz + off), False, False)

        if self.car_parts:
            l = self.car_parts[0].get_actor_location()
            r = self.car_parts[0].get_actor_rotation()
            self.car_x, self.car_y, self.car_z = float(l.x), float(l.y), float(l.z)
            self.car_yaw = float(r.yaw)

        # Start Kara_Anim looping on ALL 14 Kara SkeletalMesh parts so Kara animates smoothly!
        kara_anim = unreal.load_asset("/Game/JAWS/Kara/kara_-_detroit_become_human/SkeletalMeshes/Kara_Anim")
        if kara_anim:
            for ka in self.kara_parts:
                try:
                    sc = ka.skeletal_mesh_component
                    sc.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
                    sc.play_animation(kara_anim, True)
                except Exception:
                    pass
            unreal.log(f"[JAW_LIVE] Playing Kara_Anim on {len(self.kara_parts)} Kara parts")

        self.spawn_cockpit_hands()
        self.spawn_zone_rings()
        self.spawn_grape_world_hud()
        self.walk_ignore.extend([self.hand_l, self.hand_r, self.forearm_l, self.forearm_r, self.shifter_knob, self.steer_glow])
        self.walk_ignore.extend(list(self.zone_rings.values()))
        if self.zone_dot:
            self.walk_ignore.append(self.zone_dot)
        for _h in (self.hud_compass, self.hud_report, self.hud_caption, self.waypoint_beam):
            if _h:
                self.walk_ignore.append(_h)

        ddx, ddy = _rot_xy(-320.0, 20.0, self.car_yaw)
        self.px = self.car_x + ddx
        self.py = self.car_y + ddy
        self.pz = self.trace_walk_surface(self.px, self.py, self.car_z, self.car_z)
        self.cam_yaw = math.degrees(math.atan2(self.car_y - self.py, self.car_x - self.px))
        self.cam_pitch = -6.0

        self.sync_kara()
        self.sync_car()
        self.sync_cockpit_hands()
        self.base_cam_yaw = self.cam_yaw
        self.base_cam_pitch = self.cam_pitch
        self.set_cam(self.px, self.py, self.pz + 162.0, self.cam_pitch, self.cam_yaw, 0.0)
        # Switch UE 5.8 viewport into clean Game View (no editor icons/gizmos!)
        try:
            les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
            if les and hasattr(les, "editor_set_game_view"):
                les.editor_set_game_view(True)
        except Exception:
            pass
        # Enter Immersive Fullscreen Playable Mode (F11) cleanly once focused
        if self.user32 and not self.did_immersive:
            self.did_immersive = True
            self.user32.keybd_event(0x7A, 0, 0, 0)  # VK_F11 down
            self.user32.keybd_event(0x7A, 0, 2, 0)  # VK_F11 up
        self.initialized = True
        unreal.log(f"[JAW_LIVE] Ready (Playable Game View)! car={len(self.car_parts)} kara={len(self.kara_parts)} house={self.house_actor is not None}")

    def sync_car(self):
        loc = unreal.Vector(self.car_x, self.car_y, self.car_z)
        rot = unreal.Rotator(pitch=0.0, yaw=self.car_yaw, roll=0.0)
        for a in self.car_parts:
            a.set_actor_location_and_rotation(loc, rot, False, False)
        if self.door_dot:
            dx, dy = _rot_xy(-126.0, 12.0, self.car_yaw)
            self.door_dot.set_actor_location(unreal.Vector(self.car_x + dx, self.car_y + dy, self.car_z + 96.0), False, False)
            self.door_dot.set_is_temporarily_hidden_in_editor(self.mode == "SEATED")

    def sync_kara(self):
        vis = (self.mode == "OUTSIDE" and self.third_person) or (self.mode in ("ENTERING", "EXITING"))
        loc = unreal.Vector(self.px, self.py, self.pz)
        rot = unreal.Rotator(pitch=0.0, yaw=self.cam_yaw - 90.0, roll=0.0)
        for a in self.kara_parts:
            a.set_actor_location_and_rotation(loc, rot, False, False)
            a.set_is_temporarily_hidden_in_editor(not vis)

    def set_cam(self, x, y, z, pitch, yaw, roll=0.0):
        self.ue_sub.set_level_viewport_camera_info(
            unreal.Vector(x, y, z),
            unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll))

    def key_down(self, vk):
        if not self.user32:
            return False
        return (self.user32.GetAsyncKeyState(vk) & 0x8000) != 0

    def trigger_toggle_car(self):
        cur_loc, cur_rot = self.ue_sub.get_level_viewport_camera_info()
        if self.mode == "OUTSIDE":
            self.mode = "ENTERING"
            self.anim_t = 0.0
            self.anim_start_loc = (float(cur_loc.x), float(cur_loc.y), float(cur_loc.z))
            self.anim_start_rot = (float(cur_rot.pitch), float(cur_rot.yaw))
            self.gyro_yaw = 0.0
            self.gyro_pitch = 0.0
            unreal.log("[JAW_LIVE] Animating ENTER DeLorean!")
        elif self.mode == "SEATED":
            self.mode = "EXITING"
            self.demo_driving = False
            self.anim_t = 0.0
            self.car_speed = 0.0
            self.anim_start_loc = (float(cur_loc.x), float(cur_loc.y), float(cur_loc.z))
            self.anim_start_rot = (float(cur_rot.pitch), float(cur_rot.yaw))
            unreal.log("[JAW_LIVE] Animating EXIT DeLorean!")

    def poll_udp(self):
        pinch_edge = False
        gear_up = False
        gear_dn = False
        if not self.sock:
            return pinch_edge, gear_up, gear_dn
        for _ in range(24):
            try:
                data, _ = self.sock.recvfrom(128)
            except Exception:
                break
            if len(data) >= 56 and data[:4] == b"JORG":
                # JAWS OREGION fused room-scale locomotion + stabilized un-mirrored 0.33x look
                mask, flags, _gear = struct.unpack("<HBB", data[4:8])
                wx_m, wy_m, h_m, _vf, _vr, yaw_d, pitch_d, _roll_d, _byaw, sync_q = struct.unpack("<10f", data[8:48])
                steps_total, _seq = struct.unpack("<II", data[48:56])
                if len(data) >= 68:
                    self.oreg_zone = int(data[56])
                    rs_b = int(data[57])
                    if 40 <= rs_b <= 250:
                        self.oreg_ring_scale = rs_b * 0.01
                    self.oreg_room_lat_m, self.oreg_room_dep_m = struct.unpack("<ff", data[60:68])
                if not all(math.isfinite(v) for v in (wx_m, wy_m, h_m, yaw_d, pitch_d, sync_q)):
                    continue
                self.oreg_mask = mask
                self.oreg_sync = sync_q
                self.oreg_steps = steps_total
                self.oreg_zupt = bool(flags & 0x80)
                if not self.oreg_got_first:
                    self.oreg_got_first = True
                    unreal.log(f"[JAW_LIVE] First JORG received! mask=0x{mask:03x} sync={sync_q*100:.0f}% zone={self.oreg_zone}")
                if self.oreg_prev_x is None:
                    self.oreg_prev_x = wx_m
                    self.oreg_prev_y = wy_m
                dx_m = wx_m - self.oreg_prev_x
                dy_m = wy_m - self.oreg_prev_y
                self.oreg_prev_x = wx_m
                self.oreg_prev_y = wy_m
                # Guard against recenter/reconnect jumps
                if abs(dx_m) < 2.0 and abs(dy_m) < 2.0:
                    self.oreg_pending_fwd_cm += dx_m * 100.0
                    self.oreg_pending_right_cm += dy_m * 100.0
                self.oreg_height_cm = max(-55.0, min(45.0, h_m * 100.0))
                # yaw_d / pitch_d are true 1:1 gimbal-lock-free VR headset angles from JAWS OREGION
                self.gyro_yaw = yaw_d
                self.gyro_pitch = pitch_d
                if flags & 0x01:
                    self.cam_yaw = (self.base_cam_yaw + self.gyro_yaw) % 360.0
                    self.cam_pitch = max(-85.0, min(85.0, self.gyro_pitch))
                if flags & 0x02:
                    pinch_edge = True
                if flags & 0x08:
                    gear_up = True
                if flags & 0x10:
                    gear_dn = True
                continue
            if len(data) < 12 or data[:4] != b"JGYR":
                continue
            ay_x10, ap_x10 = struct.unpack("<hh", data[4:8])
            flags = data[8]
            # Legacy JGYR fallback (un-mirrored +dy, 0.33x gain, EMA damping)
            raw_y = ay_x10 * 0.1
            raw_p = ap_x10 * 0.1
            self.raw_gyro_yaw = raw_y
            self.raw_gyro_pitch = raw_p
            if self.gyro_ref_yaw is None:
                self.gyro_ref_yaw = raw_y
                self.gyro_ref_pitch = raw_p
            dy = raw_y - self.gyro_ref_yaw
            while dy > 180.0: dy -= 360.0
            while dy < -180.0: dy += 360.0
            dp = max(-70.0, min(70.0, raw_p - self.gyro_ref_pitch))
            target_gy = dy * 0.33
            target_gp = dp * 0.33
            self.gyro_yaw += (target_gy - self.gyro_yaw) * 0.18
            self.gyro_pitch += (target_gp - self.gyro_pitch) * 0.18
            if flags & 0x01:
                self.cam_yaw = self.base_cam_yaw + self.gyro_yaw
                self.cam_pitch = max(-60.0, min(60.0, self.base_cam_pitch + self.gyro_pitch))
            if flags & 0x02:
                pinch_edge = True
            if flags & 0x08:
                gear_up = True
            if flags & 0x10:
                gear_dn = True
        return pinch_edge, gear_up, gear_dn

    def move_to_dream_house(self, where):
        if not self.house_actor:
            return
        self.mode = "OUTSIDE"
        self.demo_driving = False
        hl = self.house_actor.get_actor_location()
        hr = self.house_actor.get_actor_rotation().yaw
        hx, hy, hz = float(hl.x), float(hl.y), float(hl.z)
        if where == "OUTSIDE":
            dx, dy = _rot_xy(0.0, -900.0, hr)
            self.px, self.py = hx + dx, hy + dy
            self.pz = self.trace_walk_surface(self.px, self.py, hz, hz)
            self.cam_yaw = math.degrees(math.atan2(hy - self.py, hx - self.px))
            self.cam_pitch = 4.0
        elif where == "INSIDE":
            dx, dy = _rot_xy(160.0, -140.0, hr)
            self.px, self.py = hx + dx, hy + dy
            self.pz = self.trace_walk_surface(self.px, self.py, hz + 30.0, hz + 18.0)
            # Look across warm hearth, sofa, and panoramic window!
            lx, ly = _rot_xy(-380.0, 20.0, hr)
            self.cam_yaw = math.degrees(math.atan2((hy + ly) - self.py, (hx + lx) - self.px))
            self.cam_pitch = -4.0
        elif where == "ROOF":
            dx, dy = _rot_xy(-120.0, 120.0, hr)
            self.px, self.py = hx + dx, hy + dy
            self.pz = self.trace_walk_surface(self.px, self.py, hz + 420.0, hz + 380.0)
            self.cam_yaw = hr - 40.0
            self.cam_pitch = -8.0
        self.sync_kara()
        self.sync_car()
        self.sync_cockpit_hands()
        self.set_cam(self.px, self.py, self.pz + 162.0, self.cam_pitch, self.cam_yaw, 0.0)
        unreal.log(f"[JAW_LIVE] Moved to Dream House {where} z={self.pz:.1f}")

    def poll_cmd_file(self):
        try:
            with open(self.cmd_file, "r") as f:
                cmd = f.read().strip().upper()
            os.remove(self.cmd_file)
            if cmd == "ENTER" and self.mode == "OUTSIDE":
                self.trigger_toggle_car()
            elif cmd == "EXIT" and self.mode == "SEATED":
                self.trigger_toggle_car()
            elif cmd == "DRIVE_DEMO":
                if self.mode != "SEATED":
                    self.mode = "SEATED"
                    self.gyro_yaw = 0.0
                    self.gyro_pitch = 0.0
                    self.sync_car()
                    self.sync_kara()
                self.demo_driving = True
                self.demo_drive_t = 0.0
                self.gear = 2  # Gear 1
                self.shift_anim_t = 1.0
                unreal.log("[JAW_LIVE] Started autonomous DeLorean drive + gear-shift demo!")
            elif cmd == "HOUSE_OUT":
                self.move_to_dream_house("OUTSIDE")
            elif cmd == "HOUSE_IN":
                self.move_to_dream_house("INSIDE")
            elif cmd == "HOUSE_ROOF":
                self.move_to_dream_house("ROOF")
            elif cmd == "RESET_CAR":
                self.mode = "OUTSIDE"
                self.demo_driving = False
                self.car_speed = 0.0
                ddx, ddy = _rot_xy(-320.0, 20.0, self.car_yaw)
                self.px, self.py = self.car_x + ddx, self.car_y + ddy
                self.pz = self.trace_walk_surface(self.px, self.py, self.car_z, self.car_z)
                self.cam_yaw = math.degrees(math.atan2(self.car_y - self.py, self.car_x - self.px))
                self.cam_pitch = -6.0
                self.sync_car(); self.sync_kara(); self.sync_cockpit_hands()
        except FileNotFoundError:
            pass
        except Exception as e:
            unreal.log_warning(f"[JAW_LIVE] cmd err: {e}")

    def tick(self, dt):
        dt = max(0.001, min(0.08, float(dt)))
        if not self.initialized:
            self.init_delay -= dt
            if self.init_delay <= 0.0:
                self.discover_actors()
            return

        pinch_edge, g_up_udp, g_dn_udp = self.poll_udp()
        self.poll_cmd_file()

        e_now = self.key_down(0x45)
        g_now = self.key_down(0x47) or self.key_down(0xA0)
        b_now = self.key_down(0x42) or self.key_down(0xA2)
        c_now = self.key_down(0x43)
        m_now = self.key_down(0x4D)  # M = cycle waypoint destination
        v_now = self.key_down(0x56)  # V = headless voice caption (Hindi/English + ElevenLabs)

        e_edge = e_now and not self.prev_e
        g_edge = (g_now and not self.prev_g) or g_up_udp
        b_edge = (b_now and not self.prev_b) or g_dn_udp
        c_edge = c_now and not self.prev_c
        m_edge = m_now and not self.prev_m
        v_edge = v_now and not self.prev_v
        self.prev_e, self.prev_g, self.prev_b, self.prev_c = e_now, g_now, b_now, c_now
        self.prev_m, self.prev_v = m_now, v_now

        if m_edge and self.sector_points:
            self.waypoint_idx = (self.waypoint_idx + 1) % len(self.sector_points)
            wname = self.sector_points[self.waypoint_idx][0]
            self.last_notif = f"WAYPOINT -> {wname.upper()}"
            self.notif_timer = 3.0
            unreal.log(f"[JAW_LIVE] Waypoint set to {wname}")

        if v_edge:
            import subprocess
            vscript = r"F:\JAWP\JAW_UE\Scripts\jaw_ue_voice.py"
            if os.path.exists(vscript):
                self.last_notif = "LISTENING (EN/HI)..."
                self.notif_timer = 5.0
                try:
                    subprocess.Popen([sys.executable, vscript], creationflags=0x08000000)
                except Exception as e:
                    unreal.log_warning(f"[JAW_LIVE] Voice helper skipped: {e}")

        if c_edge and self.mode == "OUTSIDE":
            self.third_person = not self.third_person

        if self.car_toggle_cooldown > 0.0:
            self.car_toggle_cooldown = max(0.0, self.car_toggle_cooldown - dt)

        if (e_edge or pinch_edge) and self.car_toggle_cooldown <= 0.0:
            if self.mode == "OUTSIDE":
                # Logical car entry (matching Grape OS intentional hover/gaze check!):
                # Must stand right beside the driver-side door dot (< 260 cm), and phone pinch MUST
                # be aimed directly toward the door dot (dot >= 0.72, ~44 deg cone).
                # Moving into WALK/RUN/EDGE rings NEVER triggers car entry.
                dx_d, dy_d = _rot_xy(-126.0, 12.0, self.car_yaw)
                door_x = self.car_x + dx_d
                door_y = self.car_y + dy_d
                door_z = self.car_z + 96.0
                dist_door = math.hypot(self.px - door_x, self.py - door_y)
                aiming_door = False
                if dist_door < 280.0:
                    vx = door_x - self.px
                    vy = door_y - self.py
                    vz = door_z - (self.pz + 162.0 + self.oreg_height_cm)
                    vlen = math.sqrt(vx * vx + vy * vy + vz * vz) or 1.0
                    cp = math.cos(math.radians(self.cam_pitch))
                    fx = cp * math.cos(math.radians(self.cam_yaw))
                    fy = cp * math.sin(math.radians(self.cam_yaw))
                    fz = math.sin(math.radians(self.cam_pitch))
                    aiming_door = ((fx * vx + fy * vy + fz * vz) / vlen) >= 0.72
                if e_edge and dist_door < 350.0:
                    self.trigger_toggle_car()
                    self.car_toggle_cooldown = 2.0
                elif pinch_edge and dist_door < 260.0 and aiming_door:
                    self.trigger_toggle_car()
                    self.car_toggle_cooldown = 2.0
            elif self.mode == "SEATED":
                # Inside car: E always exits; pinch exits only when looking up/left toward the door
                if e_edge:
                    self.trigger_toggle_car()
                    self.car_toggle_cooldown = 2.0
                elif pinch_edge and (self.gyro_yaw < -35.0):
                    self.trigger_toggle_car()
                    self.car_toggle_cooldown = 2.0

        # Grape OS-style sector discovery + Golden Apple/Relic collection while exploring
        if self.mode == "OUTSIDE":
            for sname, sx, sy in self.sector_points:
                if sname not in self.visited_sectors and math.hypot(self.px - sx, self.py - sy) < 420.0:
                    self.visited_sectors.add(sname)
                    self.gold_points += 50
                    self.last_notif = f"SECTOR: {sname.upper()}  +50G"
                    self.notif_timer = 4.0
                    unreal.log(f"[JAW_LIVE] SECTOR DISCOVERED: {sname} (+50 GOLD, total={self.gold_points})")
            for ra in self.relic_actors:
                rlbl = ra.get_actor_label()
                if rlbl in self.collected_relics:
                    continue
                rl = ra.get_actor_location()
                dist_r = math.hypot(self.px - float(rl.x), self.py - float(rl.y))
                if dist_r < 210.0 or (pinch_edge and dist_r < 420.0):
                    self.collected_relics.add(rlbl)
                    self.gold_points += 100
                    ra.set_is_temporarily_hidden_in_editor(True)
                    self.last_notif = f"RELIC COLLECTED  +100G  [{self.gold_points}G]"
                    self.notif_timer = 4.0
                    unreal.log(f"[JAW_LIVE] GOLDEN APPLE RELIC COLLECTED: {rlbl} (+100 GOLD, total={self.gold_points})")

        if self.shift_anim_t > 0.0:
            self.shift_anim_t = max(0.0, self.shift_anim_t - dt * 0.75)

        fwd_yaw = self.car_yaw + 90.0

        if self.mode == "ENTERING":
            self.anim_t += dt / self.anim_dur
            u = min(1.0, self.anim_t)
            dx_door, dy_door = _rot_xy(-155.0, 5.0, self.car_yaw)
            mid = (self.car_x + dx_door, self.car_y + dy_door, self.car_z + 114.0)
            dx_seat, dy_seat = _rot_xy(-62.0, -32.0, self.car_yaw)
            end = (self.car_x + dx_seat, self.car_y + dy_seat, self.car_z + 104.0)
            if u < 0.45:
                k = _ease_in_out(u / 0.45)
                cx, cy, cz = _lerp(self.anim_start_loc[0], mid[0], k), _lerp(self.anim_start_loc[1], mid[1], k), _lerp(self.anim_start_loc[2], mid[2], k)
                cyaw, cpitch, croll = _lerp_angle(self.anim_start_rot[1], self.car_yaw, k), _lerp(self.anim_start_rot[0], -10.0, k), _lerp(0.0, -8.0, k)
            else:
                k = _ease_in_out((u - 0.45) / 0.55)
                cx, cy, cz = _lerp(mid[0], end[0], k), _lerp(mid[1], end[1], k), _lerp(mid[2], end[2], k)
                cyaw, cpitch, croll = _lerp_angle(self.car_yaw, fwd_yaw, k), _lerp(-10.0, -7.0, k), _lerp(-8.0, 0.0, k)
            self.set_cam(cx, cy, cz, cpitch, cyaw, croll)
            if u >= 1.0:
                self.mode = "SEATED"
                self.gyro_ref_yaw = self.raw_gyro_yaw
                self.gyro_ref_pitch = self.raw_gyro_pitch
                self.gyro_yaw = 0.0
                self.gyro_pitch = 0.0
                self.sync_car(); self.sync_kara(); self.sync_cockpit_hands()
                unreal.log("[JAW_LIVE] SEATED inside DeLorean cockpit!")

        elif self.mode == "EXITING":
            self.anim_t += dt / self.anim_dur
            u = min(1.0, self.anim_t)
            dx_door, dy_door = _rot_xy(-165.0, 5.0, self.car_yaw)
            mid = (self.car_x + dx_door, self.car_y + dy_door, self.car_z + 118.0)
            dx_out, dy_out = _rot_xy(-300.0, 15.0, self.car_yaw)
            ox, oy = self.car_x + dx_out, self.car_y + dy_out
            ogz = self.trace_walk_surface(ox, oy, self.car_z, self.car_z)
            end = (ox, oy, ogz + 162.0)
            if u < 0.5:
                k = _ease_in_out(u / 0.5)
                cx, cy, cz = _lerp(self.anim_start_loc[0], mid[0], k), _lerp(self.anim_start_loc[1], mid[1], k), _lerp(self.anim_start_loc[2], mid[2], k)
                cyaw, cpitch = _lerp_angle(self.anim_start_rot[1], self.car_yaw, k), _lerp(self.anim_start_rot[0], -10.0, k)
            else:
                k = _ease_in_out((u - 0.5) / 0.5)
                cx, cy, cz = _lerp(mid[0], end[0], k), _lerp(mid[1], end[1], k), _lerp(mid[2], end[2], k)
                cyaw, cpitch = _lerp_angle(self.car_yaw, self.car_yaw, k), _lerp(-10.0, -6.0, k)
            self.set_cam(cx, cy, cz, cpitch, cyaw, 0.0)
            if u >= 1.0:
                self.mode = "OUTSIDE"
                self.px, self.py, self.pz = ox, oy, ogz
                self.base_cam_yaw, self.base_cam_pitch = self.car_yaw, -6.0
                self.gyro_ref_yaw = self.raw_gyro_yaw
                self.gyro_ref_pitch = self.raw_gyro_pitch
                self.cam_yaw, self.cam_pitch = self.car_yaw, -6.0
                self.sync_car(); self.sync_kara(); self.sync_cockpit_hands()

        elif self.mode == "SEATED":
            if g_edge and self.gear < 6:
                self.gear += 1; self.shift_anim_t = 1.0
            if b_edge and self.gear > 0:
                self.gear -= 1; self.shift_anim_t = 1.0

            if self.demo_driving:
                self.demo_drive_t += dt
                throttle = 1.0
                steer = math.sin(self.demo_drive_t * 0.7) * 0.45
                if self.demo_drive_t > 1.2 and self.gear < 3:
                    self.gear = 3; self.shift_anim_t = 1.0
                elif self.demo_drive_t > 2.6 and self.gear < 4:
                    self.gear = 4; self.shift_anim_t = 1.0
                elif self.demo_drive_t > 4.2 and self.gear < 5:
                    self.gear = 5; self.shift_anim_t = 1.0
                if self.demo_drive_t > 6.0:
                    self.demo_driving = False
            else:
                throttle = (1.0 if self.key_down(0x57) else 0.0) - (1.0 if self.key_down(0x53) else 0.0)
                steer = (1.0 if self.key_down(0x44) else 0.0) - (1.0 if self.key_down(0x41) else 0.0)

            self.steer_angle += (steer * 22.0 - self.steer_angle) * min(1.0, dt * 3.5)
            max_spd = self.gear_max_spd[self.gear]
            if self.gear == 0:
                target_spd = -max_spd * max(0.0, throttle)
            elif self.gear == 1:
                target_spd = 0.0
            else:
                target_spd = max_spd * max(0.0, throttle) - (220.0 if throttle < 0.0 else 0.0)
            self.car_speed += (target_spd - self.car_speed) * min(1.0, dt * 0.95)
            if abs(self.car_speed) > 8.0:
                turn_sign = 1.0 if self.car_speed >= 0.0 else -1.0
                self.car_yaw += steer * turn_sign * 16.0 * dt
                rad = math.radians(self.car_yaw + 90.0)
                self.car_x += math.cos(rad) * self.car_speed * dt
                self.car_y += math.sin(rad) * self.car_speed * dt
                self.car_z = self.trace_walk_surface(self.car_x, self.car_y, self.car_z, self.car_z) + 2.0
            self.sync_car()
            self.sync_cockpit_hands()

            dx_seat, dy_seat = _rot_xy(-62.0, -32.0, self.car_yaw)
            bump = math.sin(self.shift_anim_t * math.pi) * 2.5
            self.set_cam(
                self.car_x + dx_seat, self.car_y + dy_seat, self.car_z + 104.0 - bump * 0.4,
                max(-75.0, min(75.0, -4.0 + self.gyro_pitch - bump)),
                self.car_yaw + 90.0 + max(-150.0, min(150.0, self.gyro_yaw)),
                -steer * 1.6)

        else:  # OUTSIDE
            # Apply JAWS OREGION fused room-scale locomotion delta (phone sensors + laptop body cam)
            if abs(self.oreg_pending_fwd_cm) > 0.01 or abs(self.oreg_pending_right_cm) > 0.01:
                ry_b = math.radians(self.base_cam_yaw)
                self.px += math.cos(ry_b) * self.oreg_pending_fwd_cm - math.sin(ry_b) * self.oreg_pending_right_cm
                self.py += math.sin(ry_b) * self.oreg_pending_fwd_cm + math.cos(ry_b) * self.oreg_pending_right_cm
                self.oreg_pending_fwd_cm = 0.0
                self.oreg_pending_right_cm = 0.0

            fwd = (1.0 if self.key_down(0x57) else 0.0) - (1.0 if self.key_down(0x53) else 0.0)
            strafe = (1.0 if self.key_down(0x44) else 0.0) - (1.0 if self.key_down(0x41) else 0.0)
            if abs(fwd) > 0.0 or abs(strafe) > 0.0:
                spd = 180.0
                ry = math.radians(self.cam_yaw)
                self.px += (math.cos(ry) * fwd - math.sin(ry) * strafe) * spd * dt
                self.py += (math.sin(ry) * fwd + math.cos(ry) * strafe) * spd * dt

            gz = self.trace_walk_surface(self.px, self.py, self.pz, self.pz)
            if self.on_ground and self.key_down(0x20):
                self.vz = 480.0
                self.on_ground = False
            if not self.on_ground:
                self.vz -= 980.0 * dt
                self.pz += self.vz * dt
                if self.pz <= gz:
                    self.pz = gz; self.vz = 0.0; self.on_ground = True
            else:
                self.pz = gz

            eye_z = self.pz + 162.0 + self.oreg_height_cm
            self.sync_kara()
            self.sync_zone_rings()
            if self.third_person:
                ry = math.radians(self.cam_yaw)
                self.set_cam(self.px - math.cos(ry) * 320.0, self.py - math.sin(ry) * 320.0, eye_z + 38.0, self.cam_pitch - 8.0, self.cam_yaw, 0.0)
            else:
                self.set_cam(self.px, self.py, eye_z, self.cam_pitch, self.cam_yaw, 0.0)

        self.sync_grape_world_hud(dt)
        self.frame_count += 1
        if (self.frame_count % 12) == 0:
            try:
                znames = ("IDLE", "WALK", "RUN", "EDGE")
                zstr = znames[max(0, min(3, self.oreg_zone))]
                rr = math.hypot(self.oreg_room_lat_m, self.oreg_room_dep_m)
                with open(self.state_file, "w") as f:
                    f.write(
                        f"mode={self.mode} gear={self.gear} speed={self.car_speed:.1f} "
                        f"px={self.px:.1f} py={self.py:.1f} pz={self.pz:.1f} "
                        f"zone={zstr} ring_r={rr:.2f} gold={self.gold_points} "
                        f"oreg_sync={self.oreg_sync:.2f} oreg_mask=0x{self.oreg_mask:03x} "
                        f"oreg_steps={self.oreg_steps} zupt={1 if self.oreg_zupt else 0} "
                        f"notif={self.last_notif}\n"
                    )
            except Exception:
                pass

if not _is_headless() and not _running_guard:
    _running_guard = True
    _jaw_state = JawLiveState()
    unreal.register_slate_post_tick_callback(_jaw_state.tick)
    unreal.log("[JAW_LIVE] Installed Dream World + Hands + Driving + Climbing controller!")

#pragma once

// JAWS OREGION - Room-scale multi-sensor locomotion fusion engine (header-only C++17)
// Fuses:
//   - Phone JIMU (60B): GameRotationVector, RotationVector, Gyroscope, LinearAcceleration,
//                       Gravity, Accelerometer, StepDetector/Counter, MagneticField, Pressure
//   - Laptop JBDY (44B): Room lateral/depth/height offset, body yaw, walk-in-place step energy
// Emits:
//   - JORG (56B) -> Unreal Engine 5.8 JAW live controller (127.0.0.1:11242)

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace jaws {

constexpr uint16_t kMaskGrv    = 0x0001u;
constexpr uint16_t kMaskRv     = 0x0002u;
constexpr uint16_t kMaskGyro   = 0x0004u;
constexpr uint16_t kMaskLinAcc = 0x0008u;
constexpr uint16_t kMaskGrav   = 0x0010u;
constexpr uint16_t kMaskAcc    = 0x020u;
constexpr uint16_t kMaskStep   = 0x0040u;
constexpr uint16_t kMaskMag    = 0x0080u;
constexpr uint16_t kMaskBaro   = 0x0100u;
constexpr uint16_t kMaskCam    = 0x0200u;
constexpr uint16_t kMaskLoc    = 0x0400u;

constexpr uint8_t kFlagHeadLook = 0x01u;
constexpr uint8_t kFlagPinch    = 0x02u;
constexpr uint8_t kFlagCockpit  = 0x04u;
constexpr uint8_t kFlagGearUp   = 0x08u;
constexpr uint8_t kFlagGearDn   = 0x10u;
constexpr uint8_t kFlagRecenter = 0x20u;
constexpr uint8_t kFlagMoving   = 0x40u;
constexpr uint8_t kFlagZupt     = 0x80u;

struct ImuSample {
    uint16_t sensor_mask = 0;
    uint8_t flags = 0;
    uint8_t gear = 1;
    float yaw_deg = 0.0f;
    float pitch_deg = 0.0f;
    float roll_deg = 0.0f;
    float rv_yaw_deg = 0.0f;
    float gyro_yaw_dps = 0.0f;
    float lin_fwd_mps2 = 0.0f;
    float lin_right_mps2 = 0.0f;
    float lin_up_mps2 = 0.0f;
    float mag_ut = 0.0f;
    float pressure_hpa = 0.0f;
    uint32_t step_count = 0;
    float steer_q = 0.0f;
    uint32_t seq = 0;
};

struct BodyRoomSample {
    bool valid = false;
    uint16_t flags = 0;
    uint32_t seq = 0;
    float confidence = 0.0f;
    float room_lat_m = 0.0f;
    float room_depth_m = 0.0f;
    float room_height_m = 0.0f;
    float body_yaw_deg = 0.0f;
    float step_energy = 0.0f;
    float head_yaw_deg = 0.0f;
    float head_pitch_deg = 0.0f;
    float ring_scale = 1.0f;
};

constexpr uint8_t kZoneIdle = 0u;
constexpr uint8_t kZoneWalk = 1u;
constexpr uint8_t kZoneRun  = 2u;
constexpr uint8_t kZoneEdge = 3u;

inline const char* zone_name(uint8_t z) {
    switch (z) {
        case kZoneWalk: return "WALK";
        case kZoneRun:  return "RUN";
        case kZoneEdge: return "EDGE";
        default:        return "IDLE";
    }
}

struct OregionOutput {
    uint16_t sensor_mask = 0;
    uint8_t flags = 0;
    uint8_t gear = 1;
    float world_x_m = 0.0f;
    float world_y_m = 0.0f;
    float height_m = 0.0f;
    float vel_fwd_mps = 0.0f;
    float vel_right_mps = 0.0f;
    float yaw_deg = 0.0f;
    float pitch_deg = 0.0f;
    float roll_deg = 0.0f;
    float body_yaw_deg = 0.0f;
    float sync_quality = 0.0f;
    uint32_t steps_total = 0;
    uint32_t seq = 0;
    uint8_t zone = kZoneIdle;
    uint8_t ring_scale_x100 = 100u;
    float room_lat_m = 0.0f;
    float room_depth_m = 0.0f;
};

inline float wrap_deg(float a) {
    while (a > 180.0f) a -= 360.0f;
    while (a < -180.0f) a += 360.0f;
    return a;
}

inline bool finite_f(float v) { return std::isfinite(v); }

inline bool decode_jimu(const uint8_t* data, size_t len, ImuSample& out) {
    if (!data || len < 60) return false;
    if (data[0] != 'J' || data[1] != 'I' || data[2] != 'M' || data[3] != 'U') return false;
    auto get_f = [&](size_t off) {
        float v = 0.0f;
        std::memcpy(&v, data + off, 4);
        return std::isfinite(v) ? v : 0.0f;
    };
    std::memcpy(&out.sensor_mask, data + 4, 2);
    out.flags = data[6];
    out.gear = data[7];
    out.yaw_deg = get_f(8);
    out.pitch_deg = get_f(12);
    out.roll_deg = get_f(16);
    out.rv_yaw_deg = get_f(20);
    out.gyro_yaw_dps = get_f(24);
    out.lin_fwd_mps2 = get_f(28);
    out.lin_right_mps2 = get_f(32);
    out.lin_up_mps2 = get_f(36);
    out.mag_ut = get_f(40);
    out.pressure_hpa = get_f(44);
    std::memcpy(&out.step_count, data + 48, 4);
    out.steer_q = get_f(52);
    std::memcpy(&out.seq, data + 56, 4);
    return true;
}

inline bool decode_jbdy(const uint8_t* data, size_t len, BodyRoomSample& out) {
    if (!data || len < 44) return false;
    if (data[0] != 'J' || data[1] != 'B' || data[2] != 'D' || data[3] != 'Y') return false;
    auto get_f = [&](size_t off) {
        float v = 0.0f;
        std::memcpy(&v, data + off, 4);
        return std::isfinite(v) ? v : 0.0f;
    };
    out.valid = (data[4] != 0);
    out.ring_scale = (data[5] >= 40u && data[5] <= 250u) ? (static_cast<float>(data[5]) * 0.01f) : 1.0f;
    std::memcpy(&out.flags, data + 6, 2);
    std::memcpy(&out.seq, data + 8, 4);
    out.confidence = std::clamp(get_f(12), 0.0f, 1.0f);
    out.room_lat_m = std::clamp(get_f(16), -3.0f, 3.0f);
    out.room_depth_m = std::clamp(get_f(20), -3.0f, 3.0f);
    out.room_height_m = std::clamp(get_f(24), -1.5f, 1.5f);
    out.body_yaw_deg = std::clamp(get_f(28), -180.0f, 180.0f);
    out.step_energy = std::clamp(get_f(32), 0.0f, 5.0f);
    out.head_yaw_deg = std::clamp(get_f(36), -90.0f, 90.0f);
    out.head_pitch_deg = std::clamp(get_f(40), -70.0f, 70.0f);
    return true;
}

inline std::array<uint8_t, 68> encode_jorg(const OregionOutput& o) {
    std::array<uint8_t, 68> b{};
    b[0] = 'J'; b[1] = 'O'; b[2] = 'R'; b[3] = 'G';
    std::memcpy(b.data() + 4, &o.sensor_mask, 2);
    b[6] = o.flags;
    b[7] = o.gear;
    auto put_f = [&](size_t off, float v) {
        const float c = std::isfinite(v) ? v : 0.0f;
        std::memcpy(b.data() + off, &c, 4);
    };
    put_f(8,  o.world_x_m);
    put_f(12, o.world_y_m);
    put_f(16, o.height_m);
    put_f(20, o.vel_fwd_mps);
    put_f(24, o.vel_right_mps);
    put_f(28, o.yaw_deg);
    put_f(32, o.pitch_deg);
    put_f(36, o.roll_deg);
    put_f(40, o.body_yaw_deg);
    put_f(44, o.sync_quality);
    std::memcpy(b.data() + 48, &o.steps_total, 4);
    std::memcpy(b.data() + 52, &o.seq, 4);
    b[56] = o.zone;
    b[57] = o.ring_scale_x100;
    put_f(60, o.room_lat_m);
    put_f(64, o.room_depth_m);
    return b;
}

inline bool decode_jorg(const uint8_t* data, size_t len, OregionOutput& out) {
    if (!data || len < 56) return false;
    if (data[0] != 'J' || data[1] != 'O' || data[2] != 'R' || data[3] != 'G') return false;
    auto get_f = [&](size_t off) {
        float v = 0.0f;
        std::memcpy(&v, data + off, 4);
        return v;
    };
    std::memcpy(&out.sensor_mask, data + 4, 2);
    out.flags = data[6];
    out.gear = data[7];
    out.world_x_m = get_f(8);
    out.world_y_m = get_f(12);
    out.height_m = get_f(16);
    out.vel_fwd_mps = get_f(20);
    out.vel_right_mps = get_f(24);
    out.yaw_deg = get_f(28);
    out.pitch_deg = get_f(32);
    out.roll_deg = get_f(36);
    out.body_yaw_deg = get_f(40);
    out.sync_quality = get_f(44);
    std::memcpy(&out.steps_total, data + 48, 4);
    std::memcpy(&out.seq, data + 52, 4);
    if (len >= 68) {
        out.zone = data[56];
        out.ring_scale_x100 = (data[57] >= 40u && data[57] <= 250u) ? data[57] : 100u;
        out.room_lat_m = get_f(60);
        out.room_depth_m = get_f(64);
    }
    return true;
}

struct LocationSample {
    double lat_deg = 0.0;
    double lon_deg = 0.0;
    float alt_m = 0.0f;
    float acc_m = 999.0f;
    float speed_mps = 0.0f;
    float bearing_deg = 0.0f;
    uint32_t seq = 0;
};

inline bool decode_jloc(const uint8_t* data, size_t len, LocationSample& out) {
    if (!data || len < 40) return false;
    if (data[0] != 'J' || data[1] != 'L' || data[2] != 'O' || data[3] != 'C') return false;
    std::memcpy(&out.lat_deg, data + 4, 8);
    std::memcpy(&out.lon_deg, data + 12, 8);
    std::memcpy(&out.alt_m, data + 20, 4);
    std::memcpy(&out.acc_m, data + 24, 4);
    std::memcpy(&out.speed_mps, data + 28, 4);
    std::memcpy(&out.bearing_deg, data + 32, 4);
    std::memcpy(&out.seq, data + 36, 4);
    return std::isfinite(out.lat_deg) && std::isfinite(out.lon_deg) && std::isfinite(out.acc_m);
}

class OregionFusion {
public:
    // True 1:1 VR headset look: turn 90 deg in real life -> turn 90 deg in South Iceland;
    // tilt +45 deg -> look up at sky; tilt -45 deg -> look down at ground rings.
    static constexpr float kLookGain = 1.0f;
    static constexpr float kStrideMeters = 0.55f; // Calm virtual stride per physical step
    // Room-Plane depth-based zone thresholds (meters relative to standing baseline):
    // Close or normal distance (dep >= -0.18m) -> IDLE (GREEN safe ring, 0.0 m/s)
    // Far from camera (-0.40m < dep <= -0.18m) -> WALK (1.0 .. 1.6 m/s forward)
    // Too far from camera (dep <= -0.40m)       -> RUN  (2.6 .. 3.8 m/s forward, mostly RUN!)
    // Very far edge (dep <= -0.70m)             -> EDGE (3.8 m/s + red warning ring)
    static constexpr float kWalkDepM  = -0.18f;
    static constexpr float kRunDepM   = -0.40f;
    static constexpr float kEdgeDepM  = -0.70f;
    static constexpr float kZoneHystM =  0.04f;

    void reset() {
        *this = OregionFusion{};
    }

    void recenter(double now_s) {
        (void)now_s;
        yaw_drift_bias_ = 0.0f;
        if (cam_.valid && cam_.confidence >= 0.45f) {
            cam_origin_depth_ = cam_.room_depth_m;
            cam_origin_lat_ = cam_.room_lat_m;
            has_cam_origin_ = true;
            cam_prev_depth_ = cam_.room_depth_m;
            cam_prev_lat_ = cam_.room_lat_m;
        } else {
            has_cam_origin_ = false;
        }
        has_baro_base_ = false;
        has_loc_base_ = false;
        world_x_m_ = 0.0f;
        world_y_m_ = 0.0f;
        vel_fwd_ = 0.0f;
        vel_right_ = 0.0f;
        zone_ = kZoneIdle;
        zone_vel_fwd_ = 0.0f;
        zone_vel_right_ = 0.0f;
    }

    void ingest_location(const LocationSample& loc, double now_s) {
        // Gate strictly to high-accuracy fixes (<= 8m) so noisy indoor GPS never teleports you!
        if (loc.acc_m <= 0.0f || loc.acc_m > 8.0f) return;
        last_loc_s_ = now_s;
        if (!has_loc_base_) {
            loc_base_lat_ = loc.lat_deg;
            loc_base_lon_ = loc.lon_deg;
            loc_prev_east_ = 0.0f;
            loc_prev_north_ = 0.0f;
            has_loc_base_ = true;
            return;
        }
        const double dlat_rad = (loc.lat_deg - loc_base_lat_) * (3.141592653589793 / 180.0);
        const double dlon_rad = (loc.lon_deg - loc_base_lon_) * (3.141592653589793 / 180.0);
        const double cos_lat = std::cos(loc_base_lat_ * (3.141592653589793 / 180.0));
        const float east_m = static_cast<float>(dlon_rad * cos_lat * 6378137.0);
        const float north_m = static_cast<float>(dlat_rad * 6378137.0);
        const float de = std::clamp(east_m - loc_prev_east_, -3.0f, 3.0f);
        const float dn = std::clamp(north_m - loc_prev_north_, -3.0f, 3.0f);
        loc_prev_east_ = east_m;
        loc_prev_north_ = north_m;
        if (std::hypot(de, dn) > 0.4f) {
            loc_pending_fwd_ += dn;
            loc_pending_right_ += de;
        }
    }

    void ingest_body(const BodyRoomSample& b, double now_s) {
        cam_ = b;
        last_cam_s_ = now_s;
        if (b.valid && b.confidence >= 0.45f) {
            if (!has_cam_base_) {
                cam_prev_depth_ = b.room_depth_m;
                cam_prev_lat_ = b.room_lat_m;
                has_cam_base_ = true;
            }
            if (!has_cam_origin_) {
                // Anchor room-plane center (0,0) at normal standing distance, never at an ultra-close lean-in.
                cam_origin_depth_ = std::min(b.room_depth_m, 0.08f);
                cam_origin_lat_ = b.room_lat_m;
                has_cam_origin_ = true;
            }
            const float d_depth = std::clamp(b.room_depth_m - cam_prev_depth_, -0.40f, 0.40f);
            const float d_lat = std::clamp(b.room_lat_m - cam_prev_lat_, -0.40f, 0.40f);
            cam_prev_depth_ = b.room_depth_m;
            cam_prev_lat_ = b.room_lat_m;
            // Dead-zone tiny monocular jitter (< 1.5 cm) so standing still stays rock steady.
            if (std::fabs(d_depth) > 0.015f || std::fabs(d_lat) > 0.015f) {
                cam_pending_fwd_ += d_depth;
                cam_pending_right_ += d_lat;
            }
        } else if (!b.valid) {
            has_cam_base_ = false;
        }
    }

    OregionOutput ingest_imu(const ImuSample& s, double now_s) {
        float dt = (last_imu_s_ > 0.0) ? static_cast<float>(now_s - last_imu_s_) : 0.02f;
        dt = std::clamp(dt, 0.004f, 0.12f);
        last_imu_s_ = now_s;

        if (s.flags & kFlagRecenter) {
            recenter(now_s);
        }

        // 1. Stabilized un-mirrored head look: GRV + clean magnetometer drift pull + gyro-rate damping
        const bool mag_clean = ((s.sensor_mask & kMaskMag) != 0) &&
                               (s.mag_ut >= 25.0f && s.mag_ut <= 68.0f);
        const bool rv_ok = ((s.sensor_mask & kMaskRv) != 0) && mag_clean &&
                           (std::fabs(s.gyro_yaw_dps) < 40.0f);
        if (rv_ok) {
            const float err = wrap_deg(s.rv_yaw_deg - (s.yaw_deg + yaw_drift_bias_));
            yaw_drift_bias_ = std::clamp(yaw_drift_bias_ + err * (0.004f * dt * 50.0f), -25.0f, 25.0f);
        }
        const float target_yaw = wrap_deg(s.yaw_deg + yaw_drift_bias_) * kLookGain;
        const float target_pitch = std::clamp(s.pitch_deg, -85.0f, 85.0f) * kLookGain;
        const float target_roll = std::clamp(s.roll_deg, -45.0f, 45.0f) * 0.50f;

        // Shortest-angle wrap-safe smoothing: crossing +179 -> -179 moves +2 deg (NEVER -358 deg whip!)
        // Calmer smoothing when still (0.20), responsive 1:1 tracking on head turns (0.45).
        const float damp = (std::fabs(s.gyro_yaw_dps) < 12.0f) ? 0.20f : 0.45f;
        smooth_yaw_ = wrap_deg(smooth_yaw_ + wrap_deg(target_yaw - smooth_yaw_) * damp);
        smooth_pitch_ = std::clamp(smooth_pitch_ + (target_pitch - smooth_pitch_) * damp, -85.0f, 85.0f);
        smooth_roll_ += (target_roll - smooth_roll_) * 0.22f;

        // 2. ZUPT (Zero-Velocity Update) + bias learning so standing still has ZERO drift
        const float acc_h = std::hypot(s.lin_fwd_mps2, s.lin_right_mps2);
        const bool cam_fresh = (last_cam_s_ > 0.0) && ((now_s - last_cam_s_) < 0.55) &&
                               cam_.valid && (cam_.confidence >= 0.45f);
        const bool cam_still = !cam_fresh || (cam_.step_energy < 0.20f);
        const bool imu_still = (acc_h < 0.35f) && (std::fabs(s.lin_up_mps2) < 0.45f) &&
                               (std::fabs(s.gyro_yaw_dps) < 12.0f);

        if (imu_still && cam_still) {
            still_time_s_ += dt;
        } else {
            still_time_s_ = 0.0f;
        }
        const bool zupt = (still_time_s_ >= 0.16f);

        if (zupt) {
            bias_fwd_ += (s.lin_fwd_mps2 - bias_fwd_) * 0.05f;
            bias_right_ += (s.lin_right_mps2 - bias_right_) * 0.05f;
            vel_fwd_ = 0.0f;
            vel_right_ = 0.0f;
        } else {
            const float af = std::clamp(s.lin_fwd_mps2 - bias_fwd_, -4.0f, 4.0f);
            const float ar = std::clamp(s.lin_right_mps2 - bias_right_, -4.0f, 4.0f);
            const float dz_f = (std::fabs(af) > 0.25f) ? af : 0.0f;
            const float dz_r = (std::fabs(ar) > 0.25f) ? ar : 0.0f;
            // Integrate short-term IMU velocity with exponential leak to prevent runaway drift.
            const float decay = std::exp(-2.8f * dt);
            vel_fwd_ = std::clamp((vel_fwd_ + dz_f * dt * 0.65f) * decay, -2.0f, 2.0f);
            vel_right_ = std::clamp((vel_right_ + dz_r * dt * 0.65f) * decay, -2.0f, 2.0f);
        }

        // 3. Hardware step counter + fallback vertical-peak step detector
        uint32_t new_steps = 0;
        if ((s.sensor_mask & kMaskStep) != 0) {
            if (!has_hw_step_base_) {
                last_hw_step_ = s.step_count;
                has_hw_step_base_ = true;
            } else if (s.step_count > last_hw_step_) {
                new_steps = std::min<uint32_t>(s.step_count - last_hw_step_, 4u);
                last_hw_step_ = s.step_count;
                last_hw_step_s_ = now_s;
            }
        }
        // Fallback IMU vertical peak step trigger only if hardware step sensor was silent
        if (new_steps == 0 && (now_s - last_hw_step_s_) > 0.45 &&
            (now_s - last_imu_step_s_) > 0.38 && s.lin_up_mps2 > 1.65f &&
            (s.sensor_mask & (kMaskLinAcc | kMaskAcc)) != 0) {
            new_steps = 1;
            last_imu_step_s_ = now_s;
        }
        steps_total_ += new_steps;

        // Smooth stride impulse along current facing direction
        float step_fwd = static_cast<float>(new_steps) * kStrideMeters;

        // 4. Camera walk-in-place cadence glide (when laptop sees stepping in place without hw step)
        float cam_stride_fwd = 0.0f;
        if (cam_fresh && cam_.step_energy > 0.32f && new_steps == 0 && (now_s - last_hw_step_s_) > 0.55) {
            const float norm_e = std::clamp((cam_.step_energy - 0.32f) / 1.0f, 0.0f, 1.0f);
            cam_stride_fwd = norm_e * 0.85f * dt;
        }

        // 4b. Depth-based Room-Plane Zones:
        //     Close or normal distance (dep >= -0.18m) = GREEN IDLE ring (standing in place = 0 m/s)
        //     Stepping far back from camera            = WALK -> RUN (mostly RUN when far!) -> EDGE
        //     Always advances FORWARD (+target_spd) along where you look in the world.
        float zone_fwd_mps = 0.0f;
        float zone_right_mps = 0.0f;
        float room_lat = (cam_fresh && has_cam_origin_) ? (cam_.room_lat_m - cam_origin_lat_) : 0.0f;
        float room_dep = (cam_fresh && has_cam_origin_) ? (cam_.room_depth_m - cam_origin_depth_) : 0.0f;
        if (cam_fresh && has_cam_origin_) {
            const float rs = std::clamp(cam_.ring_scale, 0.40f, 2.50f);
            const float walk_thr = kWalkDepM * rs;
            const float run_thr  = kRunDepM  * rs;
            const float edge_thr = kEdgeDepM * rs;
            const bool close_abs = (cam_.room_depth_m >= 0.16f);
            const float d = room_dep; // + = closer to camera, - = farther from camera
            if (close_abs) {
                room_dep = std::max(0.0f, room_dep);
                zone_ = kZoneIdle;
            } else {
                if (zone_ == kZoneIdle) {
                    if (d <= edge_thr) zone_ = kZoneEdge;
                    else if (d <= run_thr) zone_ = kZoneRun;
                    else if (d <= walk_thr) zone_ = kZoneWalk;
                } else if (zone_ == kZoneWalk) {
                    if (d <= edge_thr) zone_ = kZoneEdge;
                    else if (d <= run_thr) zone_ = kZoneRun;
                    else if (d > walk_thr + kZoneHystM) zone_ = kZoneIdle;
                } else if (zone_ == kZoneRun) {
                    if (d <= edge_thr) zone_ = kZoneEdge;
                    else if (d > walk_thr + kZoneHystM) zone_ = kZoneIdle;
                    else if (d > run_thr + kZoneHystM) zone_ = kZoneWalk;
                } else { // kZoneEdge
                    if (d > walk_thr + kZoneHystM) zone_ = kZoneIdle;
                    else if (d > run_thr + kZoneHystM) zone_ = kZoneWalk;
                    else if (d > edge_thr + kZoneHystM) zone_ = kZoneRun;
                }
            }

            if (zone_ != kZoneIdle) {
                float target_spd = 0.0f;
                if (zone_ == kZoneWalk) {
                    const float u = std::clamp((walk_thr - d) / std::max(0.05f, walk_thr - run_thr), 0.0f, 1.0f);
                    target_spd = 1.00f + u * 0.60f; // 1.0 .. 1.6 m/s forward
                } else if (zone_ == kZoneRun) {
                    const float u = std::clamp((run_thr - d) / std::max(0.05f, run_thr - edge_thr), 0.0f, 1.0f);
                    target_spd = 2.60f + u * 1.20f; // 2.6 .. 3.8 m/s forward (mostly RUN when far!)
                } else {
                    target_spd = 3.80f; // Edge clamps at max run + red warning ring
                }
                zone_fwd_mps = target_spd;
                zone_right_mps = 0.0f;
            }
        } else {
            zone_ = kZoneIdle;
        }
        zone_vel_fwd_ += (zone_fwd_mps - zone_vel_fwd_) * std::min(1.0f, dt * 8.0f);
        zone_vel_right_ += (zone_right_mps - zone_vel_right_) * std::min(1.0f, dt * 8.0f);

        // 5. Consume camera-anchored physical room displacement + high-accuracy GPS outdoor delta
        //    When inside WALK/RUN/EDGE rings, do not fight forward glide with backward room-depth delta.
        const float cam_df = (zone_ == kZoneIdle) ? (cam_pending_fwd_ + loc_pending_fwd_) : loc_pending_fwd_;
        const float cam_dr = cam_pending_right_ + loc_pending_right_;
        cam_pending_fwd_ = 0.0f;
        cam_pending_right_ = 0.0f;
        loc_pending_fwd_ = 0.0f;
        loc_pending_right_ = 0.0f;

        // Project fused forward/right displacement into virtual world XY using stabilized yaw
        const float total_fwd = cam_df + (vel_fwd_ + zone_vel_fwd_) * dt + step_fwd + cam_stride_fwd;
        const float total_right = cam_dr + (vel_right_ + zone_vel_right_) * dt;
        const float yaw_rad = smooth_yaw_ * (3.14159265f / 180.0f);
        const float cy = std::cos(yaw_rad);
        const float sy = std::sin(yaw_rad);
        world_x_m_ += cy * total_fwd - sy * total_right;
        world_y_m_ += sy * total_fwd + cy * total_right;

        // 6. Height (crouch/jump from laptop camera + gentle barometer delta)
        float baro_h = 0.0f;
        if ((s.sensor_mask & kMaskBaro) != 0 && s.pressure_hpa > 300.0f && s.pressure_hpa < 1200.0f) {
            if (!has_baro_base_) {
                baro_base_hpa_ = s.pressure_hpa;
                has_baro_base_ = true;
            }
            baro_h = std::clamp((baro_base_hpa_ - s.pressure_hpa) * 8.43f, -1.5f, 1.5f);
        }
        const float target_h = cam_fresh ? (cam_.room_height_m * 0.82f + baro_h * 0.18f) : baro_h;
        height_m_ += (target_h - height_m_) * 0.22f;

        // 7. Compute active mask & fusion sync quality [0..1]
        uint16_t mask = s.sensor_mask;
        if (cam_fresh) mask |= kMaskCam;
        if (last_loc_s_ > 0.0 && (now_s - last_loc_s_) < 5.0) mask |= kMaskLoc;
        float q = 0.0f;
        // Phone weight (max 0.40)
        int phone_bits = 0;
        for (int b = 0; b <= 8; ++b) {
            if (s.sensor_mask & (1u << b)) ++phone_bits;
        }
        q += 0.40f * std::clamp(static_cast<float>(phone_bits) / 6.0f, 0.0f, 1.0f);
        // Laptop body camera weight (max 0.45)
        if (cam_fresh) {
            q += 0.45f * std::clamp(cam_.confidence, 0.0f, 1.0f);
        }
        // Cross-device agreement bonus (max 0.15)
        const bool moving = (std::fabs(total_fwd) + std::fabs(total_right)) > 0.004f || new_steps > 0;
        if (cam_fresh) {
            const bool cam_moving = (cam_.step_energy > 0.25f) || (std::fabs(cam_df) + std::fabs(cam_dr) > 0.01f) || (zone_ != kZoneIdle);
            if (cam_moving == moving) q += 0.15f;
        }

        uint8_t out_flags = static_cast<uint8_t>(s.flags & 0x3Fu);
        if (moving) out_flags |= kFlagMoving;
        if (zupt) out_flags |= kFlagZupt;

        OregionOutput out;
        out.sensor_mask = mask;
        out.flags = out_flags;
        out.gear = s.gear;
        out.world_x_m = world_x_m_;
        out.world_y_m = world_y_m_;
        out.height_m = height_m_;
        out.vel_fwd_mps = vel_fwd_;
        out.vel_right_mps = vel_right_;
        out.yaw_deg = smooth_yaw_;
        out.pitch_deg = smooth_pitch_;
        out.roll_deg = smooth_roll_;
        out.body_yaw_deg = cam_fresh ? cam_.body_yaw_deg : 0.0f;
        out.sync_quality = std::clamp(q, 0.0f, 1.0f);
        out.steps_total = steps_total_;
        out.seq = ++out_seq_;
        out.zone = zone_;
        out.ring_scale_x100 = static_cast<uint8_t>(std::clamp(static_cast<int>(std::lround(cam_.ring_scale * 100.0f)), 40, 250));
        out.room_lat_m = room_lat;
        out.room_depth_m = room_dep;
        return out;
    }

private:
    BodyRoomSample cam_{};
    double last_cam_s_ = -1.0;
    double last_imu_s_ = -1.0;
    bool has_cam_base_ = false;
    bool has_cam_origin_ = false;
    float cam_origin_depth_ = 0.0f;
    float cam_origin_lat_ = 0.0f;
    float cam_prev_depth_ = 0.0f;
    float cam_prev_lat_ = 0.0f;
    float cam_pending_fwd_ = 0.0f;
    float cam_pending_right_ = 0.0f;

    float yaw_drift_bias_ = 0.0f;
    float smooth_yaw_ = 0.0f;
    float smooth_pitch_ = 0.0f;
    float smooth_roll_ = 0.0f;

    float still_time_s_ = 0.0f;
    float bias_fwd_ = 0.0f;
    float bias_right_ = 0.0f;
    float vel_fwd_ = 0.0f;
    float vel_right_ = 0.0f;

    bool has_hw_step_base_ = false;
    uint32_t last_hw_step_ = 0;
    double last_hw_step_s_ = -10.0;
    double last_imu_step_s_ = -10.0;
    uint32_t steps_total_ = 0;

    bool has_baro_base_ = false;
    float baro_base_hpa_ = 1013.25f;

    bool has_loc_base_ = false;
    double last_loc_s_ = -10.0;
    double loc_base_lat_ = 0.0;
    double loc_base_lon_ = 0.0;
    float loc_prev_east_ = 0.0f;
    float loc_prev_north_ = 0.0f;
    float loc_pending_fwd_ = 0.0f;
    float loc_pending_right_ = 0.0f;

    float world_x_m_ = 0.0f;
    float world_y_m_ = 0.0f;
    float height_m_ = 0.0f;
    uint8_t zone_ = kZoneIdle;
    float zone_vel_fwd_ = 0.0f;
    float zone_vel_right_ = 0.0f;
    uint32_t out_seq_ = 0;
};

} // namespace jaws

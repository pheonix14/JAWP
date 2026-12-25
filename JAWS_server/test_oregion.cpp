#include "jaws_oregion.hpp"

#include <cmath>
#include <cstdio>

static int g_pass = 0;
static int g_fail = 0;

#define CHECK(cond) do { \
    if (!(cond)) { \
        std::printf("FAIL line %d: %s\n", __LINE__, #cond); \
        ++g_fail; \
    } else { \
        ++g_pass; \
    } \
} while (0)

int main() {
    using namespace jaws;

    // 1. ZUPT prevents drift under stationary accel bias noise
    {
        OregionFusion f;
        ImuSample s{};
        s.sensor_mask = kMaskGrv | kMaskLinAcc | kMaskGyro;
        s.flags = kFlagHeadLook;
        s.lin_fwd_mps2 = 0.14f; // constant sensor DC bias
        s.lin_right_mps2 = -0.10f;
        OregionOutput out{};
        for (int i = 0; i < 100; ++i) {
            out = f.ingest_imu(s, 1.0 + i * 0.02);
        }
        CHECK((out.flags & kFlagZupt) != 0);
        CHECK(std::fabs(out.vel_fwd_mps) < 1e-4f);
        CHECK(std::fabs(out.world_x_m) < 0.03f);
        CHECK(std::fabs(out.world_y_m) < 0.03f);
    }

    // 2. Stabilized un-mirrored 1:1 VR look gain + magnetic spike rejection
    {
        OregionFusion f;
        ImuSample s{};
        s.sensor_mask = kMaskGrv | kMaskRv | kMaskMag | kMaskGyro;
        s.flags = kFlagHeadLook;
        s.yaw_deg = 30.0f;
        s.rv_yaw_deg = 120.0f; // magnetic spike!
        s.mag_ut = 140.0f;     // outside 25..68 uT -> rejected
        OregionOutput out{};
        for (int i = 0; i < 60; ++i) {
            out = f.ingest_imu(s, 2.0 + i * 0.02);
        }
        CHECK(out.yaw_deg > 29.0f && out.yaw_deg < 31.0f); // 1:1 real-world 30 deg, un-mirrored!
    }

    // 3. Camera room displacement anchors virtual position accurately
    {
        OregionFusion f;
        BodyRoomSample b{};
        b.valid = true;
        b.confidence = 0.90f;
        b.room_depth_m = 0.0f;
        b.room_lat_m = 0.0f;
        b.room_height_m = 0.0f;
        f.ingest_body(b, 1.0);

        // Stay inside IDLE center ring (r = 0.19m < 0.25m) to verify pure camera room anchoring
        b.room_depth_m = 0.16f; // stepped 0.16m forward in room
        b.room_lat_m = 0.10f;   // stepped 0.10m right in room
        b.room_height_m = -0.30f; // crouched
        f.ingest_body(b, 1.06);

        ImuSample s{};
        s.sensor_mask = kMaskGrv | kMaskLinAcc | kMaskStep | kMaskMag;
        s.mag_ut = 45.0f;
        OregionOutput out{};
        for (int i = 0; i < 12; ++i) {
            out = f.ingest_imu(s, 1.06 + i * 0.02);
        }
        CHECK(std::fabs(out.world_x_m - 0.16f) < 0.02f);
        CHECK(std::fabs(out.world_y_m - 0.10f) < 0.02f);
        CHECK(out.height_m < -0.15f);
        CHECK((out.sensor_mask & kMaskCam) != 0);
        CHECK(out.sync_quality > 0.70f);
    }

    // 4. Hardware step counter advances virtual position smoothly
    {
        OregionFusion f;
        ImuSample s{};
        s.sensor_mask = kMaskGrv | kMaskStep;
        s.step_count = 100;
        f.ingest_imu(s, 1.0);
        s.step_count = 103; // 3 physical steps
        OregionOutput out = f.ingest_imu(s, 1.02);
        CHECK(out.steps_total == 3u);
        CHECK(std::fabs(out.world_x_m - 3.0f * OregionFusion::kStrideMeters) < 0.02f);
    }

    // 5. Fallback IMU peak step trigger works when hardware step sensor absent
    {
        OregionFusion f;
        ImuSample s{};
        s.sensor_mask = kMaskGrv | kMaskLinAcc;
        s.lin_up_mps2 = 2.4f;
        OregionOutput out = f.ingest_imu(s, 1.0);
        CHECK(out.steps_total == 1u);
        CHECK(out.world_x_m > 0.4f);
    }

    // 6. Camera walk-in-place cadence glides forward smoothly
    {
        OregionFusion f;
        BodyRoomSample b{};
        b.valid = true;
        b.confidence = 0.85f;
        b.step_energy = 1.1f;
        f.ingest_body(b, 1.0);
        ImuSample s{};
        s.sensor_mask = kMaskGrv;
        OregionOutput out{};
        for (int i = 0; i < 20; ++i) {
            f.ingest_body(b, 1.0 + i * 0.02);
            out = f.ingest_imu(s, 1.0 + i * 0.02);
        }
        CHECK(out.world_x_m > 0.2f);
    }

    // 7. JORG 56-byte binary roundtrip
    {
        OregionOutput src{};
        src.sensor_mask = kMaskGrv | kMaskCam | kMaskStep;
        src.flags = kFlagHeadLook | kFlagMoving;
        src.gear = 3;
        src.world_x_m = 12.5f;
        src.world_y_m = -3.25f;
        src.height_m = -0.22f;
        src.yaw_deg = 14.5f;
        src.sync_quality = 0.92f;
        src.steps_total = 42;
        src.seq = 999;
        auto enc = encode_jorg(src);
        OregionOutput dec{};
        CHECK(enc.size() == 68u);
        CHECK(decode_jorg(enc.data(), enc.size(), dec));
        CHECK(dec.sensor_mask == src.sensor_mask);
        CHECK(dec.gear == 3);
        CHECK(std::fabs(dec.world_x_m - 12.5f) < 1e-4f);
        CHECK(std::fabs(dec.world_y_m + 3.25f) < 1e-4f);
        CHECK(dec.steps_total == 42u);
        CHECK(dec.seq == 999u);
    }

    // 8. Close/Normal = GREEN IDLE, Far from camera = WALK -> RUN -> EDGE (with hysteresis)
    {
        OregionFusion f;
        BodyRoomSample b{};
        b.valid = true;
        b.confidence = 0.9f;
        ImuSample s{};
        s.sensor_mask = kMaskGrv;

        // Auto-anchor standing baseline (0.0m) -> IDLE
        b.room_depth_m = 0.0f; b.room_lat_m = 0.0f;
        f.ingest_body(b, 0.98);
        // Too close to camera (+0.45m) -> still GREEN IDLE!
        b.room_depth_m = 0.45f; f.ingest_body(b, 1.00);
        OregionOutput out = f.ingest_imu(s, 1.02);
        CHECK(out.zone == kZoneIdle);

        // Normal distance (0.05m) -> GREEN IDLE!
        b.room_depth_m = 0.05f; f.ingest_body(b, 1.04);
        out = f.ingest_imu(s, 1.06);
        CHECK(out.zone == kZoneIdle);

        // Step back slightly (-0.28m) -> WALK forward!
        b.room_depth_m = -0.28f; f.ingest_body(b, 1.08);
        for (int i = 0; i < 10; ++i) out = f.ingest_imu(s, 1.10 + i * 0.02);
        CHECK(out.zone == kZoneWalk);
        CHECK(out.world_x_m > 0.15f);

        // Step far back (-0.55m) -> RUN forward!
        b.room_depth_m = -0.55f; f.ingest_body(b, 1.32);
        out = f.ingest_imu(s, 1.34);
        CHECK(out.zone == kZoneRun);

        // Hysteresis keeps RUN latched at -0.38m (< -0.36m release)
        b.room_depth_m = -0.38f; f.ingest_body(b, 1.36);
        out = f.ingest_imu(s, 1.38);
        CHECK(out.zone == kZoneRun);

        // Very far back (-0.82m) -> EDGE safety ring
        b.room_depth_m = -0.60f; f.ingest_body(b, 1.40);
        b.room_depth_m = -0.82f; f.ingest_body(b, 1.42);
        out = f.ingest_imu(s, 1.44);
        CHECK(out.zone == kZoneEdge);
    }

    // 9. Wrap-around stability: crossing +175 -> +179 -> -179 -> -175 never whips backwards!
    {
        OregionFusion f;
        ImuSample s{};
        s.sensor_mask = kMaskGrv | kMaskGyro;
        s.flags = kFlagHeadLook;
        s.gyro_yaw_dps = 60.0f;
        OregionOutput prev{};
        s.yaw_deg = 175.0f;
        for (int i = 0; i < 30; ++i) prev = f.ingest_imu(s, 1.0 + i * 0.02);
        const float seq_yaws[] = {177.0f, 179.0f, -179.0f, -177.0f, -175.0f};
        bool ok_step = true;
        for (int k = 0; k < 5; ++k) {
            s.yaw_deg = seq_yaws[k];
            OregionOutput cur = f.ingest_imu(s, 1.62 + k * 0.02);
            const float d = std::fabs(wrap_deg(cur.yaw_deg - prev.yaw_deg));
            if (d > 6.0f) ok_step = false;
            prev = cur;
        }
        CHECK(ok_step);
    }

    // 10. Full sky/ground pitch (-80..+80 deg) + JLOC high-accuracy GPS gating
    {
        OregionFusion f;
        ImuSample s{};
        s.sensor_mask = kMaskGrv | kMaskGyro;
        s.flags = kFlagHeadLook;
        s.gyro_yaw_dps = 50.0f;
        s.pitch_deg = 78.0f;
        OregionOutput up{};
        for (int i = 0; i < 30; ++i) up = f.ingest_imu(s, 1.0 + i * 0.02);
        CHECK(up.pitch_deg > 72.0f && up.pitch_deg <= 85.0f);

        s.pitch_deg = -78.0f;
        OregionOutput dn{};
        for (int i = 0; i < 40; ++i) dn = f.ingest_imu(s, 1.62 + i * 0.02);
        CHECK(dn.pitch_deg < -72.0f && dn.pitch_deg >= -85.0f);

        // Anchor accurate GPS fix, reject noisy indoor fix (25m), accept accurate outdoor move (4m)
        LocationSample loc{};
        loc.lat_deg = 64.000000; loc.lon_deg = -19.000000; loc.acc_m = 4.0f;
        f.ingest_location(loc, 3.0);
        loc.lat_deg = 64.000300; loc.acc_m = 25.0f; // coarse indoor jump -> ignored!
        f.ingest_location(loc, 3.5);
        OregionOutput out = f.ingest_imu(s, 3.6);
        CHECK(std::fabs(out.world_x_m) < 0.05f && std::fabs(out.world_y_m) < 0.05f);
        loc.lat_deg = 64.000018; loc.acc_m = 3.5f; // ~2.0m accurate north move!
        f.ingest_location(loc, 4.0);
        out = f.ingest_imu(s, 4.1);
        CHECK((out.sensor_mask & kMaskLoc) != 0);
        CHECK(std::hypot(out.world_x_m, out.world_y_m) > 1.0f);
    }

    // 11. Regression: leaning close on startup (+0.72m) then settling slightly back (+0.30m) MUST stay GREEN IDLE!
    {
        OregionFusion f;
        BodyRoomSample b{};
        b.valid = true;
        b.confidence = 0.92f;
        ImuSample s{};
        s.sensor_mask = kMaskGrv;

        // First frame captures user super close to camera
        b.room_depth_m = 0.72f; b.room_lat_m = 0.0f;
        f.ingest_body(b, 1.00);
        // Settle slightly back while STILL clearly close (+0.30m > 0) -> must NEVER trigger orange RUN / red EDGE!
        b.room_depth_m = 0.30f;
        f.ingest_body(b, 1.04);
        OregionOutput out = f.ingest_imu(s, 1.06);
        CHECK(out.zone == kZoneIdle);
        CHECK(out.room_depth_m >= 0.0f);

        // Even at +0.20m (still closer than neutral) -> stays GREEN IDLE
        b.room_depth_m = 0.20f;
        f.ingest_body(b, 1.10);
        out = f.ingest_imu(s, 1.12);
        CHECK(out.zone == kZoneIdle);
    }

    // 12. Ring Manager scale propagates via JBDY->JORG and widens WALK/RUN/EDGE thresholds
    {
        OregionFusion f;
        BodyRoomSample b{};
        b.valid = true; b.confidence = 0.9f; b.ring_scale = 1.60f;
        b.room_depth_m = 0.0f; f.ingest_body(b, 1.00);
        ImuSample s{}; s.sensor_mask = kMaskGrv;
        b.room_depth_m = -0.25f; f.ingest_body(b, 1.04); // Inside WALK at 1.0x, SAFE at 1.6x (walk=-0.288m)
        OregionOutput out = f.ingest_imu(s, 1.06);
        CHECK(out.zone == kZoneIdle);
        CHECK(out.ring_scale_x100 == 160u);
        auto enc = encode_jorg(out);
        OregionOutput dec{};
        CHECK(decode_jorg(enc.data(), enc.size(), dec));
        CHECK(dec.ring_scale_x100 == 160u);
    }

    std::printf("OREGION tests: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail == 0 ? 0 : 1;
}

#include <jni.h>
#include <android/log.h>
#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <sys/socket.h>
#include <unistd.h>

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, "JAWCam", __VA_ARGS__)
#define LOGW(...) __android_log_print(ANDROID_LOG_WARN, "JAWCam", __VA_ARGS__)

namespace {

constexpr uint8_t kMagic[4] = {'J', 'C', 'M', 'P'};
constexpr uint32_t kMaxJpegBytes = 4u * 1024u * 1024u;

class JawCamSender {
public:
    ~JawCamSender() { stop(); }

    void start(const std::string& host, int port) {
        stop();
        {
            std::lock_guard<std::mutex> lock(mu_);
            host_ = host;
            port_ = port;
            pending_jpeg_.clear();
            has_pending_ = false;
        }
        frames_sent_.store(0);
        connected_.store(false);
        pinch_l_.store(false);
        pinch_r_.store(false);
        hand_flags_.store(0);
        running_.store(true);
        worker_ = std::thread(&JawCamSender::run_loop, this);
    }

    void stop() {
        running_.store(false);
        if (worker_.joinable()) {
            worker_.join();
        }
        connected_.store(false);
        pinch_l_.store(false);
        pinch_r_.store(false);
        hand_flags_.store(0);
    }

    void push_jpeg(const uint8_t* data, size_t len) {
        if (!running_.load() || !data || len == 0 || len > kMaxJpegBytes) return;
        std::lock_guard<std::mutex> lock(mu_);
        pending_jpeg_.assign(data, data + len);
        has_pending_ = true;
    }

    bool is_connected() const { return connected_.load(); }
    uint64_t frames_sent() const { return frames_sent_.load(); }
    bool is_pinching() const { return pinch_l_.load() || pinch_r_.load(); }
    bool is_pinch_left() const { return pinch_l_.load(); }
    bool is_pinch_right() const { return pinch_r_.load(); }
    int pinch_strength(int idx) const { return (idx == 0 ? str_l_ : str_r_).load(); }
    int hand_conf(int idx) const { return (idx == 0 ? conf_l_ : conf_r_).load(); }
    bool has_full_mesh() const { return has_mesh_.load(); }
    int room_zone() const { return room_zone_.load(); }
    int room_lat_cm() const { return room_lat_cm_.load(); }
    int room_depth_cm() const { return room_depth_cm_.load(); }
    int room_walk_cm() const { return room_walk_cm_.load(); }
    int room_run_cm() const { return room_run_cm_.load(); }
    int room_edge_cm() const { return room_edge_cm_.load(); }
    int room_scan_pct() const { return room_scan_pct_.load(); }
    bool room_scanned() const { return room_scanned_.load(); }
    int depth_cm() const { return depth_cm_.load(); }
    int yaw_deg() const { return yaw_deg_.load(); }
    int hand_flags() const { return hand_flags_.load(); }
    void get_dots(int out[8]) const {
        for (int i = 0; i < 8; ++i) out[i] = dots_[i].load();
    }
    void get_mesh(int idx, int out[42]) const {
        const auto& src = (idx == 0) ? mesh_l_ : mesh_r_;
        for (int i = 0; i < 42; ++i) out[i] = src[i].load();
    }

private:
    static bool send_all(int fd, const uint8_t* buf, size_t len) {
        size_t sent = 0;
        while (sent < len) {
            const ssize_t n = ::send(fd, buf + sent, len - sent, MSG_NOSIGNAL);
            if (n <= 0) {
                if (n < 0 && errno == EINTR) continue;
                return false;
            }
            sent += static_cast<size_t>(n);
        }
        return true;
    }

    void poll_feedback(int fd, std::vector<uint8_t>& rx) {
        uint8_t tmp[128];
        for (;;) {
            const ssize_t n = ::recv(fd, tmp, sizeof(tmp), MSG_DONTWAIT);
            if (n <= 0) break;
            rx.insert(rx.end(), tmp, tmp + n);
        }
        // Parse 100-byte JAWM (Meta Quest-style 21-joint + analog strength), 24-byte JAWQ, or 16-byte JAWP
        while (rx.size() >= 4) {
            if (rx[0] == 'J' && rx[1] == 'A' && rx[2] == 'W' && rx[3] == 'M') {
                if (rx.size() < 100) break;
                pinch_l_.store(rx[4] != 0);
                pinch_r_.store(rx[5] != 0);
                str_l_.store(static_cast<int>(rx[6]));
                str_r_.store(static_cast<int>(rx[7]));
                int16_t dcm = 0, ydeg = 0;
                std::memcpy(&dcm, rx.data() + 8, 2);
                std::memcpy(&ydeg, rx.data() + 10, 2);
                depth_cm_.store(static_cast<int>(dcm));
                yaw_deg_.store(static_cast<int>(ydeg));
                hand_flags_.store(static_cast<int>(rx[12]));
                conf_l_.store(static_cast<int>(rx[13]));
                conf_r_.store(static_cast<int>(rx[14]));
                for (int i = 0; i < 42; ++i) {
                    mesh_l_[i].store(static_cast<int>(rx[16 + i]));
                    mesh_r_[i].store(static_cast<int>(rx[58 + i]));
                }
                // Mirror legacy 2-dot array from INDEX_TIP(8) & THUMB_TIP(4)
                dots_[0].store(static_cast<int>(rx[16 + 8 * 2]));
                dots_[1].store(static_cast<int>(rx[16 + 8 * 2 + 1]));
                dots_[2].store(static_cast<int>(rx[16 + 4 * 2]));
                dots_[3].store(static_cast<int>(rx[16 + 4 * 2 + 1]));
                dots_[4].store(static_cast<int>(rx[58 + 8 * 2]));
                dots_[5].store(static_cast<int>(rx[58 + 8 * 2 + 1]));
                dots_[6].store(static_cast<int>(rx[58 + 4 * 2]));
                dots_[7].store(static_cast<int>(rx[58 + 4 * 2 + 1]));
                has_mesh_.store(true);
                rx.erase(rx.begin(), rx.begin() + 100);
            } else if (rx[0] == 'J' && rx[1] == 'A' && rx[2] == 'W' && rx[3] == 'Q') {
                if (rx.size() < 24) break;
                pinch_l_.store(rx[4] != 0);
                pinch_r_.store(rx[5] != 0);
                uint16_t sq = 0;
                std::memcpy(&sq, rx.data() + 6, 2);
                const int s255 = (static_cast<int>(sq) * 255) / 1000;
                str_l_.store(rx[4] ? s255 : 0);
                str_r_.store(rx[5] ? s255 : 0);
                conf_l_.store((rx[12] & 1) ? 220 : 0);
                conf_r_.store((rx[12] & 2) ? 220 : 0);
                int16_t dcm = 0, ydeg = 0;
                std::memcpy(&dcm, rx.data() + 8, 2);
                std::memcpy(&ydeg, rx.data() + 10, 2);
                depth_cm_.store(static_cast<int>(dcm));
                yaw_deg_.store(static_cast<int>(ydeg));
                hand_flags_.store(static_cast<int>(rx[12]));
                for (int i = 0; i < 8; ++i) dots_[i].store(static_cast<int>(rx[13 + i]));
                rx.erase(rx.begin(), rx.begin() + 24);
            } else if (rx[0] == 'J' && rx[1] == 'Z' && rx[2] == 'N' && rx[3] == '2') {
                if (rx.size() < 12) break;
                room_zone_.store(static_cast<int>(rx[4]));
                room_lat_cm_.store(static_cast<int>(static_cast<int8_t>(rx[5])));
                room_depth_cm_.store(static_cast<int>(static_cast<int8_t>(rx[6])));
                room_walk_cm_.store(static_cast<int>(rx[7]));
                room_run_cm_.store(static_cast<int>(rx[8]));
                room_edge_cm_.store(static_cast<int>(rx[9]));
                room_scan_pct_.store(static_cast<int>(rx[10]));
                room_scanned_.store(rx[11] != 0);
                rx.erase(rx.begin(), rx.begin() + 12);
            } else if (rx[0] == 'J' && rx[1] == 'Z' && rx[2] == 'N' && rx[3] == '1') {
                if (rx.size() < 8) break;
                room_zone_.store(static_cast<int>(rx[4]));
                room_lat_cm_.store(static_cast<int>(static_cast<int8_t>(rx[5])));
                room_depth_cm_.store(static_cast<int>(static_cast<int8_t>(rx[6])));
                rx.erase(rx.begin(), rx.begin() + 8);
            } else if (rx[0] == 'J' && rx[1] == 'A' && rx[2] == 'W' && rx[3] == 'P') {
                if (rx.size() < 16) break;
                pinch_l_.store(rx[4] != 0);
                pinch_r_.store(rx[5] != 0);
                int16_t dcm = 0, ydeg = 0;
                std::memcpy(&dcm, rx.data() + 8, 2);
                std::memcpy(&ydeg, rx.data() + 10, 2);
                depth_cm_.store(static_cast<int>(dcm));
                yaw_deg_.store(static_cast<int>(ydeg));
                hand_flags_.store(static_cast<int>(rx[12]));
                rx.erase(rx.begin(), rx.begin() + 16);
            } else {
                rx.erase(rx.begin());
            }
        }
        if (rx.size() > 512) rx.clear();
    }

    int connect_tcp(const std::string& host, int port) {
        const int fd = ::socket(AF_INET, SOCK_STREAM, 0);
        if (fd < 0) return -1;
        sockaddr_in addr{};
        addr.sin_family = AF_INET;
        addr.sin_port = htons(static_cast<uint16_t>(port));
        if (::inet_pton(AF_INET, host.c_str(), &addr.sin_addr) != 1) {
            ::close(fd);
            return -1;
        }
        int nodelay = 1;
        ::setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &nodelay, sizeof(nodelay));
        timeval tv{};
        tv.tv_sec = 2;
        tv.tv_usec = 0;
        ::setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
        if (::connect(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0) {
            ::close(fd);
            return -1;
        }
        return fd;
    }

    void run_loop() {
        std::vector<uint8_t> frame;
        std::vector<uint8_t> rx;
        uint8_t hdr[8]{};
        std::memcpy(hdr, kMagic, 4);

        while (running_.load()) {
            std::string host;
            int port = 11237;
            {
                std::lock_guard<std::mutex> lock(mu_);
                host = host_;
                port = port_;
            }

            LOGI("Connecting to %s:%d ...", host.c_str(), port);
            const int fd = connect_tcp(host, port);
            if (fd < 0) {
                connected_.store(false);
                std::this_thread::sleep_for(std::chrono::milliseconds(600));
                continue;
            }
            connected_.store(true);
            rx.clear();
            LOGI("Connected to laptop JAWcore %s:%d", host.c_str(), port);

            while (running_.load()) {
                poll_feedback(fd, rx);
                bool got = false;
                {
                    std::lock_guard<std::mutex> lock(mu_);
                    if (has_pending_) {
                        frame.swap(pending_jpeg_);
                        has_pending_ = false;
                        got = true;
                    }
                }
                if (!got) {
                    std::this_thread::sleep_for(std::chrono::milliseconds(3));
                    continue;
                }

                const uint32_t sz = static_cast<uint32_t>(frame.size());
                hdr[4] = static_cast<uint8_t>(sz & 0xFFu);
                hdr[5] = static_cast<uint8_t>((sz >> 8) & 0xFFu);
                hdr[6] = static_cast<uint8_t>((sz >> 16) & 0xFFu);
                hdr[7] = static_cast<uint8_t>((sz >> 24) & 0xFFu);

                if (!send_all(fd, hdr, 8) || !send_all(fd, frame.data(), frame.size())) {
                    LOGW("Send failed (errno=%d); reconnecting", errno);
                    break;
                }
                frames_sent_.fetch_add(1);
            }

            connected_.store(false);
            pinch_l_.store(false);
            pinch_r_.store(false);
            hand_flags_.store(0);
            ::close(fd);
            if (running_.load()) {
                std::this_thread::sleep_for(std::chrono::milliseconds(300));
            }
        }
    }

    std::atomic<bool> running_{false};
    std::atomic<bool> connected_{false};
    std::atomic<uint64_t> frames_sent_{0};
    std::atomic<bool> pinch_l_{false};
    std::atomic<bool> pinch_r_{false};
    std::atomic<int> str_l_{0};
    std::atomic<int> str_r_{0};
    std::atomic<int> conf_l_{0};
    std::atomic<int> conf_r_{0};
    std::atomic<bool> has_mesh_{false};
    std::atomic<int> room_zone_{0};
    std::atomic<int> room_lat_cm_{0};
    std::atomic<int> room_depth_cm_{0};
    std::atomic<int> room_walk_cm_{18};
    std::atomic<int> room_run_cm_{42};
    std::atomic<int> room_edge_cm_{72};
    std::atomic<int> room_scan_pct_{0};
    std::atomic<bool> room_scanned_{false};
    std::atomic<int> depth_cm_{0};
    std::atomic<int> yaw_deg_{0};
    std::atomic<int> hand_flags_{0};
    std::atomic<int> dots_[8]{};
    std::atomic<int> mesh_l_[42]{};
    std::atomic<int> mesh_r_[42]{};
    std::mutex mu_;
    std::string host_ = "10.48.212.73";
    int port_ = 11237;
    std::vector<uint8_t> pending_jpeg_;
    bool has_pending_ = false;
    std::thread worker_;
};

JawCamSender g_sender;

// --- JAWS UDP :11238 Headset Gyro + Control Sender (12-byte JGYR) ---
std::mutex g_udp_mu;
int g_udp_fd = -1;
sockaddr_in g_udp_addr{};

// --- JAWS live PC -> Phone visor stream receiver ("JFRM" over TCP :11240) ---
std::atomic<bool> g_vid_running{false};
std::atomic<bool> g_vid_connected{false};
std::thread g_vid_thread;
std::mutex g_vid_mu;
std::vector<uint8_t> g_vid_jpeg;
uint64_t g_vid_seq = 0;
uint64_t g_vid_last_pulled = 0;

bool recv_all_vid(int fd, uint8_t* dst, size_t n) {
    size_t got = 0;
    while (got < n && g_vid_running.load()) {
        ssize_t r = ::recv(fd, dst + got, n - got, 0);
        if (r > 0) got += static_cast<size_t>(r);
        else if (r < 0 && errno == EINTR) continue;
        else return false;
    }
    return got == n;
}

} // namespace

extern "C" {

JNIEXPORT void JNICALL
Java_com_jawcore_cam_MainActivity_nativeStart(JNIEnv* env, jobject, jstring jhost, jint port) {
    const char* host_c = env->GetStringUTFChars(jhost, nullptr);
    std::string host = host_c ? host_c : "10.48.212.73";
    if (host_c) env->ReleaseStringUTFChars(jhost, host_c);
    g_sender.start(host, static_cast<int>(port));

    std::lock_guard<std::mutex> lock(g_udp_mu);
    if (g_udp_fd >= 0) { ::close(g_udp_fd); g_udp_fd = -1; }
    g_udp_fd = ::socket(AF_INET, SOCK_DGRAM, 0);
    g_udp_addr = {};
    g_udp_addr.sin_family = AF_INET;
    g_udp_addr.sin_port = htons(11238);
    if (::inet_pton(AF_INET, host.c_str(), &g_udp_addr.sin_addr) != 1 && g_udp_fd >= 0) {
        ::close(g_udp_fd);
        g_udp_fd = -1;
    }
}

JNIEXPORT void JNICALL
Java_com_jawcore_cam_MainActivity_nativeStop(JNIEnv*, jobject) {
    g_sender.stop();
    std::lock_guard<std::mutex> lock(g_udp_mu);
    if (g_udp_fd >= 0) { ::close(g_udp_fd); g_udp_fd = -1; }
}

JNIEXPORT void JNICALL
Java_com_jawcore_cam_MainActivity_nativePushJpeg(JNIEnv* env, jobject, jbyteArray jdata, jint len) {
    if (!jdata || len <= 0) return;
    const jsize arr_len = env->GetArrayLength(jdata);
    const int n = (len < arr_len) ? len : arr_len;
    jbyte* ptr = env->GetByteArrayElements(jdata, nullptr);
    if (ptr) {
        g_sender.push_jpeg(reinterpret_cast<const uint8_t*>(ptr), static_cast<size_t>(n));
        env->ReleaseByteArrayElements(jdata, ptr, JNI_ABORT);
    }
}

JNIEXPORT jboolean JNICALL
Java_com_jawcore_cam_MainActivity_nativeIsConnected(JNIEnv*, jobject) {
    return g_sender.is_connected() ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT jlong JNICALL
Java_com_jawcore_cam_MainActivity_nativeFramesSent(JNIEnv*, jobject) {
    return static_cast<jlong>(g_sender.frames_sent());
}

JNIEXPORT jboolean JNICALL
Java_com_jawcore_cam_MainActivity_nativeIsPinching(JNIEnv*, jobject) {
    return g_sender.is_pinching() ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT jboolean JNICALL
Java_com_jawcore_cam_MainActivity_nativePinchLeft(JNIEnv*, jobject) {
    return g_sender.is_pinch_left() ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT jboolean JNICALL
Java_com_jawcore_cam_MainActivity_nativePinchRight(JNIEnv*, jobject) {
    return g_sender.is_pinch_right() ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeDepthCm(JNIEnv*, jobject) {
    return static_cast<jint>(g_sender.depth_cm());
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeYawDeg(JNIEnv*, jobject) {
    return static_cast<jint>(g_sender.yaw_deg());
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeHandFlags(JNIEnv*, jobject) {
    return static_cast<jint>(g_sender.hand_flags());
}

JNIEXPORT jintArray JNICALL
Java_com_jawcore_cam_MainActivity_nativeHandDots(JNIEnv* env, jobject) {
    int vals[8]{};
    g_sender.get_dots(vals);
    jintArray out = env->NewIntArray(8);
    if (out) env->SetIntArrayRegion(out, 0, 8, vals);
    return out;
}

JNIEXPORT jintArray JNICALL
Java_com_jawcore_cam_MainActivity_nativeHandMesh(JNIEnv* env, jobject, jint handIdx) {
    int vals[42]{};
    g_sender.get_mesh(static_cast<int>(handIdx), vals);
    jintArray out = env->NewIntArray(42);
    if (out) env->SetIntArrayRegion(out, 0, 42, vals);
    return out;
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativePinchStrength(JNIEnv*, jobject, jint handIdx) {
    return static_cast<jint>(g_sender.pinch_strength(static_cast<int>(handIdx)));
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeHandConf(JNIEnv*, jobject, jint handIdx) {
    return static_cast<jint>(g_sender.hand_conf(static_cast<int>(handIdx)));
}

JNIEXPORT jboolean JNICALL
Java_com_jawcore_cam_MainActivity_nativeHasFullMesh(JNIEnv*, jobject) {
    return g_sender.has_full_mesh() ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeRoomZone(JNIEnv*, jobject) {
    return static_cast<jint>(g_sender.room_zone());
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeRoomLatCm(JNIEnv*, jobject) {
    return static_cast<jint>(g_sender.room_lat_cm());
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeRoomDepthCm(JNIEnv*, jobject) {
    return static_cast<jint>(g_sender.room_depth_cm());
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeRoomWalkCm(JNIEnv*, jobject) {
    return static_cast<jint>(g_sender.room_walk_cm());
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeRoomRunCm(JNIEnv*, jobject) {
    return static_cast<jint>(g_sender.room_run_cm());
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeRoomEdgeCm(JNIEnv*, jobject) {
    return static_cast<jint>(g_sender.room_edge_cm());
}

JNIEXPORT jint JNICALL
Java_com_jawcore_cam_MainActivity_nativeRoomScanPct(JNIEnv*, jobject) {
    return static_cast<jint>(g_sender.room_scan_pct());
}

JNIEXPORT jboolean JNICALL
Java_com_jawcore_cam_MainActivity_nativeRoomScanned(JNIEnv*, jobject) {
    return g_sender.room_scanned() ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT void JNICALL
Java_com_jawcore_cam_MainActivity_nativeSendGyro(JNIEnv*, jobject, jint dyaw_x10, jint dpitch_x10,
                                                 jint flags, jint steer, jint throttle, jint gear) {
    std::lock_guard<std::mutex> lock(g_udp_mu);
    if (g_udp_fd < 0) return;
    uint8_t pkt[12]{};
    pkt[0] = 'J'; pkt[1] = 'G'; pkt[2] = 'Y'; pkt[3] = 'R';
    const int16_t dy = static_cast<int16_t>(dyaw_x10);
    const int16_t dp = static_cast<int16_t>(dpitch_x10);
    std::memcpy(pkt + 4, &dy, 2);
    std::memcpy(pkt + 6, &dp, 2);
    pkt[8] = static_cast<uint8_t>(flags & 0xFF);
    pkt[9] = static_cast<uint8_t>(steer & 0xFF);
    pkt[10] = static_cast<uint8_t>(throttle & 0xFF);
    pkt[11] = static_cast<uint8_t>(gear & 0xFF);
    (void)::sendto(g_udp_fd, pkt, sizeof(pkt), MSG_DONTWAIT,
                   reinterpret_cast<const sockaddr*>(&g_udp_addr), sizeof(g_udp_addr));
}

// JAWS OREGION: 60-byte JIMU full-sensor telemetry packet over UDP :11238
JNIEXPORT void JNICALL
Java_com_jawcore_cam_MainActivity_nativeSendImu(
    JNIEnv*, jobject,
    jint sensor_mask, jint flags, jint gear,
    jfloat yaw_deg, jfloat pitch_deg, jfloat roll_deg,
    jfloat rv_yaw_deg, jfloat gyro_yaw_dps,
    jfloat lin_fwd, jfloat lin_right, jfloat lin_up,
    jfloat mag_ut, jfloat pressure_hpa,
    jint step_count, jfloat steer_q, jint seq) {
    std::lock_guard<std::mutex> lock(g_udp_mu);
    if (g_udp_fd < 0) return;
    uint8_t pkt[60]{};
    pkt[0] = 'J'; pkt[1] = 'I'; pkt[2] = 'M'; pkt[3] = 'U';
    const uint16_t sm = static_cast<uint16_t>(sensor_mask & 0xFFFF);
    std::memcpy(pkt + 4, &sm, 2);
    pkt[6] = static_cast<uint8_t>(flags & 0xFF);
    pkt[7] = static_cast<uint8_t>(gear & 0xFF);
    auto put_f = [&](size_t off, float v) { std::memcpy(pkt + off, &v, 4); };
    put_f(8,  yaw_deg);
    put_f(12, pitch_deg);
    put_f(16, roll_deg);
    put_f(20, rv_yaw_deg);
    put_f(24, gyro_yaw_dps);
    put_f(28, lin_fwd);
    put_f(32, lin_right);
    put_f(36, lin_up);
    put_f(40, mag_ut);
    put_f(44, pressure_hpa);
    const uint32_t sc = static_cast<uint32_t>(step_count < 0 ? 0 : step_count);
    std::memcpy(pkt + 48, &sc, 4);
    put_f(52, steer_q);
    const uint32_t sq = static_cast<uint32_t>(seq);
    std::memcpy(pkt + 56, &sq, 4);
    (void)::sendto(g_udp_fd, pkt, sizeof(pkt), MSG_DONTWAIT,
                   reinterpret_cast<const sockaddr*>(&g_udp_addr), sizeof(g_udp_addr));
}

// JAWS OREGION: 40-byte JLOC Location Services fix packet over UDP :11238 (only fused if accuracy <= 8m)
JNIEXPORT void JNICALL
Java_com_jawcore_cam_MainActivity_nativeSendLocation(
    JNIEnv*, jobject,
    jdouble lat_deg, jdouble lon_deg, jfloat alt_m,
    jfloat acc_m, jfloat speed_mps, jfloat bearing_deg, jint seq) {
    std::lock_guard<std::mutex> lock(g_udp_mu);
    if (g_udp_fd < 0) return;
    uint8_t pkt[40]{};
    pkt[0] = 'J'; pkt[1] = 'L'; pkt[2] = 'O'; pkt[3] = 'C';
    std::memcpy(pkt + 4, &lat_deg, 8);
    std::memcpy(pkt + 12, &lon_deg, 8);
    std::memcpy(pkt + 20, &alt_m, 4);
    std::memcpy(pkt + 24, &acc_m, 4);
    std::memcpy(pkt + 28, &speed_mps, 4);
    std::memcpy(pkt + 32, &bearing_deg, 4);
    const uint32_t sq = static_cast<uint32_t>(seq);
    std::memcpy(pkt + 36, &sq, 4);
    (void)::sendto(g_udp_fd, pkt, sizeof(pkt), MSG_DONTWAIT,
                   reinterpret_cast<const sockaddr*>(&g_udp_addr), sizeof(g_udp_addr));
}

JNIEXPORT void JNICALL
Java_com_jawcore_cam_MainActivity_nativeTriggerHostStart(JNIEnv* env, jobject, jstring jhost, jint ctrl_port) {
    const char* host_c = env->GetStringUTFChars(jhost, nullptr);
    std::string host = host_c ? host_c : "10.48.212.73";
    if (host_c) env->ReleaseStringUTFChars(jhost, host_c);
    std::thread([host, ctrl_port]() {
        const int fd = ::socket(AF_INET, SOCK_STREAM, 0);
        if (fd < 0) return;
        sockaddr_in addr{};
        addr.sin_family = AF_INET;
        addr.sin_port = htons(static_cast<uint16_t>(ctrl_port));
        if (::inet_pton(AF_INET, host.c_str(), &addr.sin_addr) == 1) {
            timeval tv{}; tv.tv_sec = 2; tv.tv_usec = 0;
            ::setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
            if (::connect(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == 0) {
                const char* msg = "START_JAW\n";
                (void)::send(fd, msg, std::strlen(msg), MSG_NOSIGNAL);
                LOGI("Sent START_JAW to %s:%d", host.c_str(), static_cast<int>(ctrl_port));
            }
        }
        ::close(fd);
    }).detach();
}

JNIEXPORT void JNICALL
Java_com_jawcore_cam_MainActivity_nativeStartWorldStream(JNIEnv* env, jobject, jstring jhost, jint port) {
    g_vid_running.store(false);
    if (g_vid_thread.joinable()) g_vid_thread.join();
    const char* hc = env->GetStringUTFChars(jhost, nullptr);
    std::string host = hc ? hc : "10.48.212.73";
    if (hc) env->ReleaseStringUTFChars(jhost, hc);
    g_vid_running.store(true);
    {
        std::lock_guard<std::mutex> lock(g_vid_mu);
        g_vid_last_pulled = g_vid_seq;
    }
    g_vid_thread = std::thread([host, port]() {
        std::vector<uint8_t> buf;
        uint8_t hdr[8]{};
        while (g_vid_running.load()) {
            int fd = ::socket(AF_INET, SOCK_STREAM, 0);
            if (fd < 0) { std::this_thread::sleep_for(std::chrono::milliseconds(500)); continue; }
            int nodelay = 1;
            ::setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &nodelay, sizeof(nodelay));
            sockaddr_in addr{};
            addr.sin_family = AF_INET;
            addr.sin_port = htons(static_cast<uint16_t>(port));
            if (::inet_pton(AF_INET, host.c_str(), &addr.sin_addr) != 1 ||
                ::connect(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0) {
                ::close(fd);
                g_vid_connected.store(false);
                std::this_thread::sleep_for(std::chrono::milliseconds(800));
                continue;
            }
            g_vid_connected.store(true);
            LOGI("Connected to JAWS live video stream %s:%d", host.c_str(), static_cast<int>(port));
            while (g_vid_running.load()) {
                if (!recv_all_vid(fd, hdr, 8)) break;
                if (hdr[0] != 'J' || hdr[1] != 'F' || hdr[2] != 'R' || hdr[3] != 'M') break;
                uint32_t sz = 0;
                std::memcpy(&sz, hdr + 4, 4);
                if (sz == 0 || sz > 4u * 1024u * 1024u) break;
                buf.resize(sz);
                if (!recv_all_vid(fd, buf.data(), sz)) break;
                std::lock_guard<std::mutex> lock(g_vid_mu);
                g_vid_jpeg.swap(buf);
                ++g_vid_seq;
            }
            g_vid_connected.store(false);
            ::close(fd);
        }
    });
}

JNIEXPORT void JNICALL
Java_com_jawcore_cam_MainActivity_nativeStopWorldStream(JNIEnv*, jobject) {
    g_vid_running.store(false);
    g_vid_connected.store(false);
    if (g_vid_thread.joinable()) g_vid_thread.join();
}

JNIEXPORT jboolean JNICALL
Java_com_jawcore_cam_MainActivity_nativeWorldConnected(JNIEnv*, jobject) {
    return g_vid_connected.load() ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT jbyteArray JNICALL
Java_com_jawcore_cam_MainActivity_nativePullWorldJpeg(JNIEnv* env, jobject) {
    std::lock_guard<std::mutex> lock(g_vid_mu);
    if (g_vid_jpeg.empty() || g_vid_seq == g_vid_last_pulled) return nullptr;
    g_vid_last_pulled = g_vid_seq;
    jbyteArray out = env->NewByteArray(static_cast<jsize>(g_vid_jpeg.size()));
    if (!out) return nullptr;
    env->SetByteArrayRegion(out, 0, static_cast<jsize>(g_vid_jpeg.size()),
                            reinterpret_cast<const jbyte*>(g_vid_jpeg.data()));
    return out;
}

// Thin JNI aliases so Oregion2Activity shares the exact same live engine + sensor + video sockets.
JNIEXPORT void JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeStart(JNIEnv* e, jobject o, jstring h, jint p) { Java_com_jawcore_cam_MainActivity_nativeStart(e, o, h, p); }
JNIEXPORT void JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeStop(JNIEnv* e, jobject o) { Java_com_jawcore_cam_MainActivity_nativeStop(e, o); }
JNIEXPORT void JNICALL Java_com_jawcore_cam_Oregion2Activity_nativePushJpeg(JNIEnv* e, jobject o, jbyteArray d, jint l) { Java_com_jawcore_cam_MainActivity_nativePushJpeg(e, o, d, l); }
JNIEXPORT jboolean JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeIsConnected(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeIsConnected(e, o); }
JNIEXPORT jboolean JNICALL Java_com_jawcore_cam_Oregion2Activity_nativePinchLeft(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativePinchLeft(e, o); }
JNIEXPORT jboolean JNICALL Java_com_jawcore_cam_Oregion2Activity_nativePinchRight(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativePinchRight(e, o); }
JNIEXPORT jint JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeHandFlags(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeHandFlags(e, o); }
JNIEXPORT jintArray JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeHandMesh(JNIEnv* e, jobject o, jint i) { return Java_com_jawcore_cam_MainActivity_nativeHandMesh(e, o, i); }
JNIEXPORT jint JNICALL Java_com_jawcore_cam_Oregion2Activity_nativePinchStrength(JNIEnv* e, jobject o, jint i) { return Java_com_jawcore_cam_MainActivity_nativePinchStrength(e, o, i); }
JNIEXPORT jint JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeHandConf(JNIEnv* e, jobject o, jint i) { return Java_com_jawcore_cam_MainActivity_nativeHandConf(e, o, i); }
JNIEXPORT jboolean JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeHasFullMesh(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeHasFullMesh(e, o); }
JNIEXPORT jint JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeRoomZone(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeRoomZone(e, o); }
JNIEXPORT jint JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeRoomLatCm(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeRoomLatCm(e, o); }
JNIEXPORT jint JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeRoomDepthCm(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeRoomDepthCm(e, o); }
JNIEXPORT jint JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeRoomWalkCm(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeRoomWalkCm(e, o); }
JNIEXPORT jint JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeRoomRunCm(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeRoomRunCm(e, o); }
JNIEXPORT jint JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeRoomEdgeCm(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeRoomEdgeCm(e, o); }
JNIEXPORT jint JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeRoomScanPct(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeRoomScanPct(e, o); }
JNIEXPORT jboolean JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeRoomScanned(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeRoomScanned(e, o); }
JNIEXPORT void JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeSendImu(JNIEnv* e, jobject o, jint a, jint b, jint c, jfloat d, jfloat f, jfloat g, jfloat h, jfloat i, jfloat j, jfloat k, jfloat l, jfloat m, jfloat n, jint q, jfloat r, jint s) { Java_com_jawcore_cam_MainActivity_nativeSendImu(e, o, a, b, c, d, f, g, h, i, j, k, l, m, n, q, r, s); }
JNIEXPORT void JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeStartWorldStream(JNIEnv* e, jobject o, jstring h, jint p) { Java_com_jawcore_cam_MainActivity_nativeStartWorldStream(e, o, h, p); }
JNIEXPORT void JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeStopWorldStream(JNIEnv* e, jobject o) { Java_com_jawcore_cam_MainActivity_nativeStopWorldStream(e, o); }
JNIEXPORT jboolean JNICALL Java_com_jawcore_cam_Oregion2Activity_nativeWorldConnected(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativeWorldConnected(e, o); }
JNIEXPORT jbyteArray JNICALL Java_com_jawcore_cam_Oregion2Activity_nativePullWorldJpeg(JNIEnv* e, jobject o) { return Java_com_jawcore_cam_MainActivity_nativePullWorldJpeg(e, o); }

} // extern "C"

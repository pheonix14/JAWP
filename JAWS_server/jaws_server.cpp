// JAWS - Just A World Server (Native Windows C++17)
// Central PC server:
//   TCP :11239 - remote control from phone visor (START_JAW / STOP_JAW)
//   TCP :11240 - live UE 5.8 game viewport capture -> JPEG stream ("JFRM") to phone visor

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <wincodec.h>
#include <objbase.h>
#include <shellapi.h>
#include <shlwapi.h>
#include <tlhelp32.h>

#include "jaws_oregion.hpp"

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

namespace {

constexpr uint16_t kGyroPort = 11238;
constexpr uint16_t kBodyRoomPort = 11243;
constexpr uint16_t kCtrlPort = 11239;
constexpr uint16_t kVideoPort = 11240;
constexpr uint8_t kJfrmMagic[4] = {'J', 'F', 'R', 'M'};
constexpr int kStreamW = 960;
constexpr int kStreamH = 540;

std::mutex g_oregion_mu;
jaws::OregionFusion g_oregion;

std::atomic<bool> g_running{true};
std::atomic<HWND> g_ue_hwnd{nullptr};
std::atomic<uint64_t> g_gyro_packets{0};
std::atomic<uint64_t> g_body_packets{0};
std::atomic<bool> g_head_look_active{false};
std::atomic<bool> g_in_car{false};
std::atomic<int> g_gear{0};

double now_sec() {
    using clock = std::chrono::steady_clock;
    static const auto t0 = clock::now();
    return std::chrono::duration<double>(clock::now() - t0).count();
}

bool is_process_running(const char* exe_name) {
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    if (snap == INVALID_HANDLE_VALUE) return false;
    PROCESSENTRY32 pe{};
    pe.dwSize = sizeof(pe);
    bool found = false;
    if (Process32First(snap, &pe)) {
        do {
            if (_stricmp(pe.szExeFile, exe_name) == 0) {
                found = true;
                break;
            }
        } while (Process32Next(snap, &pe));
    }
    CloseHandle(snap);
    return found;
}

BOOL WINAPI console_handler(DWORD) {
    g_running.store(false);
    return TRUE;
}

bool send_all(SOCKET s, const uint8_t* data, size_t len) {
    size_t sent = 0;
    while (sent < len && g_running.load()) {
        int r = send(s, reinterpret_cast<const char*>(data + sent), static_cast<int>(len - sent), 0);
        if (r > 0) {
            sent += static_cast<size_t>(r);
        } else if (r < 0 && WSAGetLastError() == WSAEWOULDBLOCK) {
            Sleep(1);
        } else {
            return false;
        }
    }
    return sent == len;
}

struct FindCtx {
    HWND best = nullptr;
};

BOOL CALLBACK enum_ue_wnd(HWND hwnd, LPARAM lp) {
    if (!IsWindowVisible(hwnd)) return TRUE;
    char title[256]{};
    GetWindowTextA(hwnd, title, sizeof(title));
    if (title[0] == '\0') return TRUE;
    if ((std::strstr(title, "JAW") != nullptr || std::strstr(title, "SouthIceland") != nullptr) &&
        std::strstr(title, "JAWS") == nullptr &&
        std::strstr(title, "Body Tracker") == nullptr &&
        std::strstr(title, "JAWcore") == nullptr &&
        std::strstr(title, "PowerShell") == nullptr &&
        std::strstr(title, "cmd.exe") == nullptr &&
        std::strstr(title, "Terminal") == nullptr &&
        std::strstr(title, "File Explorer") == nullptr &&
        std::strstr(title, "jawssources") == nullptr) {
        reinterpret_cast<FindCtx*>(lp)->best = hwnd;
        return FALSE;
    }
    return TRUE;
}

void gyro_thread() {
    SOCKET s = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (s == INVALID_SOCKET) return;
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(kGyroPort);
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    if (bind(s, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == SOCKET_ERROR) {
        std::printf("[JAWS] Failed to bind UDP gyro port :%u\n", kGyroPort);
        closesocket(s);
        return;
    }
    u_long nb = 1;
    ioctlsocket(s, FIONBIO, &nb);
    sockaddr_in ue_fwd{};
    ue_fwd.sin_family = AF_INET;
    ue_fwd.sin_port = htons(11242);
    ue_fwd.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    std::printf("[JAWS OREGION] Phone IMU/gyro relay ready: UDP :%u (JIMU + JGYR) -> UE 5.8 127.0.0.1:11242 (JORG)\n", kGyroPort);

    uint8_t buf[128]{};
    while (g_running.load()) {
        fd_set rfds;
        FD_ZERO(&rfds);
        FD_SET(s, &rfds);
        timeval tv{0, 100000};
        if (select(0, &rfds, nullptr, nullptr, &tv) <= 0) continue;
        int n = recv(s, reinterpret_cast<char*>(buf), sizeof(buf), 0);
        if (n < 12) continue;

        jaws::LocationSample loc{};
        if (jaws::decode_jloc(buf, static_cast<size_t>(n), loc)) {
            std::lock_guard<std::mutex> lock(g_oregion_mu);
            g_oregion.ingest_location(loc, now_sec());
            continue;
        }

        jaws::ImuSample imu{};
        bool is_jimu = jaws::decode_jimu(buf, static_cast<size_t>(n), imu);
        if (!is_jimu) {
            if (buf[0] != 'J' || buf[1] != 'G' || buf[2] != 'Y' || buf[3] != 'R') continue;
            // Convert legacy 12B JGYR packet into ImuSample so both APKs fuse seamlessly!
            int16_t ay_x10 = 0, ap_x10 = 0;
            std::memcpy(&ay_x10, buf + 4, 2);
            std::memcpy(&ap_x10, buf + 6, 2);
            imu.sensor_mask = jaws::kMaskGrv;
            imu.yaw_deg = static_cast<float>(ay_x10) * 0.1f;
            imu.pitch_deg = static_cast<float>(ap_x10) * 0.1f;
            imu.flags = buf[8];
            imu.gear = buf[11];
        }

        jaws::OregionOutput fused{};
        {
            std::lock_guard<std::mutex> lock(g_oregion_mu);
            fused = g_oregion.ingest_imu(imu, now_sec());
        }
        auto jorg = jaws::encode_jorg(fused);
        sendto(s, reinterpret_cast<const char*>(jorg.data()), static_cast<int>(jorg.size()), 0,
               reinterpret_cast<const sockaddr*>(&ue_fwd), sizeof(ue_fwd));

        g_head_look_active.store((fused.flags & jaws::kFlagHeadLook) != 0);
        g_in_car.store((fused.flags & jaws::kFlagCockpit) != 0);
        g_gear.store(static_cast<int>(fused.gear));
        const uint64_t cnt = g_gyro_packets.fetch_add(1) + 1;
        if (cnt == 1 || (cnt % 250) == 0) {
            std::printf("[JAWS OREGION] n=%llu mask=0x%03x sync=%.0f%% zone=%s r=%.2fm pos=(%.2f,%.2f,%.2f)m yaw=%.1f st=%u cam=%d zupt=%d\n",
                        static_cast<unsigned long long>(cnt),
                        fused.sensor_mask,
                        fused.sync_quality * 100.0f,
                        jaws::zone_name(fused.zone),
                        std::hypot(fused.room_lat_m, fused.room_depth_m),
                        fused.world_x_m, fused.world_y_m, fused.height_m,
                        fused.yaw_deg, fused.steps_total,
                        (fused.sensor_mask & jaws::kMaskCam) ? 1 : 0,
                        (fused.flags & jaws::kFlagZupt) ? 1 : 0);
            std::fflush(stdout);
        }
    }
    closesocket(s);
}

void body_room_thread() {
    SOCKET s = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (s == INVALID_SOCKET) return;
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(kBodyRoomPort);
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(s, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == SOCKET_ERROR) {
        std::printf("[JAWS OREGION] Failed to bind laptop body port :%u\n", kBodyRoomPort);
        closesocket(s);
        return;
    }
    u_long nb = 1;
    ioctlsocket(s, FIONBIO, &nb);
    std::printf("[JAWS OREGION] Laptop body-cam listener ready: UDP 127.0.0.1:%u (JBDY)\n", kBodyRoomPort);

    uint8_t buf[128]{};
    while (g_running.load()) {
        fd_set rfds;
        FD_ZERO(&rfds);
        FD_SET(s, &rfds);
        timeval tv{0, 100000};
        if (select(0, &rfds, nullptr, nullptr, &tv) <= 0) continue;
        int n = recv(s, reinterpret_cast<char*>(buf), sizeof(buf), 0);
        jaws::BodyRoomSample b{};
        if (!jaws::decode_jbdy(buf, static_cast<size_t>(n), b)) continue;
        {
            std::lock_guard<std::mutex> lock(g_oregion_mu);
            g_oregion.ingest_body(b, now_sec());
        }
        const uint64_t bc = g_body_packets.fetch_add(1) + 1;
        if (bc == 1) {
            std::printf("[JAWS OREGION] Laptop JAWcore body-cam synced! conf=%.2f depth=%.2fm lat=%.2fm\n",
                        b.confidence, b.room_depth_m, b.room_lat_m);
        }
    }
    closesocket(s);
}

bool capture_and_encode_jpeg(IWICImagingFactory* wic, std::vector<uint8_t>& out_jpeg) {
    FindCtx ctx{};
    EnumWindows(enum_ue_wnd, reinterpret_cast<LPARAM>(&ctx));
    g_ue_hwnd.store(ctx.best);
    HWND target = (ctx.best && !IsIconic(ctx.best)) ? ctx.best : GetDesktopWindow();

    RECT wrc{};
    if (!GetWindowRect(target, &wrc)) return false;
    int sw = wrc.right - wrc.left;
    int sh = wrc.bottom - wrc.top;
    if (sw < 64 || sh < 64) {
        target = GetDesktopWindow();
        if (!GetWindowRect(target, &wrc)) return false;
        sw = wrc.right - wrc.left;
        sh = wrc.bottom - wrc.top;
    }
    if (sw < 64 || sh < 64) return false;

    HDC screen_dc = GetDC(nullptr);
    if (!screen_dc) return false;
    HDC mem_dc = CreateCompatibleDC(screen_dc);
    BITMAPINFO bmi{};
    bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bmi.bmiHeader.biWidth = kStreamW;
    bmi.bmiHeader.biHeight = -kStreamH;
    bmi.bmiHeader.biPlanes = 1;
    bmi.bmiHeader.biBitCount = 32;
    bmi.bmiHeader.biCompression = BI_RGB;

    void* bits = nullptr;
    HBITMAP dib = CreateDIBSection(mem_dc, &bmi, DIB_RGB_COLORS, &bits, nullptr, 0);
    if (!dib || !bits) {
        if (dib) DeleteObject(dib);
        DeleteDC(mem_dc);
        ReleaseDC(nullptr, screen_dc);
        return false;
    }
    HGDIOBJ old = SelectObject(mem_dc, dib);
    SetStretchBltMode(mem_dc, COLORONCOLOR);

    bool captured = false;
    if (ctx.best && !IsIconic(ctx.best)) {
        // PW_RENDERFULLCONTENT (2) captures DWM/DX12 swapchains like UE 5.8 reliably
        HDC cap_dc = CreateCompatibleDC(screen_dc);
        HBITMAP cap_bmp = CreateCompatibleBitmap(screen_dc, sw, sh);
        if (cap_dc && cap_bmp) {
            HGDIOBJ cap_old = SelectObject(cap_dc, cap_bmp);
            if (PrintWindow(target, cap_dc, 2)) {
                // Crop Editor chrome/toolbar so the phone headset shows pure borderless 3D world
                char title[256]{};
                GetWindowTextA(target, title, sizeof(title));
                const bool is_editor = (std::strstr(title, "Unreal Editor") != nullptr);
                const int cx = (sw > 400) ? (is_editor ? 16 : 8) : 0;
                const int cy = (sh > 300) ? (is_editor ? 156 : 32) : 0;
                const int cb = (sh > 300) ? (is_editor ? 42 : 8) : 0;
                const int cw = sw - cx * 2;
                const int ch = sh - cy - cb;
                if (cw > 64 && ch > 64) {
                    StretchBlt(mem_dc, 0, 0, kStreamW, kStreamH, cap_dc, cx, cy, cw, ch, SRCCOPY);
                } else {
                    StretchBlt(mem_dc, 0, 0, kStreamW, kStreamH, cap_dc, 0, 0, sw, sh, SRCCOPY);
                }
                captured = true;
            }
            SelectObject(cap_dc, cap_old);
        }
        if (cap_bmp) DeleteObject(cap_bmp);
        if (cap_dc) DeleteDC(cap_dc);
    }
    if (!captured) {
        StretchBlt(mem_dc, 0, 0, kStreamW, kStreamH, screen_dc, wrc.left, wrc.top, sw, sh, SRCCOPY);
    }
    GdiFlush();

    bool ok = false;
    IStream* mem_stream = SHCreateMemStream(nullptr, 0);
    if (mem_stream) {
        IWICBitmapEncoder* enc = nullptr;
        IWICBitmapFrameEncode* frame = nullptr;
        IPropertyBag2* props = nullptr;
        if (SUCCEEDED(wic->CreateEncoder(GUID_ContainerFormatJpeg, nullptr, &enc)) &&
            SUCCEEDED(enc->Initialize(mem_stream, WICBitmapEncoderNoCache)) &&
            SUCCEEDED(enc->CreateNewFrame(&frame, &props))) {
            if (props) {
                PROPBAG2 opt{};
                opt.pstrName = const_cast<LPOLESTR>(L"ImageQuality");
                VARIANT val{};
                val.vt = VT_R4;
                val.fltVal = 0.62f;
                props->Write(1, &opt, &val);
                props->Release();
            }
            WICPixelFormatGUID pf = GUID_WICPixelFormat24bppBGR;
            if (SUCCEEDED(frame->Initialize(nullptr)) &&
                SUCCEEDED(frame->SetSize(kStreamW, kStreamH)) &&
                SUCCEEDED(frame->SetPixelFormat(&pf))) {
                std::vector<uint8_t> bgr(static_cast<size_t>(kStreamW * kStreamH * 3));
                const uint8_t* src = static_cast<const uint8_t*>(bits);
                for (int i = 0; i < kStreamW * kStreamH; ++i) {
                    bgr[static_cast<size_t>(i) * 3 + 0] = src[static_cast<size_t>(i) * 4 + 0];
                    bgr[static_cast<size_t>(i) * 3 + 1] = src[static_cast<size_t>(i) * 4 + 1];
                    bgr[static_cast<size_t>(i) * 3 + 2] = src[static_cast<size_t>(i) * 4 + 2];
                }
                if (SUCCEEDED(frame->WritePixels(kStreamH, kStreamW * 3, static_cast<UINT>(bgr.size()), bgr.data())) &&
                    SUCCEEDED(frame->Commit()) &&
                    SUCCEEDED(enc->Commit())) {
                    STATSTG st{};
                    if (SUCCEEDED(mem_stream->Stat(&st, STATFLAG_NONAME)) && st.cbSize.QuadPart > 0) {
                        LARGE_INTEGER zero{};
                        mem_stream->Seek(zero, STREAM_SEEK_SET, nullptr);
                        out_jpeg.resize(static_cast<size_t>(st.cbSize.QuadPart));
                        ULONG read = 0;
                        if (SUCCEEDED(mem_stream->Read(out_jpeg.data(), static_cast<ULONG>(out_jpeg.size()), &read))) {
                            out_jpeg.resize(read);
                            ok = (read > 100);
                        }
                    }
                }
            }
            if (frame) frame->Release();
            if (enc) enc->Release();
        }
        mem_stream->Release();
    }

    SelectObject(mem_dc, old);
    DeleteObject(dib);
    DeleteDC(mem_dc);
    ReleaseDC(nullptr, screen_dc);
    return ok;
}

void control_thread() {
    SOCKET ls = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (ls == INVALID_SOCKET) return;
    int reuse = 1;
    setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, reinterpret_cast<const char*>(&reuse), sizeof(reuse));
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(kCtrlPort);
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    if (bind(ls, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == SOCKET_ERROR || listen(ls, 2) == SOCKET_ERROR) {
        std::printf("[JAWS] Failed to listen on control port :%u\n", kCtrlPort);
        closesocket(ls);
        return;
    }
    u_long nb = 1;
    ioctlsocket(ls, FIONBIO, &nb);
    std::printf("[JAWS] Control listener ready on TCP :%u (START_JAW / STOP_JAW)\n", kCtrlPort);

    while (g_running.load()) {
        fd_set rfds;
        FD_ZERO(&rfds);
        FD_SET(ls, &rfds);
        timeval tv{0, 250000};
        if (select(0, &rfds, nullptr, nullptr, &tv) <= 0) continue;
        SOCKET cli = accept(ls, nullptr, nullptr);
        if (cli == INVALID_SOCKET) continue;
        u_long blk = 0;
        ioctlsocket(cli, FIONBIO, &blk);
        DWORD rcv_to = 2000;
        setsockopt(cli, SOL_SOCKET, SO_RCVTIMEO, reinterpret_cast<const char*>(&rcv_to), sizeof(rcv_to));
        char buf[128]{};
        int n = recv(cli, buf, sizeof(buf) - 1, 0);
        if (n > 0) {
            std::string cmd(buf, static_cast<size_t>(n));
            if (cmd.find("START_JAW") != std::string::npos) {
                if (!is_process_running("jaw.exe")) {
                    std::printf("[JAWS] Launching JAWcore (--auto-start)\n");
                    ShellExecuteA(nullptr, "open", "F:\\JAWP\\JAWcore\\build\\jaw.exe",
                                  "--auto-start", "F:\\JAWP\\JAWcore\\build", SW_SHOWNORMAL);
                } else {
                    std::printf("[JAWS] JAWcore already running (skipping duplicate launch)\n");
                }
                if (!is_process_running("UnrealEditor.exe")) {
                    std::printf("[JAWS] Launching UE 5.8 JAW Editor\n");
                    ShellExecuteA(nullptr, "open", "E:\\UE_5.8\\Engine\\Binaries\\Win64\\UnrealEditor.exe",
                                  "\"F:\\JAWP\\JAW_UE\\JAW.uproject\"",
                                  "F:\\JAWP\\JAW_UE", SW_SHOWNORMAL);
                } else {
                    std::printf("[JAWS] UE 5.8 JAW Editor already running (skipping duplicate launch)\n");
                }
                std::fflush(stdout);
                const char* ok = "OK_STARTED\n";
                send(cli, ok, static_cast<int>(std::strlen(ok)), 0);
            }
        }
        closesocket(cli);
    }
    closesocket(ls);
}

void video_thread() {
    CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    IWICImagingFactory* wic = nullptr;
    if (FAILED(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&wic))) || !wic) {
        std::printf("[JAWS] WIC init failed.\n");
        CoUninitialize();
        return;
    }

    SOCKET ls = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (ls == INVALID_SOCKET) {
        wic->Release();
        CoUninitialize();
        return;
    }
    int reuse = 1;
    setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, reinterpret_cast<const char*>(&reuse), sizeof(reuse));
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(kVideoPort);
    addr.sin_addr.s_addr = htonl(INADDR_ANY);
    if (bind(ls, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == SOCKET_ERROR || listen(ls, 1) == SOCKET_ERROR) {
        std::printf("[JAWS] Failed to listen on video stream port :%u\n", kVideoPort);
        closesocket(ls);
        wic->Release();
        CoUninitialize();
        return;
    }
    u_long nb = 1;
    ioctlsocket(ls, FIONBIO, &nb);
    std::printf("[JAWS] Video streamer ready on TCP :%u (JFRM %dx%d JPEG)\n", kVideoPort, kStreamW, kStreamH);

    std::vector<uint8_t> jpeg;
    uint8_t hdr[8]{};
    std::memcpy(hdr, kJfrmMagic, 4);

    while (g_running.load()) {
        fd_set rfds;
        FD_ZERO(&rfds);
        FD_SET(ls, &rfds);
        timeval tv{0, 250000};
        if (select(0, &rfds, nullptr, nullptr, &tv) <= 0) continue;

        SOCKET cli = accept(ls, nullptr, nullptr);
        if (cli == INVALID_SOCKET) continue;
        u_long blk = 0;
        ioctlsocket(cli, FIONBIO, &blk);
        DWORD snd_to = 3000;
        setsockopt(cli, SOL_SOCKET, SO_SNDTIMEO, reinterpret_cast<const char*>(&snd_to), sizeof(snd_to));
        int nodelay = 1;
        setsockopt(cli, IPPROTO_TCP, TCP_NODELAY, reinterpret_cast<const char*>(&nodelay), sizeof(nodelay));
        std::printf("[JAWS] Phone visor connected to live world stream!\n");
        std::fflush(stdout);

        uint64_t frames = 0;
        while (g_running.load()) {
            const auto t0 = std::chrono::steady_clock::now();
            if (capture_and_encode_jpeg(wic, jpeg)) {
                const uint32_t sz = static_cast<uint32_t>(jpeg.size());
                hdr[4] = static_cast<uint8_t>(sz & 0xFFu);
                hdr[5] = static_cast<uint8_t>((sz >> 8) & 0xFFu);
                hdr[6] = static_cast<uint8_t>((sz >> 16) & 0xFFu);
                hdr[7] = static_cast<uint8_t>((sz >> 24) & 0xFFu);
                if (!send_all(cli, hdr, 8) || !send_all(cli, jpeg.data(), jpeg.size())) {
                    break;
                }
                ++frames;
            }
            const auto elapsed_ms = std::chrono::duration_cast<std::chrono::milliseconds>(
                std::chrono::steady_clock::now() - t0).count();
            if (elapsed_ms < 40) {
                Sleep(static_cast<DWORD>(40 - elapsed_ms));
            }
        }
        closesocket(cli);
        std::printf("[JAWS] Phone visor disconnected (sent %llu frames).\n", static_cast<unsigned long long>(frames));
    }

    closesocket(ls);
    wic->Release();
    CoUninitialize();
}

} // namespace

int main() {
    HANDLE hMutex = CreateMutexA(nullptr, TRUE, "Local\\JAWS_Server_Singleton");
    if (hMutex && GetLastError() == ERROR_ALREADY_EXISTS) {
        CloseHandle(hMutex);
        return 0; // Already running cleanly
    }

    SetConsoleCtrlHandler(console_handler, TRUE);
    WSADATA wsa{};
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {
        if (hMutex) CloseHandle(hMutex);
        return 1;
    }

    std::printf("JAWS - Just A World Server (with JAWS OREGION Fusion) starting...\n");
    std::thread t_gyro(gyro_thread);
    std::thread t_body(body_room_thread);
    std::thread t_ctrl(control_thread);
    std::thread t_vid(video_thread);
    t_gyro.join();
    t_body.join();
    t_ctrl.join();
    t_vid.join();
    WSACleanup();
    if (hMutex) CloseHandle(hMutex);
    return 0;
}

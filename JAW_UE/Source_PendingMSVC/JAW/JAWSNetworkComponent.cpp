#include "JAWSNetworkComponent.h"

#include "Common/UdpSocketBuilder.h"
#include "Sockets.h"
#include "SocketSubsystem.h"

namespace
{
#pragma pack(push, 1)
struct FWireJawPoseV2
{
    uint32 Magic;       // 0x4A415732 ("JAW2")
    uint16 Version;
    uint16 Flags;
    uint32 Seq;
    uint64 TimestampUs;
    float Confidence;
    uint8 Action;
    uint8 HandValid[2];
    uint8 HandGrabbing[2];
    uint8 Reserved[3];
    float Speed;
    float CadenceHz;
    float TorsoLeanDeg;
    float FacingYawDeg;
    float SpeakingLevel;
    float HandGrabStrength[2];
    float HandPinchRatio[2];
    float HandWristUE[2][3];
    float BoneQuats[15][4];
    float WorldUE[33][3];
    uint32 Crc32;
};

struct FWireJawHandV1
{
    uint32 Magic;       // 0x4A415748 ("JAWH")
    uint16 Version;
    uint8 HandIndex;
    uint8 IsGrabbing;
    uint32 Seq;
    uint64 TimestampUs;
    float Confidence;
    float GrabStrength;
    float PinchRatio;
    float LandmarksUE[21][3];
    uint32 Crc32;
};
#pragma pack(pop)

constexpr uint32 kMagicJaw2 = 0x4A415732u;
constexpr uint32 kMagicJawH = 0x4A415748u;
}

UJAWSNetworkComponent::UJAWSNetworkComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    BodyState.BoneQuats.SetNum(15);
    Hands[0].LandmarksUE.SetNum(21);
    Hands[1].LandmarksUE.SetNum(21);
}

void UJAWSNetworkComponent::BeginPlay()
{
    Super::BeginPlay();

    PoseSocket = FUdpSocketBuilder(TEXT("JAW_PoseUdp"))
        .AsNonBlocking()
        .AsReusable()
        .BoundToPort(11236)
        .WithReceiveBufferSize(65536)
        .Build();

    GyroSocket = FUdpSocketBuilder(TEXT("JAW_GyroUdp"))
        .AsNonBlocking()
        .AsReusable()
        .BoundToPort(11242)
        .WithReceiveBufferSize(16384)
        .Build();
}

void UJAWSNetworkComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ISocketSubsystem* Sub = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM);
    if (Sub)
    {
        if (PoseSocket) { PoseSocket->Close(); Sub->DestroySocket(PoseSocket); PoseSocket = nullptr; }
        if (GyroSocket) { GyroSocket->Close(); Sub->DestroySocket(GyroSocket); GyroSocket = nullptr; }
    }
    Super::EndPlay(EndPlayReason);
}

void UJAWSNetworkComponent::ResetGyroReference()
{
    GyroRefYaw = RawGyroYaw;
    GyroRefPitch = RawGyroPitch;
    GyroState.YawDeg = 0.0f;
    GyroState.PitchDeg = 0.0f;
    bHasGyroRef = true;
}

void UJAWSNetworkComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    GyroState.bPinchEdge = false;
    GyroState.bGearUpEdge = false;
    GyroState.bGearDownEdge = false;
    PollPoseSocket();
    PollGyroSocket();
}

void UJAWSNetworkComponent::PollPoseSocket()
{
    if (!PoseSocket) return;
    uint8 Buf[1500];
    int32 BytesRead = 0;
    for (int32 i = 0; i < 16 && PoseSocket->Recv(Buf, sizeof(Buf), BytesRead); ++i)
    {
        if (BytesRead < 4) continue;
        uint32 Magic = 0;
        FMemory::Memcpy(&Magic, Buf, 4);
        if (Magic == kMagicJaw2 && BytesRead >= static_cast<int32>(sizeof(FWireJawPoseV2)))
        {
            FWireJawPoseV2 Pkt;
            FMemory::Memcpy(&Pkt, Buf, sizeof(FWireJawPoseV2));
            BodyState.bValid = (Pkt.Flags & 1u) != 0;
            BodyState.Confidence = Pkt.Confidence;
            BodyState.FacingYawDeg = Pkt.FacingYawDeg;
            BodyState.SpeakingLevel = Pkt.SpeakingLevel;
            BodyState.bLeftPinch = Pkt.HandGrabbing[0] != 0;
            BodyState.bRightPinch = Pkt.HandGrabbing[1] != 0;
            for (int32 b = 0; b < 15; ++b)
            {
                BodyState.BoneQuats[b] = FQuat(Pkt.BoneQuats[b][1], Pkt.BoneQuats[b][2], Pkt.BoneQuats[b][3], Pkt.BoneQuats[b][0]);
            }
            for (int32 h = 0; h < 2; ++h)
            {
                Hands[h].bValid = Pkt.HandValid[h] != 0;
                Hands[h].bGrabbing = Pkt.HandGrabbing[h] != 0;
                Hands[h].GrabStrength = Pkt.HandGrabStrength[h];
                Hands[h].PinchRatio = Pkt.HandPinchRatio[h];
            }
        }
        else if (Magic == kMagicJawH && BytesRead >= static_cast<int32>(sizeof(FWireJawHandV1)))
        {
            FWireJawHandV1 Hp;
            FMemory::Memcpy(&Hp, Buf, sizeof(FWireJawHandV1));
            const int32 Idx = FMath::Clamp<int32>(Hp.HandIndex, 0, 1);
            Hands[Idx].bValid = true;
            Hands[Idx].bGrabbing = Hp.IsGrabbing != 0;
            Hands[Idx].GrabStrength = Hp.GrabStrength;
            Hands[Idx].PinchRatio = Hp.PinchRatio;
            for (int32 k = 0; k < 21; ++k)
            {
                Hands[Idx].LandmarksUE[k] = FVector(Hp.LandmarksUE[k][0], Hp.LandmarksUE[k][1], Hp.LandmarksUE[k][2]);
            }
        }
    }
}

void UJAWSNetworkComponent::PollGyroSocket()
{
    if (!GyroSocket) return;
    uint8 Buf[64];
    int32 BytesRead = 0;
    for (int32 i = 0; i < 16 && GyroSocket->Recv(Buf, sizeof(Buf), BytesRead); ++i)
    {
        if (BytesRead < 12) continue;
        if (Buf[0] != 'J' || Buf[1] != 'G' || Buf[2] != 'Y' || Buf[3] != 'R') continue;
        int16 YawX10 = 0, PitchX10 = 0;
        FMemory::Memcpy(&YawX10, Buf + 4, 2);
        FMemory::Memcpy(&PitchX10, Buf + 6, 2);
        const uint8 Flags = Buf[8];
        RawGyroYaw = static_cast<float>(YawX10) * 0.1f;
        RawGyroPitch = static_cast<float>(PitchX10) * 0.1f;
        if (!bHasGyroRef)
        {
            GyroRefYaw = RawGyroYaw;
            GyroRefPitch = RawGyroPitch;
            bHasGyroRef = true;
        }
        float DY = RawGyroYaw - GyroRefYaw;
        while (DY > 180.0f) DY -= 360.0f;
        while (DY < -180.0f) DY += 360.0f;
        GyroState.bConnected = true;
        // Un-mirrored (+DY) and 67% less sensitive (0.33x) with smooth damping
        GyroState.YawDeg = FMath::FInterpTo(GyroState.YawDeg, DY * 0.33f, 0.016f, 6.0f);
        GyroState.PitchDeg = FMath::FInterpTo(GyroState.PitchDeg, FMath::Clamp((RawGyroPitch - GyroRefPitch) * 0.33f, -60.0f, 60.0f), 0.016f, 6.0f);
        GyroState.bHeadLookEnabled = (Flags & 0x01u) != 0;
        if (Flags & 0x02u) GyroState.bPinchEdge = true;
        if (Flags & 0x08u) GyroState.bGearUpEdge = true;
        if (Flags & 0x10u) GyroState.bGearDownEdge = true;
        GyroState.PhoneGear = static_cast<int32>(Buf[11]);
    }
}

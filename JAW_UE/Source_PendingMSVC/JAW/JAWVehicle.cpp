#include "JAWVehicle.h"

#include "Camera/CameraComponent.h"
#include "Components/InputComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
constexpr float kGearMaxSpeed[7] = {240.0f, 0.0f, 300.0f, 520.0f, 780.0f, 1100.0f, 1500.0f};
FVector2D RotXY(float LX, float LY, float YawDeg)
{
    const float R = FMath::DegreesToRadians(YawDeg);
    return FVector2D(LX * FMath::Cos(R) - LY * FMath::Sin(R), LX * FMath::Sin(R) + LY * FMath::Cos(R));
}
float EaseInOut(float T) { T = FMath::Clamp(T, 0.0f, 1.0f); return T * T * (3.0f - 2.0f * T); }
}

AJAWVehicle::AJAWVehicle()
{
    PrimaryActorTick.bCanEverTick = true;
    RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
    CockpitCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("CockpitCamera"));
    CockpitCamera->SetupAttachment(RootComponent);
    CockpitCamera->bUsePawnControlRotation = false;

    static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereAsset(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
    HandL = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HandL"));
    HandR = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("HandR"));
    SteeringBeacon = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SteeringBeacon"));
    for (UStaticMeshComponent* C : {HandL, HandR, SteeringBeacon})
    {
        C->SetupAttachment(RootComponent);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        if (SphereAsset.Succeeded()) C->SetStaticMesh(SphereAsset.Object);
    }
    HandL->SetWorldScale3D(FVector(0.09f, 0.11f, 0.06f));
    HandR->SetWorldScale3D(FVector(0.09f, 0.11f, 0.06f));
    SteeringBeacon->SetWorldScale3D(FVector(0.12f, 0.12f, 0.12f));
}

void AJAWVehicle::AttachWorldParts(const TArray<AActor*>& InParts, AActor* InDoorDot, const FVector& BaseLoc, float BaseYaw, bool bInIsDeLorean)
{
    bIsDeLorean = bInIsDeLorean;
    SetActorLocationAndRotation(BaseLoc, FRotator(0.0f, BaseYaw, 0.0f));
    BodyParts.Empty();
    for (AActor* A : InParts)
    {
        if (A) BodyParts.Add(A);
    }
    DoorDot = InDoorDot;
    SteeringBeacon->SetRelativeLocation(FVector(8.0f, bIsDeLorean ? -56.0f : -42.0f, 88.0f));
    SyncAttachedParts();
}

void AJAWVehicle::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
    Super::SetupPlayerInputComponent(PlayerInputComponent);
    PlayerInputComponent->BindAxis("MoveForward", this, &AJAWVehicle::SetThrottle);
    PlayerInputComponent->BindAxis("MoveRight", this, &AJAWVehicle::SetSteer);
    PlayerInputComponent->BindAction("Interact", IE_Pressed, this, &AJAWVehicle::OnInteractOrExit);
    PlayerInputComponent->BindAction("GearUp", IE_Pressed, this, &AJAWVehicle::ShiftGearUp);
    PlayerInputComponent->BindAction("GearDown", IE_Pressed, this, &AJAWVehicle::ShiftGearDown);
}

void AJAWVehicle::SetThrottle(float Value) { ThrottleInput = Value; }
void AJAWVehicle::SetSteer(float Value) { SteerInput = Value; }

void AJAWVehicle::ShiftGearUp()
{
    if (GearIndex < 6) { ++GearIndex; ShiftAnimT = 1.0f; }
}

void AJAWVehicle::ShiftGearDown()
{
    if (GearIndex > 0) { --GearIndex; ShiftAnimT = 1.0f; }
}

void AJAWVehicle::EnterVehicle(AController* NewDriver, AActor* ExitingBody)
{
    if (!NewDriver) return;
    PreviousDriverBody = ExitingBody;
    if (ExitingBody) ExitingBody->SetActorHiddenInGame(true);
    if (DoorDot) DoorDot->SetActorHiddenInGame(true);
    AnimStartLoc = ExitingBody ? ExitingBody->GetActorLocation() + FVector(0, 0, 72.0f) : GetActorLocation() + FVector(0, 0, 150.0f);
    AnimStartRot = NewDriver->GetControlRotation();
    AnimT = 0.0f;
    bEntering = true;
    bExiting = false;
    NewDriver->Possess(this);
}

void AJAWVehicle::ExitVehicle()
{
    if (bExiting) return;
    SpeedCmPerSec = 0.0f;
    bExiting = true;
    AnimT = 0.0f;
}

void AJAWVehicle::OnInteractOrExit()
{
    if (!bEntering && !bExiting) ExitVehicle();
}

float AJAWVehicle::TraceGroundZ(float X, float Y, float FallbackZ) const
{
    UWorld* W = GetWorld();
    if (!W) return FallbackZ;
    FCollisionQueryParams Params;
    Params.AddIgnoredActor(this);
    for (AActor* A : BodyParts) { if (A) Params.AddIgnoredActor(A); }
    if (DoorDot) Params.AddIgnoredActor(DoorDot);
    FHitResult Hit;
    if (W->LineTraceSingleByChannel(Hit, FVector(X, Y, FallbackZ + 500.0f), FVector(X, Y, FallbackZ - 2000.0f), ECC_Visibility, Params))
    {
        return Hit.ImpactPoint.Z;
    }
    return FallbackZ;
}

void AJAWVehicle::SyncAttachedParts()
{
    const FVector Loc = GetActorLocation();
    const FRotator Rot = GetActorRotation();
    for (AActor* A : BodyParts)
    {
        if (A) A->SetActorLocationAndRotation(Loc, Rot);
    }
    if (DoorDot)
    {
        const FVector2D D = RotXY(-126.0f, 12.0f, Rot.Yaw);
        DoorDot->SetActorLocation(FVector(Loc.X + D.X, Loc.Y + D.Y, Loc.Z + 96.0f));
    }
}

void AJAWVehicle::SyncHands(float DeltaTime)
{
    const bool bSeated = (GetController() != nullptr);
    HandL->SetVisibility(bSeated);
    HandR->SetVisibility(bSeated);
    if (ShiftAnimT > 0.0f) ShiftAnimT = FMath::Max(0.0f, ShiftAnimT - DeltaTime * 1.9f);
    const float Sh = FMath::Sin(ShiftAnimT * PI);
    const float StR = FMath::DegreesToRadians(SteerAngle * 1.6f);
    HandL->SetRelativeLocation(FVector(4.0f, -70.0f + FMath::Sin(StR) * 4.0f, 88.0f + FMath::Sin(StR) * 8.0f));
    HandR->SetRelativeLocation(FVector(
        FMath::Lerp(4.0f, 6.0f, Sh),
        FMath::Lerp(-42.0f, -14.0f, Sh),
        FMath::Lerp(88.0f - FMath::Sin(StR) * 8.0f, 78.0f, Sh)));
}

void AJAWVehicle::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    const float Yaw = GetActorRotation().Yaw;
    const float FwdYaw = Yaw + 90.0f;

    if (bEntering)
    {
        AnimT += DeltaTime / 3.2f;
        const float K = EaseInOut(AnimT);
        const FVector2D SD = RotXY(-62.0f, -32.0f, Yaw);
        const FVector Target = GetActorLocation() + FVector(SD.X, SD.Y, 104.0f);
        CockpitCamera->SetWorldLocation(FMath::Lerp(AnimStartLoc, Target, K));
        CockpitCamera->SetWorldRotation(FMath::Lerp(AnimStartRot, FRotator(-6.0f, FwdYaw, 0.0f), K));
        if (AnimT >= 1.0f) bEntering = false;
        SyncHands(DeltaTime);
        return;
    }

    if (bExiting)
    {
        AnimT += DeltaTime / 2.8f;
        if (AnimT >= 1.0f)
        {
            bExiting = false;
            AController* C = GetController();
            if (DoorDot) DoorDot->SetActorHiddenInGame(false);
            if (PreviousDriverBody && C)
            {
                const FVector2D OD = RotXY(-260.0f, 15.0f, Yaw);
                const float OX = GetActorLocation().X + OD.X;
                const float OY = GetActorLocation().Y + OD.Y;
                PreviousDriverBody->SetActorLocation(FVector(OX, OY, TraceGroundZ(OX, OY, GetActorLocation().Z) + 92.0f));
                PreviousDriverBody->SetActorHiddenInGame(false);
                if (APawn* P = Cast<APawn>(PreviousDriverBody)) C->Possess(P);
            }
        }
        return;
    }

    if (GetController() != nullptr)
    {
        SteerAngle = FMath::FInterpTo(SteerAngle, SteerInput * 22.0f, DeltaTime, 3.5f);
        const float MaxSpd = kGearMaxSpeed[FMath::Clamp(GearIndex, 0, 6)];
        float TargetSpd = 0.0f;
        if (GearIndex == 0) TargetSpd = -MaxSpd * FMath::Max(0.0f, ThrottleInput);
        else if (GearIndex >= 2) TargetSpd = MaxSpd * FMath::Max(0.0f, ThrottleInput) - (ThrottleInput < 0.0f ? 220.0f : 0.0f);
        SpeedCmPerSec = FMath::FInterpTo(SpeedCmPerSec, TargetSpd, DeltaTime, 0.95f);

        if (FMath::Abs(SpeedCmPerSec) > 8.0f)
        {
            const float Sign = (SpeedCmPerSec >= 0.0f) ? 1.0f : -1.0f;
            const float NewYaw = Yaw + SteerInput * Sign * 16.0f * DeltaTime;
            const float Rad = FMath::DegreesToRadians(NewYaw + 90.0f);
            FVector Loc = GetActorLocation();
            Loc.X += FMath::Cos(Rad) * SpeedCmPerSec * DeltaTime;
            Loc.Y += FMath::Sin(Rad) * SpeedCmPerSec * DeltaTime;
            Loc.Z = TraceGroundZ(Loc.X, Loc.Y, Loc.Z) + 2.0f;
            SetActorLocationAndRotation(Loc, FRotator(0.0f, NewYaw, 0.0f));
            SyncAttachedParts();
        }
        const FVector2D SD = RotXY(-62.0f, -32.0f, GetActorRotation().Yaw);
        CockpitCamera->SetWorldLocation(GetActorLocation() + FVector(SD.X, SD.Y, 104.0f));
        CockpitCamera->SetWorldRotation(FRotator(-6.0f, GetActorRotation().Yaw + 90.0f, -SteerInput * 1.6f));
    }
    SyncHands(DeltaTime);
}

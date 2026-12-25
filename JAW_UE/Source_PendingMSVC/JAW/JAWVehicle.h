#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "JAWVehicle.generated.h"

class UCameraComponent;
class UStaticMeshComponent;

UCLASS()
class JAW_API AJAWVehicle : public APawn
{
    GENERATED_BODY()

public:
    AJAWVehicle();

    virtual void Tick(float DeltaTime) override;
    virtual void SetupPlayerInputComponent(class UInputComponent* PlayerInputComponent) override;

    void AttachWorldParts(const TArray<AActor*>& InParts, AActor* InDoorDot, const FVector& BaseLoc, float BaseYaw, bool bInIsDeLorean);
    void EnterVehicle(AController* NewDriver, AActor* ExitingBody);
    void ExitVehicle();
    void ShiftGearUp();
    void ShiftGearDown();

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) UCameraComponent* CockpitCamera;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) FString VehicleLabel = TEXT("DeLorean");
    UPROPERTY(BlueprintReadOnly) int32 GearIndex = 1; // 0=R, 1=N, 2=1..6=5
    UPROPERTY(BlueprintReadOnly) float SpeedCmPerSec = 0.0f;

private:
    void SetThrottle(float Value);
    void SetSteer(float Value);
    void OnInteractOrExit();
    void SyncAttachedParts();
    void SyncHands(float DeltaTime);
    float TraceGroundZ(float X, float Y, float FallbackZ) const;

    UPROPERTY() TArray<TObjectPtr<AActor>> BodyParts;
    UPROPERTY() TObjectPtr<AActor> DoorDot = nullptr;
    UPROPERTY() TObjectPtr<AActor> PreviousDriverBody = nullptr;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> HandL;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> HandR;
    UPROPERTY() TObjectPtr<UStaticMeshComponent> SteeringBeacon;

    bool bIsDeLorean = true;
    bool bEntering = false;
    bool bExiting = false;
    float AnimT = 0.0f;
    float ThrottleInput = 0.0f;
    float SteerInput = 0.0f;
    float SteerAngle = 0.0f;
    float ShiftAnimT = 0.0f;
    FVector AnimStartLoc;
    FRotator AnimStartRot;
};

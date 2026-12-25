#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "JAWSNetworkComponent.generated.h"

class FSocket;

USTRUCT(BlueprintType)
struct FJAWGyroState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly) bool bConnected = false;
    UPROPERTY(BlueprintReadOnly) float YawDeg = 0.0f;
    UPROPERTY(BlueprintReadOnly) float PitchDeg = 0.0f;
    UPROPERTY(BlueprintReadOnly) bool bHeadLookEnabled = true;
    UPROPERTY(BlueprintReadOnly) bool bPinchEdge = false;
    UPROPERTY(BlueprintReadOnly) bool bGearUpEdge = false;
    UPROPERTY(BlueprintReadOnly) bool bGearDownEdge = false;
    UPROPERTY(BlueprintReadOnly) int32 PhoneGear = 1;
};

USTRUCT(BlueprintType)
struct FJAWHandState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly) bool bValid = false;
    UPROPERTY(BlueprintReadOnly) bool bGrabbing = false;
    UPROPERTY(BlueprintReadOnly) float GrabStrength = 0.0f;
    UPROPERTY(BlueprintReadOnly) float PinchRatio = 1.0f;
    TArray<FVector> LandmarksUE;
};

USTRUCT(BlueprintType)
struct FJAWBodyState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly) bool bValid = false;
    UPROPERTY(BlueprintReadOnly) float Confidence = 0.0f;
    UPROPERTY(BlueprintReadOnly) float FacingYawDeg = 0.0f;
    UPROPERTY(BlueprintReadOnly) float SpeakingLevel = 0.0f;
    UPROPERTY(BlueprintReadOnly) bool bLeftPinch = false;
    UPROPERTY(BlueprintReadOnly) bool bRightPinch = false;
    TArray<FQuat> BoneQuats;
};

UCLASS(ClassGroup=(JAW), meta=(BlueprintSpawnableComponent))
class JAW_API UJAWSNetworkComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UJAWSNetworkComponent();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

    UFUNCTION(BlueprintPure, Category="JAW|Net") FJAWGyroState GetGyroState() const { return GyroState; }
    UFUNCTION(BlueprintPure, Category="JAW|Net") FJAWBodyState GetBodyState() const { return BodyState; }
    UFUNCTION(BlueprintPure, Category="JAW|Net") FJAWHandState GetHandState(int32 HandIndex) const
    {
        return (HandIndex == 1) ? Hands[1] : Hands[0];
    }

    void ResetGyroReference();

private:
    void PollPoseSocket();
    void PollGyroSocket();

    FSocket* PoseSocket = nullptr;  // UDP :11236 (JAW2 + JAWH from JAWcore)
    FSocket* GyroSocket = nullptr;  // UDP :11242 (JGYR relayed from JAWS)

    FJAWGyroState GyroState;
    FJAWBodyState BodyState;
    FJAWHandState Hands[2];

    bool bHasGyroRef = false;
    float RawGyroYaw = 0.0f;
    float RawGyroPitch = 0.0f;
    float GyroRefYaw = 0.0f;
    float GyroRefPitch = 0.0f;
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "JAWKaraCharacter.generated.h"

class UCameraComponent;
class USpringArmComponent;
class USkeletalMeshComponent;
class UJAWSNetworkComponent;

UCLASS()
class JAW_API AJAWKaraCharacter : public ACharacter
{
    GENERATED_BODY()

public:
    AJAWKaraCharacter();

    virtual void BeginPlay() override;
    virtual void Tick(float DeltaTime) override;
    virtual void SetupPlayerInputComponent(class UInputComponent* PlayerInputComponent) override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) USpringArmComponent* CameraBoom;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) UCameraComponent* FollowCamera;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) UJAWSNetworkComponent* NetComp;

private:
    void MoveForward(float Value);
    void MoveRight(float Value);
    void Turn(float Value);
    void LookUp(float Value);
    void ToggleCamera();
    void TryInteract();
    void AssembleKaraParts();

    UPROPERTY() TArray<TObjectPtr<USkeletalMeshComponent>> KaraPartMeshes;
    bool bFirstPerson = false;
};

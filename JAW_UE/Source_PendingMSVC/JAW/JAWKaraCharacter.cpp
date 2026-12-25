#include "JAWKaraCharacter.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "JAWSNetworkComponent.h"
#include "JAWVehicle.h"
#include "Kismet/GameplayStatics.h"

AJAWKaraCharacter::AJAWKaraCharacter()
{
    PrimaryActorTick.bCanEverTick = true;
    GetCapsuleComponent()->InitCapsuleSize(38.0f, 88.0f);
    GetCharacterMovement()->MaxWalkSpeed = 480.0f;
    GetCharacterMovement()->JumpZVelocity = 520.0f;
    GetCharacterMovement()->GravityScale = 1.1f;

    bUseControllerRotationYaw = false;
    GetCharacterMovement()->bOrientRotationToMovement = true;

    CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
    CameraBoom->SetupAttachment(RootComponent);
    CameraBoom->TargetArmLength = 320.0f;
    CameraBoom->SocketOffset = FVector(0.0f, 0.0f, 55.0f);
    CameraBoom->bUsePawnControlRotation = true;

    FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
    FollowCamera->SetupAttachment(CameraBoom, USpringArmComponent::SocketName);
    FollowCamera->bUsePawnControlRotation = false;

    NetComp = CreateDefaultSubobject<UJAWSNetworkComponent>(TEXT("JAWSNet"));
}

void AJAWKaraCharacter::BeginPlay()
{
    Super::BeginPlay();
    AssembleKaraParts();
}

void AJAWKaraCharacter::AssembleKaraParts()
{
    USkeletalMeshComponent* Leader = GetMesh();
    Leader->SetRelativeLocation(FVector(0.0f, 0.0f, -88.0f));
    Leader->SetRelativeRotation(FRotator(0.0f, -90.0f, 0.0f));
    Leader->SetRelativeScale3D(FVector(100.0f, 100.0f, 100.0f));

    USkeletalMesh* MainMesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/JAWS/Kara/kara_-_detroit_become_human/SkeletalMeshes/Object_7.Object_7"));
    if (MainMesh) Leader->SetSkeletalMeshAsset(MainMesh);

    UAnimSequence* KaraAnim = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/JAWS/Kara/kara_-_detroit_become_human/SkeletalMeshes/Kara_Anim.Kara_Anim"));
    if (KaraAnim)
    {
        Leader->SetAnimationMode(EAnimationMode::AnimationSingleNode);
        Leader->PlayAnimation(KaraAnim, true);
    }

    for (int32 idx = 8; idx <= 20; ++idx)
    {
        const FString Path = FString::Printf(
            TEXT("/Game/JAWS/Kara/kara_-_detroit_become_human/SkeletalMeshes/Object_%d.Object_%d"), idx, idx);
        USkeletalMesh* Part = LoadObject<USkeletalMesh>(nullptr, *Path);
        if (!Part) continue;
        USkeletalMeshComponent* Comp = NewObject<USkeletalMeshComponent>(this);
        Comp->RegisterComponent();
        Comp->AttachToComponent(Leader, FAttachmentTransformRules::SnapToTargetIncludingScale);
        Comp->SetSkeletalMeshAsset(Part);
        Comp->SetLeaderPoseComponent(Leader);
        KaraPartMeshes.Add(Comp);
    }
}

void AJAWKaraCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
    Super::SetupPlayerInputComponent(PlayerInputComponent);
    PlayerInputComponent->BindAxis("MoveForward", this, &AJAWKaraCharacter::MoveForward);
    PlayerInputComponent->BindAxis("MoveRight", this, &AJAWKaraCharacter::MoveRight);
    PlayerInputComponent->BindAxis("Turn", this, &AJAWKaraCharacter::Turn);
    PlayerInputComponent->BindAxis("LookUp", this, &AJAWKaraCharacter::LookUp);
    PlayerInputComponent->BindAction("Jump", IE_Pressed, this, &ACharacter::Jump);
    PlayerInputComponent->BindAction("Jump", IE_Released, this, &ACharacter::StopJumping);
    PlayerInputComponent->BindAction("Interact", IE_Pressed, this, &AJAWKaraCharacter::TryInteract);
    PlayerInputComponent->BindAction("ToggleCamera", IE_Pressed, this, &AJAWKaraCharacter::ToggleCamera);
}

void AJAWKaraCharacter::MoveForward(float Value)
{
    if (Controller && FMath::Abs(Value) > KINDA_SMALL_NUMBER)
    {
        const FRotator YawRot(0.0f, Controller->GetControlRotation().Yaw, 0.0f);
        AddMovementInput(FRotationMatrix(YawRot).GetUnitAxis(EAxis::X), Value);
    }
}

void AJAWKaraCharacter::MoveRight(float Value)
{
    if (Controller && FMath::Abs(Value) > KINDA_SMALL_NUMBER)
    {
        const FRotator YawRot(0.0f, Controller->GetControlRotation().Yaw, 0.0f);
        AddMovementInput(FRotationMatrix(YawRot).GetUnitAxis(EAxis::Y), Value);
    }
}

void AJAWKaraCharacter::Turn(float Value) { AddControllerYawInput(Value); }
void AJAWKaraCharacter::LookUp(float Value) { AddControllerPitchInput(Value); }

void AJAWKaraCharacter::ToggleCamera()
{
    bFirstPerson = !bFirstPerson;
    CameraBoom->TargetArmLength = bFirstPerson ? 0.0f : 320.0f;
    CameraBoom->SocketOffset = bFirstPerson ? FVector(0.0f, 0.0f, 70.0f) : FVector(0.0f, 0.0f, 55.0f);
}

void AJAWKaraCharacter::TryInteract()
{
    TArray<AActor*> Vehicles;
    UGameplayStatics::GetAllActorsOfClass(GetWorld(), AJAWVehicle::StaticClass(), Vehicles);
    AJAWVehicle* Best = nullptr;
    float BestDist = 650.0f;
    for (AActor* A : Vehicles)
    {
        const float D = FVector::Dist(GetActorLocation(), A->GetActorLocation());
        if (D < BestDist) { BestDist = D; Best = Cast<AJAWVehicle>(A); }
    }
    if (Best) Best->EnterVehicle(GetController(), this);
}

void AJAWKaraCharacter::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    const FJAWGyroState G = NetComp->GetGyroState();
    if (G.bConnected && G.bHeadLookEnabled && Controller)
    {
        FRotator Ctrl = Controller->GetControlRotation();
        Ctrl.Pitch = FMath::Clamp(G.PitchDeg, -70.0f, 70.0f);
        Ctrl.Yaw = G.YawDeg;
        Controller->SetControlRotation(Ctrl);
    }
    if (G.bPinchEdge) TryInteract();
}

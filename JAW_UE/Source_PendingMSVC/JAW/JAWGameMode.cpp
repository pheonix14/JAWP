#include "JAWGameMode.h"

#include "EngineUtils.h"
#include "JAWKaraCharacter.h"
#include "JAWVehicle.h"

AJAWGameMode::AJAWGameMode()
{
    DefaultPawnClass = AJAWKaraCharacter::StaticClass();
}

void AJAWGameMode::BeginPlay()
{
    Super::BeginPlay();

    TArray<AActor*> DeLoreanParts, FerrariParts;
    AActor* DeLoreanDot = nullptr;
    for (TActorIterator<AActor> It(GetWorld()); It; ++It)
    {
#if WITH_EDITOR
        const FString L = It->GetActorLabel();
#else
        const FString L = It->GetName();
#endif
        if (L.Contains(TEXT("DoorRedDot"))) DeLoreanDot = *It;
        else if (L.Contains(TEXT("JAWS_DeLorean_"))) DeLoreanParts.Add(*It);
        else if (L.Contains(TEXT("JAWS_Ferrari_"))) FerrariParts.Add(*It);
    }

    if (DeLoreanParts.Num() > 0)
    {
        AJAWVehicle* Car = GetWorld()->SpawnActor<AJAWVehicle>(DeLoreanParts[0]->GetActorLocation(), DeLoreanParts[0]->GetActorRotation());
        if (Car) Car->AttachWorldParts(DeLoreanParts, DeLoreanDot, DeLoreanParts[0]->GetActorLocation(), DeLoreanParts[0]->GetActorRotation().Yaw, true);
    }
    if (FerrariParts.Num() > 0)
    {
        AJAWVehicle* Fer = GetWorld()->SpawnActor<AJAWVehicle>(FerrariParts[0]->GetActorLocation(), FerrariParts[0]->GetActorRotation());
        if (Fer) Fer->AttachWorldParts(FerrariParts, nullptr, FerrariParts[0]->GetActorLocation(), FerrariParts[0]->GetActorRotation().Yaw, false);
    }
}

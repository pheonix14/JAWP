#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "JAWGameMode.generated.h"

UCLASS()
class JAW_API AJAWGameMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AJAWGameMode();
    virtual void BeginPlay() override;
};

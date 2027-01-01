#pragma once

#include "CoreMinimal.h"
#include "Engine/GameViewportClient.h"
#include "CachePolicy.h"
#include "KestrelViewport.generated.h"

struct FKestrelSurface;

UCLASS()
class STELLARSHIP_API UKestrelViewport : public UGameViewportClient
{
    GENERATED_BODY()
public:
    virtual void Draw(FViewport* InViewport, FCanvas* SceneCanvas) override;
    bool IsReusing() const { return bReusing; }

private:
    Kestrel::CachePolicy Policy;
    TSharedPtr<FKestrelSurface, ESPMode::ThreadSafe> Surface;
    TWeakObjectPtr<APawn> LastPawn;
    bool bReusing = false;
};

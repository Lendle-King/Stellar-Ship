#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/SaveGame.h"
#include "HabitatCore.h"
#include "DisplayPolicy.h"
#include "Habitat.generated.h"

class UCanvas;
class UCameraComponent;
class UCanvasRenderTarget2D;

UCLASS()
class STELLARSHIP_API UHabitatLog : public USaveGame
{
    GENERATED_BODY()
public:
    UPROPERTY(SaveGame)
    int32 LastDay = 0;
    UPROPERTY(SaveGame)
    TArray<int32> Minutes;
    UPROPERTY(SaveGame)
    TArray<int32> History;
};

UCLASS()
class STELLARSHIP_API AHabitatPawn : public APawn
{
    GENERATED_BODY()
public:
    AHabitatPawn();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
    Kestrel::Cabin Cabin;
    Kestrel::Focus Timer;
    bool bShowHints = true;
    bool bWriteFailed = false;
    bool bConfirmExit = false;
    bool bZoom = false;
    FString DisplayStatus() const;
    void Dashboard(UCanvas* Surface, float Left, float Top, float Scale) const;

private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UCameraComponent> Lens;
    UPROPERTY(Transient)
    TObjectPtr<UHabitatLog> Logbook;
    UPROPERTY(Transient)
    TObjectPtr<UCanvasRenderTarget2D> Monitor;
    UFUNCTION()
    void PaintScreen(UCanvas* Surface, int32 PixelWidth, int32 PixelHeight);

    void Use();
    void Seat();
    void Leave();
    void ToggleHints();
    void CycleProfile();
    void ToggleStats();
    void UpdateDisplay(APlayerController* PC, float DeltaSeconds, bool bMoving);
    void Previous();
    void Next();
    void Add();
    void Subtract();
    void ToggleFocus();
    void Confirm();
    void SaveLog();
    void Refresh();
    void SwitchMode(bool bSit);
    void NewDay();
    void AdjustMinutes(int32 Index, int32 Delta);
    void AttachScreen();

    Kestrel::Profile Quality = Kestrel::Profile::Balanced;
    Kestrel::Pacing Pacing;
    int32 UserLimit = 60;
    bool bShowStats = false;
    float PreviousLimit = 0;
    float PreviousPercent = 0;
    float AppliedLimit = -1;
    float AppliedPercent = -1;
    float StatusDuration = 0;
    float StatsTime = 0;
    int32 StatsFrames = 0;
    int32 MeasuredFPS = 0;
    bool bManageDisplay = false;

    bool bInputReady = false;
    bool bSmoke = false;
    bool bScreenPainted = false;
    double ClockCheck = 0;
    float Blend = 0;
    FVector StartEye = FVector::ZeroVector;
    FRotator StartLook = FRotator::ZeroRotator;
};

UCLASS()
class STELLARSHIP_API AHabitatHUD : public AHUD
{
    GENERATED_BODY()
public:
    virtual void DrawHUD() override;
};

UCLASS()
class STELLARSHIP_API AHabitatGameMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    AHabitatGameMode();
};

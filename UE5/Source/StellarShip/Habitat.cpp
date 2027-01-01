#include "Habitat.h"
#include "KestrelViewport.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "Widgets/SLeafWidget.h"
#include "Route.h"
#include "ProfilingDebugging/CsvProfiler.h"
#include "Camera/CameraComponent.h"
#include "CanvasItem.h"
#include "Components/InputComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Canvas.h"
#include "Engine/CanvasRenderTarget2D.h"
#include "Engine/Engine.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Fonts/SlateFontInfo.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformApplicationMisc.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Styling/CoreStyle.h"

#if CSV_PROFILER
CSV_DEFINE_CATEGORY(Kestrel, true);
#endif

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, StellarShip, "StellarShip");

namespace
{
using Kestrel::Mode;
const FString Slot(TEXT("Kestrel_Personal_01"));
const int32 Goals[] = {120, 60, 60, 45, 30};
const TCHAR* const Tasks[] = {TEXT("Focus"), TEXT("Exercise"), TEXT("Reading"), TEXT("Maintenance"),
                              TEXT("Journal")};
IConsoleVariable* SceneScale()
{
    static IConsoleVariable* Scale = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
    return Scale;
}
int32 TodayIndex()
{
    return static_cast<int32>(FDateTime::Now().GetDate().ToUnixTimestamp() / 86400);
}
FString Countdown(double Remaining)
{
    const int32 Seconds = FMath::CeilToInt(static_cast<float>(Remaining));
    return FString::Printf(TEXT("%02d:%02d"), Seconds / 60, Seconds % 60);
}
} // namespace

AHabitatGameMode::AHabitatGameMode()
{
    DefaultPawnClass = AHabitatPawn::StaticClass();
    HUDClass = AHUD::StaticClass();
}

AHabitatPawn::AHabitatPawn()
{
    PrimaryActorTick.bCanEverTick = true;
    Lens = CreateDefaultSubobject<UCameraComponent>(TEXT("Eye"));
    SetRootComponent(Lens);
    Lens->bUsePawnControlRotation = false;
    Lens->FieldOfView = 85.f;
    // Baked atlases already include Blender's AgX transform.
    Lens->PostProcessBlendWeight = 1;
    auto& Post = Lens->PostProcessSettings;
    Post.bOverride_ToneCurveAmount = true;
    Post.ToneCurveAmount = 0;
    Post.bOverride_ExpandGamut = true;
    Post.ExpandGamut = 0;
    Post.bOverride_AutoExposureBias = true;
    Post.AutoExposureBias = 0;
}

void AHabitatPawn::BeginPlay()
{
    Super::BeginPlay();
    SetActorLocationAndRotation(FVector(-294, 0, 151), FRotator(-5, 0, 0));
    bSmoke = FParse::Param(FCommandLine::Get(), TEXT("KestrelSmoke"));
    bBenchmark = FParse::Param(FCommandLine::Get(), TEXT("KestrelBench"));
    bNoCache = FParse::Param(FCommandLine::Get(), TEXT("KestrelNoCache"));
    bNoVista = FParse::Param(FCommandLine::Get(), TEXT("KestrelNoVista"));
    // Never change the shared editor's frame limit or viewport resolution in PIE.
    bManageDisplay = !bSmoke && GEngine && GetWorld()->WorldType == EWorldType::Game;
    if (bManageDisplay)
    {
        PreviousLimit = GEngine->GetMaxFPS();
        if (const IConsoleVariable* Scale = SceneScale())
            PreviousPercent = Scale->GetFloat();
        FParse::Value(FCommandLine::Get(), TEXT("KestrelMaxFPS="), UserLimit);
        FString Requested;
        FParse::Value(FCommandLine::Get(), TEXT("KestrelProfile="), Requested);
        if (Requested.Equals(TEXT("Balanced"), ESearchCase::IgnoreCase))
            Quality = Kestrel::Profile::Balanced;
        else if (Requested.Equals(TEXT("Eco"), ESearchCase::IgnoreCase))
            Quality = Kestrel::Profile::Eco;
        else if (Requested.Equals(TEXT("Native"), ESearchCase::IgnoreCase))
            Quality = Kestrel::Profile::Native;
        bShowStats = FParse::Param(FCommandLine::Get(), TEXT("KestrelStats"));
    }
    if (!bSmoke && !bBenchmark && UGameplayStatics::DoesSaveGameExist(Slot, 0))
        Logbook = Cast<UHabitatLog>(UGameplayStatics::LoadGameFromSlot(Slot, 0));
    if (!Logbook || Logbook->Minutes.Num() != 5 || Logbook->History.Num() != 14)
    {
        Logbook = NewObject<UHabitatLog>(this);
        Logbook->Minutes.Init(0, 5);
        Logbook->History.Init(0, 14);
        Logbook->LastDay = TodayIndex();
    }
    NewDay();
    AttachScreen();
    InstallOverlay();
}

void AHabitatPawn::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    UpdateVista(false, 0, 0, 0);
    if (Overlay.IsValid())
    {
        if (UGameViewportClient* View = GetWorld()->GetGameViewport())
            View->RemoveViewportWidgetContent(Overlay.ToSharedRef());
        Overlay.Reset();
    }
    if (bManageDisplay)
    {
        if (GEngine && AppliedLimit > 0 && GEngine->GetMaxFPS() == AppliedLimit)
            GEngine->SetMaxFPS(PreviousLimit);
        if (IConsoleVariable* Scale = SceneScale())
        {
            if (AppliedPercent > 0 && Scale->GetFloat() == AppliedPercent)
                Scale->Set(PreviousPercent, ECVF_SetByGameSetting);
        }
    }
    Super::EndPlay(EndPlayReason);
}

void AHabitatPawn::CycleProfile()
{
    if (Overlay.IsValid())
        Overlay->Invalidate(EInvalidateWidgetReason::Paint);
    if (!bManageDisplay)
        return;
    ++SceneRevision;
    Quality = Kestrel::NextProfile(Quality);
    StatusDuration = 2.5f;
}

void AHabitatPawn::ToggleStats()
{
    if (Overlay.IsValid())
        Overlay->Invalidate(EInvalidateWidgetReason::Paint);
    bShowStats = !bShowStats;
    StatusDuration = 0;
}

void AHabitatPawn::UpdateDisplay(APlayerController* PC, float DeltaSeconds, bool bMoving)
{
    if (!bManageDisplay || !GEngine)
        return;
    Warmup += DeltaSeconds;
    StatsTime += DeltaSeconds;
    ++StatsFrames;
    if (StatsTime >= .5f)
    {
        MeasuredFPS = FMath::RoundToInt(StatsFrames / StatsTime);
        StatsTime = 0;
        StatsFrames = 0;
    }
    StatusDuration = FMath::Max(0.f, StatusDuration - DeltaSeconds);
    const bool bForeground = FPlatformApplicationMisc::IsThisApplicationForeground();
    const bool bTerminal = Cabin.State == Mode::Terminal;
    const int32 TargetFPS = Pacing.Step(Quality, DeltaSeconds, bForeground, bMoving, bTerminal);
    const float Limit = Kestrel::FrameLimit(TargetFPS, UserLimit, PreviousLimit);
    if (AppliedLimit != Limit)
    {
        GEngine->SetMaxFPS(Limit);
        AppliedLimit = Limit;
    }
    int32 Width = 0, Height = 0;
    PC->GetViewportSize(Width, Height);
    bCacheAllowed = !bNoCache && bForeground && !bMoving && Blend <= 0 && Warmup > 3 &&
                    Width > 0 && Height > 0;
    if (Width <= 0 || Height <= 0)
        return;
    UpdateVista(Blend <= 0 && Cabin.State == Mode::Orbit && GetActorLocation().Equals(FVector(238, 0, 142), .01),
                Lens->FieldOfView, Width, Height);
    const float Percent = Kestrel::ScenePercent(Quality, Width, Height, bTerminal);
    if (Percent != AppliedPercent)
    {
        if (IConsoleVariable* Scale = SceneScale())
            Scale->Set(Percent, ECVF_SetByGameSetting);
        AppliedPercent = Percent;
        ++SceneRevision;
    }
}

void AHabitatPawn::UpdateVista(bool bAtEye, float Fov, int32 Width, int32 Height)
{
    const bool Active = !bNoVista && Kestrel::Vista(bVista, bAtEye, Cabin.Heading,
        Cabin.Elevation, Fov, Width, Height);
    if (Active == bVista)
        return;
    bVista = Active;
    ++SceneRevision;
    for (auto& Weak : Interior)
        if (AActor* Actor = Weak.Get())
            Actor->SetActorHiddenInGame(Active);
}

FString AHabitatPawn::DisplayStatus() const
{
    if (!bManageDisplay || (!bShowStats && StatusDuration <= 0))
        return FString();
    const TCHAR* Name = Quality == Kestrel::Profile::Balanced ? TEXT("BALANCED") :
                        Quality == Kestrel::Profile::Eco ? TEXT("ECO") : TEXT("NATIVE");
    const IConsoleVariable* Scale = SceneScale();
    const auto* View = Cast<UKestrelViewport>(GetWorld()->GetGameViewport());
    const TCHAR* Pass = View && View->IsReusing() ? TEXT("CACHE") : bVista ? TEXT("VISTA") : TEXT("LIVE");
    return FString::Printf(TEXT("%s   %s     /     3D %.0f%%     /     %d FPS     /     CAP %.0f"),
                           Pass, Name, Scale ? Scale->GetFloat() : 0.f, MeasuredFPS, GEngine->GetMaxFPS());
}

void AHabitatPawn::AttachScreen()
{
    int32 Sections = 0;
    UMaterialInstanceDynamic* ScreenMat = nullptr;
    for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
    {
        UStaticMeshComponent* Part = It->GetStaticMeshComponent();
        if (!It->ActorHasTag(TEXT("KS_Auto")) || !Part || !Part->GetStaticMesh() || !Part->GetMaterial(0))
            continue;
        ++Sections;
        if (It->ActorHasTag(TEXT("KS_Interior")))
            Interior.Add(TWeakObjectPtr<AActor>(*It));
        // This single room has only eight streamable, baked atlases. Keep close-up
        // detail available without disabling streaming for unrelated UE assets.
        if (bManageDisplay)
            Part->SetTextureForceResidentFlag(true);
        if (It->ActorHasTag(TEXT("KS_Screen")))
            ScreenMat = Part->CreateDynamicMaterialInstance(0);
    }
    if (ScreenMat)
    {
        Monitor = UCanvasRenderTarget2D::CreateCanvasRenderTarget2D(this, UCanvasRenderTarget2D::StaticClass(),
                                                                    1280, 612);
        if (Monitor)
        {
            Monitor->OnCanvasRenderTargetUpdate.AddDynamic(this, &AHabitatPawn::PaintScreen);
            Refresh();
            ScreenMat->SetTextureParameterValue(TEXT("ScreenFeed"), Monitor);
        }
    }
    if (Sections != 32 || Interior.Num() != 30 || !Monitor)
        UE_LOG(LogTemp, Error,
               TEXT("Kestrel: expected 32 imported meshes and the terminal; run Deploy.ps1 Prepare."));
    if (bSmoke)
    {
        // Exercise the live travel/seat state and a screen refresh without writing a save slot.
        Cabin.Move(1, 0, 142);
        Cabin.Use(true);
        bool bFlow = Cabin.State == Mode::Chair;
        Cabin.Use(false);
        bFlow = bFlow && Cabin.State == Mode::Terminal;
        AdjustMinutes(0, 5);
        bFlow = bFlow && Logbook->History[13] == 5;
        Cabin.Return();
        Cabin.Return();
        Cabin.Move(1, 0, 303);
        Cabin.Use(true);
        bFlow = bFlow && Cabin.State == Mode::Bench;
        Cabin.Use(false);
        bFlow = bFlow && Cabin.State == Mode::Orbit;
        Cabin = Kestrel::Cabin{};
        const bool bReady = bFlow && Sections == 32 && Interior.Num() == 30 &&
                            Cast<UKestrelViewport>(GetWorld()->GetGameViewport()) &&
                            bScreenPainted && ScreenMat &&
                            ScreenMat->K2_GetTextureParameterValue(TEXT("ScreenFeed")) == Monitor.Get();
        const FString Report = bReady ? TEXT("KESTREL_RUNTIME_PASS") : TEXT("KESTREL_RUNTIME_FAIL");
        FFileHelper::SaveStringToFile(Report, *(FPaths::ProjectSavedDir() / TEXT("Kestrel.smoke")));
        UE_LOG(LogTemp, Display, TEXT("%s"), *Report);
    }
}

void AHabitatPawn::SetupPlayerInputComponent(UInputComponent* Input)
{
    Super::SetupPlayerInputComponent(Input);
    if (bBenchmark || FParse::Param(FCommandLine::Get(), TEXT("KestrelBench")))
        return;
    Input->BindKey(EKeys::V, IE_Pressed, this, &AHabitatPawn::CycleProfile);
    Input->BindKey(EKeys::P, IE_Pressed, this, &AHabitatPawn::ToggleStats);
    Input->BindKey(EKeys::E, IE_Pressed, this, &AHabitatPawn::Use);
    Input->BindKey(EKeys::F, IE_Pressed, this, &AHabitatPawn::Seat);
    Input->BindKey(EKeys::Q, IE_Pressed, this, &AHabitatPawn::Leave);
    Input->BindKey(EKeys::Escape, IE_Pressed, this, &AHabitatPawn::Leave);
    Input->BindKey(EKeys::Enter, IE_Pressed, this, &AHabitatPawn::Confirm);
    Input->BindKey(EKeys::Tab, IE_Pressed, this, &AHabitatPawn::ToggleHints);
    Input->BindKey(EKeys::Up, IE_Pressed, this, &AHabitatPawn::Previous);
    Input->BindKey(EKeys::Down, IE_Pressed, this, &AHabitatPawn::Next);
    Input->BindKey(EKeys::Left, IE_Pressed, this, &AHabitatPawn::Subtract);
    Input->BindKey(EKeys::Right, IE_Pressed, this, &AHabitatPawn::Add);
    Input->BindKey(EKeys::SpaceBar, IE_Pressed, this, &AHabitatPawn::ToggleFocus);
}

void AHabitatPawn::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    APlayerController* PC = Cast<APlayerController>(GetController());
    if (!PC || !PC->IsLocalController() || !Logbook)
        return;
    if (!bInputReady)
    {
        PC->SetInputMode(FInputModeGameOnly());
        PC->bShowMouseCursor = false;
        bInputReady = true;
    }
    if (bSmoke && GetWorld()->GetTimeSeconds() > 2)
    {
        UKismetSystemLibrary::QuitGame(this, PC, EQuitPreference::Quit, false);
        return;
    }
    ClockCheck -= DeltaSeconds;
    if (ClockCheck <= 0)
    {
        NewDay();
        ClockCheck = 1;
    }
    const int32 SecondsBefore = FMath::CeilToInt(static_cast<float>(Timer.Remaining));
    const int Added = Timer.Tick(DeltaSeconds);
    if (Added)
        AdjustMinutes(0, Added);
    else if (SecondsBefore != FMath::CeilToInt(static_cast<float>(Timer.Remaining)))
        Refresh();

    const auto Down = [PC](FKey Key) { return PC->IsInputKeyDown(Key); };
    bZoom = !bConfirmExit && Cabin.State != Mode::Terminal && Down(EKeys::RightMouseButton);
    if (!bConfirmExit && Blend <= 0)
    {
        float H = 0, V = 0;
        PC->GetInputMouseDelta(H, V);
        const float Sens = bZoom ? .044f : .12f;
        Cabin.Look(H * Sens, V * Sens);
        Cabin.Move(Down(EKeys::W) - Down(EKeys::S), Down(EKeys::D) - Down(EKeys::A),
                   (Down(EKeys::LeftShift) ? 224.0 : 132.0) * FMath::Min(DeltaSeconds, .1f));
    }
    if (bBenchmark)
    {
        const auto* View = Cast<UKestrelViewport>(GetWorld()->GetGameViewport());
        bLastReuse = View && View->IsReusing();
        if (Overlay.IsValid() && (BenchFrame % Kestrel::Route::Samples) == Kestrel::Route::Warm)
            Overlay->Invalidate(EInvalidateWidgetReason::Paint);
    }
#include "Measure.inl"
    const Kestrel::Pose Target = Cabin.Eye();
    FVector Pos(Target.X, Target.Y, Target.Z);
    FRotator Rot(Target.Pitch, Target.Yaw, 0);
    if (Blend > 0)
    {
        Blend = FMath::Max(0.f, Blend - DeltaSeconds / .42f);
        const float A = 1.f - Blend * Blend * (3.f - 2.f * Blend);
        Pos = FMath::Lerp(StartEye, Pos, A);
        Rot = FQuat::Slerp(StartLook.Quaternion(), Rot.Quaternion(), A).Rotator();
    }
    const float Fov = bZoom ? 34.f : (Cabin.State == Mode::Orbit ? 72.f : 85.f);
    const bool bMoving = !Pos.Equals(GetActorLocation(), .00001) ||
                         !Rot.Equals(GetActorRotation(), .00001) ||
                         !FMath::IsNearlyEqual(Lens->FieldOfView, Fov, .01f);
    if (Overlay.IsValid() && (bMoving || bShowStats || StatusDuration > 0))
        Overlay->Invalidate(EInvalidateWidgetReason::Paint);
    UpdateDisplay(PC, DeltaSeconds, bMoving);
    SetActorLocationAndRotation(Pos, Rot);
    Lens->SetFieldOfView(FMath::FInterpTo(Lens->FieldOfView, Fov, DeltaSeconds, 10.f));
}

void AHabitatPawn::NewDay()
{
    if (Kestrel::Rollover(TodayIndex(), Logbook->LastDay, Logbook->Minutes.GetData(),
                          Logbook->History.GetData()))
        SaveLog();
}

void AHabitatPawn::SaveLog()
{
    if (!bSmoke && !bBenchmark)
        bWriteFailed = !UGameplayStatics::SaveGameToSlot(Logbook, Slot, 0);
    Refresh();
}
void AHabitatPawn::AdjustMinutes(int32 Index, int32 Delta)
{
    NewDay();
    Kestrel::Adjust(Logbook->Minutes.GetData(), Logbook->History.GetData(), Index, Delta);
    SaveLog();
}
void AHabitatPawn::Refresh()
{
    if (Overlay.IsValid())
        Overlay->Invalidate(EInvalidateWidgetReason::Paint);
    // The editing HUD covers the physical screen. Sync it once on return.
    if (Monitor && Cabin.State != Mode::Terminal)
    {
        ++SceneRevision;
        Monitor->FastUpdateResource();
    }
}

void AHabitatPawn::SwitchMode(bool bSit)
{
    if (bConfirmExit || Blend > 0)
        return;
    const Mode Before = Cabin.State;
    Cabin.Use(bSit);
    if (Before != Cabin.State)
    {
        StartEye = GetActorLocation();
        StartLook = GetActorRotation();
        Blend = 1;
        Refresh();
    }
}
void AHabitatPawn::Seat()
{
    SwitchMode(true);
}
void AHabitatPawn::Use()
{
    SwitchMode(false);
}
void AHabitatPawn::Leave()
{
    if (Overlay.IsValid())
        Overlay->Invalidate(EInvalidateWidgetReason::Paint);
    if (Cabin.State == Mode::Walking)
        bConfirmExit = !bConfirmExit;
    else
        SwitchMode(true);
}
void AHabitatPawn::Confirm()
{
    if (bConfirmExit)
        UKismetSystemLibrary::QuitGame(this, Cast<APlayerController>(GetController()), EQuitPreference::Quit,
                                       false);
}
void AHabitatPawn::ToggleHints()
{
    if (Overlay.IsValid())
        Overlay->Invalidate(EInvalidateWidgetReason::Paint);
    bShowHints = !bShowHints;
}
void AHabitatPawn::Previous()
{
    if (Cabin.State == Mode::Terminal)
    {
        Cabin.Row = (Cabin.Row + 4) % 5;
        Refresh();
    }
}
void AHabitatPawn::Next()
{
    if (Cabin.State == Mode::Terminal)
    {
        Cabin.Row = (Cabin.Row + 1) % 5;
        Refresh();
    }
}
void AHabitatPawn::Subtract()
{
    if (Cabin.State == Mode::Terminal)
        AdjustMinutes(Cabin.Row, -5);
}
void AHabitatPawn::Add()
{
    if (Cabin.State == Mode::Terminal)
        AdjustMinutes(Cabin.Row, 5);
}
void AHabitatPawn::ToggleFocus()
{
    if (Cabin.State == Mode::Terminal)
    {
        Timer.Toggle();
        Refresh();
    }
}

namespace
{
const FLinearColor Ink(.007f, .016f, .025f);
const FLinearColor Rail(.038f, .081f, .093f);
const FLinearColor Foam(.85f, .92f, .89f);
const FLinearColor Mint(.31f, .86f, .67f);
const FLinearColor Grey(.43f, .61f, .64f);
const FLinearColor Amber(.98f, .57f, .23f);

} // namespace

// Draw on a physical Canvas or in the viewport's independent Slate overlay.
struct FKestrelPanel
{
    UCanvas* Page;
    float Left, Top, S;
    const FGeometry* Geo = nullptr;
    FSlateWindowElementList* List = nullptr;
    int32 Layer = 0;

    FKestrelPanel At(float X, float Y) const
    {
        return {Page, Left + S * X, Top + S * Y, S, Geo, List, Layer};
    }
    FPaintGeometry Rect(float X, float Y, float W, float H) const
    {
        return Geo->ToPaintGeometry(FVector2f(W, H), FSlateLayoutTransform(FVector2f(X, Y)));
    }
    void Block(float X, float Y, float W, float H, FLinearColor Color) const
    {
        if (W <= 0 || H <= 0)
            return;
        if (Geo)
        {
            FSlateDrawElement::MakeBox(*List, Layer, Rect(Left+S*X, Top+S*Y, S*W, S*H),
                FCoreStyle::Get().GetBrush(TEXT("WhiteBrush")), ESlateDrawEffect::None, Color);
            return;
        }
        Page->K2_DrawTexture(nullptr, FVector2D(Left + S * X, Top + S * Y), FVector2D(S * W, S * H),
                             FVector2D::ZeroVector, FVector2D(1, 1), Color, BLEND_Translucent, 0,
                             FVector2D::ZeroVector);
    }
    void Text(float X, float Y, float Size, const FString& Value, FLinearColor Color, bool Center = false) const
    {
        const float Points = static_cast<float>(Kestrel::FontPoints(S * Size));
        const FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle(
            FName(TEXT("Regular")), Points, FFontOutlineSettings());
        if (Geo)
        {
            float Tx = Left + S*X;
            if (Center)
            {
                const auto Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
                Tx -= .5f * static_cast<float>(Measure->Measure(Value, Font).X);
            }
            FSlateDrawElement::MakeText(*List, Layer + 1,
                Rect(FMath::RoundToFloat(Tx), FMath::RoundToFloat(Top + S*Y), S*1280, S*Size*1.2f),
                Value, Font, ESlateDrawEffect::None, Color);
            return;
        }
        FCanvasTextItem Item(FVector2D(Left + S*X, Top + S*Y), FText::FromString(Value), Font, Color);
        Item.bCentreX = Center;
        Page->DrawItem(Item);
    }
};

class SKestrelOverlay final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SKestrelOverlay) {}
    SLATE_END_ARGS()
    void Construct(const FArguments&, AHabitatPawn* Owner)
    {
        Ship = Owner;
        SetVisibility(EVisibility::HitTestInvisible);
    }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geo, const FSlateRect&,
                          FSlateWindowElementList& List, int32 Layer, const FWidgetStyle&, bool) const override
    {
        if (Ship.IsValid())
        {
            const auto Size = Geo.GetLocalSize();
            Ship->DrawOverlay({nullptr, 0, 0, 1, &Geo, &List, Layer}, Size.X, Size.Y);
        }
        return Layer + 1;
    }
private:
    TWeakObjectPtr<AHabitatPawn> Ship;
};

void AHabitatPawn::InstallOverlay()
{
    if (UGameViewportClient* View = GetWorld()->GetGameViewport())
    {
        Overlay = SNew(SKestrelOverlay, this);
        View->AddViewportWidgetContent(Overlay.ToSharedRef(), 10);
    }
}

void AHabitatPawn::PaintScreen(UCanvas* Surface, int32 PixelWidth, int32 PixelHeight)
{
    if (!Surface || !Logbook || PixelHeight <= 0)
        return;
    Dashboard({Surface, 0, 0, PixelWidth / 1280.f});
    bScreenPainted = true;
}

void AHabitatPawn::Dashboard(const FKestrelPanel& P) const
{
    if (!Logbook)
        return;
    const bool Editing = Cabin.State == Mode::Terminal;
    P.Block(0, 0, 1280, 612, Ink);
    P.Block(48, 44, 11, 25, Mint);
    P.Text(78, 39, 30, TEXT("K E S T R E L    /    0 7"), Foam);
    P.Text(456, 43, 23, TEXT("PERSONAL    LOG"), Grey);
    P.Text(1057, 43, 23, FDateTime::Now().ToString(TEXT("%Y . %m . %d")), Mint, true);
    P.Block(48, 94, 1184, 2, Rail);
    P.Text(60, 118, 21, TEXT("DAILY TARGETS"), Grey);
    P.Text(595, 118, 21, TEXT("MIN / GOAL"), Grey);
    P.Block(766, 125, 2, 376, Rail);
    for (int32 I = 0; I < 5; ++I)
    {
        const float Y = 166.f + I * 66.f;
        const bool Active = Editing && I == Cabin.Row;
        if (Active)
        {
            P.Block(48, Y - 6, 682, 53, FLinearColor(.028f, .072f, .077f));
            P.Block(48, Y - 6, 4, 53, Mint);
        }
        P.Text(65, Y, 30, Tasks[I], Active ? Mint : Foam);
        P.Block(284, Y + 12, 276, 11, Rail);
        P.Block(284, Y + 12, 276.f * FMath::Min(1.f, Logbook->Minutes[I] / float(Goals[I])), 11, Mint);
        P.Text(596, Y + 2, 26, FString::Printf(TEXT("%d / %d"), Logbook->Minutes[I], Goals[I]), Foam);
    }
    P.Text(814, 118, 21, TEXT("FOCUS    /    14 DAYS"), Grey);
    P.Text(810, 156, 57, FString::Printf(TEXT("%d MIN"), Logbook->Minutes[0]), Foam);
    int32 Peak = 30;
    for (int32 Value : Logbook->History)
        Peak = FMath::Max(Peak, Value);
    for (int32 I = 0; I < 14; ++I)
    {
        const float Height = FMath::Max(3.f, 141.f * Logbook->History[I] / Peak);
        P.Block(816 + 30 * I, 393 - Height, 19, Height, I == 13 ? Mint : Grey);
    }
    P.Block(816, 408, 417, 1, Rail);
    const bool Running = Timer.Remaining > 0;
    P.Text(815, 435, 24, Running ? TEXT("SESSION   /   RUNNING") : TEXT("SESSION   /   READY"),
           Running ? Mint : Grey);
    P.Text(1137, 430, 32, Running ? Countdown(Timer.Remaining) : FString(TEXT("25:00")), Amber);
    P.Block(48, 518, 1184, 2, Rail);
    if (bWriteFailed)
        P.Text(55, 550, 24, TEXT("SAVE FAILED   /   CHECK LOCAL STORAGE"), Amber);
    else if (Editing)
        P.Text(
            640, 550, 23,
            TEXT("UP / DOWN   Select      LEFT / RIGHT   - / + 5 min      SPACE   Start / stop      Q   Close"),
            Foam, true);
    else
        P.Text(55, 550, 22, TEXT("HABITAT   07      /      LOCAL  TIME      /      OFFLINE"), Grey);
}

void AHabitatPawn::DrawOverlay(const FKestrelPanel& Surface, float W, float H) const
{
    const float S = FMath::Min(W / 1440.f, H / 810.f);
    if (S <= 0)
        return;
    FKestrelPanel P = Surface.At((W - 1440 * S) * .5f, (H - 810 * S) * .5f);
    P.S = S;
    const auto& Room = Cabin;
    if (Room.State == Mode::Terminal)
    {
        Surface.Block(0, 0, W, H, FLinearColor(0, 0, 0, .55f));
    }
    const FString Status = DisplayStatus();
    if (!Status.IsEmpty())
    {
        P.Block(285, 14, 870, 46, Ink);
        P.Text(720, 24, 22, FString::Printf(TEXT("%dx%d     /     "), FMath::RoundToInt(W), FMath::RoundToInt(H)) + Status,
               Mint, true);
    }
    if (Room.State == Mode::Terminal)
    {
        Dashboard(P.At(80, 99));
        return;
    }
    if (bConfirmExit)
    {
        P.Block(411, 347, 618, 116, Ink);
        P.Text(720, 365, 27, TEXT("END SESSION?"), Foam, true);
        P.Text(720, 409, 21, TEXT("ENTER   Quit       Q   Return"), Mint, true);
        return;
    }
    if (!bShowHints || bZoom)
        return;
    FString Hint(TEXT("WASD  Walk    RMB  Zoom    V  Quality    P  Stats    TAB  Hints    Q  Exit"));
    if (Room.State == Mode::Orbit)
        Hint = TEXT("OBSERVATORY      RMB   Zoom      E   Return      TAB   Hide hints");
    else if (Room.State == Mode::Bench)
        Hint = TEXT("E   Observe      F   Stand      RMB   Zoom      TAB   Hide hints");
    else if (Room.State == Mode::Chair)
        Hint = TEXT("E   Work terminal      F   Stand      TAB   Hide hints");
    else if (Room.AtDesk())
        Hint = TEXT("E   Work terminal      F   Sit at desk      TAB   Hide hints");
    else if (Room.AtWindow())
        Hint = TEXT("E   Observe Earth      F   Sit on bench      RMB   Zoom      TAB   Hide hints");
    P.Block(210, 724, 1020, 54, FLinearColor(.003f, .011f, .017f, .84f));
    P.Text(720, 737, 24, Hint, Foam, true);
    if (Timer.Remaining > 0)
    {
        P.Block(60, 45, 220, 50, Ink);
        P.Text(76, 57, 23, FString(TEXT("FOCUS   ")) + Countdown(Timer.Remaining), Mint);
    }
    if (bWriteFailed)
        P.Text(720, 65, 22, TEXT("Local save failed"), Amber, true);
}

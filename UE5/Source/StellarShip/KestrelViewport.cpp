#include "KestrelViewport.h"
#include "Habitat.h"
#include "CanvasTypes.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "RHI.h"
#include "RHICommandList.h"
#include "RHIResources.h"
#include "RenderingThread.h"
#include "UnrealClient.h"

// Only Ready and Failed cross the thread boundary. The copy stays on the
// GPU. A stale capture can never authorize a later pose (ticket comparison).
struct FKestrelSurface
{
    FTextureRHIRef Color;
    TAtomic<uint32> Ready{0};
    TAtomic<bool> Failed{false};
};

void UKestrelViewport::Draw(FViewport* InViewport, FCanvas* SceneCanvas)
{
    APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
    AHabitatPawn* Ship = PC ? Cast<AHabitatPawn>(PC->GetPawn()) : nullptr;
    bReusing = false;
    if (!Ship || !InViewport || Ship != LastPawn.Get())
    {
        LastPawn = Ship;
        Policy = {};
        Surface.Reset();
        Super::Draw(InViewport, SceneCanvas);
        return;
    }
    if (!Surface)
        Surface = MakeShared<FKestrelSurface, ESPMode::ThreadSafe>();
    const FIntPoint Size = InViewport->GetSizeXY();
    const bool Allowed = Ship->CanCache() && !bDisableWorldRendering && !Surface->Failed.Load();
    const auto Action = Policy.Step(Allowed, GetWorld()->GetDeltaSeconds(), Size.X, Size.Y,
                                    Ship->SceneRevision, Surface->Ready.Load());
    bReusing = Action == Kestrel::Draw::Reuse;
    const bool WasDisabled = bDisableWorldRendering;
    if (bReusing)
        bDisableWorldRendering = true;
    // Keep engine frame bookkeeping. Slate overlays are composited later.
    Super::Draw(InViewport, SceneCanvas);
    bDisableWorldRendering = WasDisabled;
    if (Action == Kestrel::Draw::Live)
        return;

    // Flush outstanding canvas clears before restoring the saved color.
    if (SceneCanvas)
        SceneCanvas->Flush_GameThread();
    const auto State = Surface;
    const uint32 Ticket = Policy.Ticket;
    // FViewport owns the target until the queued frame is finished. Do not
    // retain a swap-chain buffer across frames or resize events.
    ENQUEUE_RENDER_COMMAND(KestrelFrameCopy)(
        [State, InViewport, Ticket, Action, Size](FRHICommandListImmediate& Cmd)
        {
            const FTextureRHIRef Target = InViewport->GetRenderTargetTexture();
            const bool Capture = Action == Kestrel::Draw::Capture;
            if (!Target || Target->GetSizeXY() != Size || Target->GetNumSamples() != 1 ||
                (Target->GetFormat() != PF_B8G8R8A8 && Target->GetFormat() != PF_R8G8B8A8 &&
                 Target->GetFormat() != PF_A2B10G10R10))
            {
                State->Failed.Store(true);
                UE_LOG(LogTemp, Warning, TEXT("Kestrel: unsupported surface, using live rendering"));
                return;
            }
            auto& Color = State->Color;
            const bool Match = Color && Color->GetSizeXY() == Size && Color->GetFormat() == Target->GetFormat();
            if (Capture && !Match)
            {
                auto Desc = FRHITextureCreateDesc::Create2D(TEXT("KestrelStill"), Size, Target->GetFormat());
                Desc.SetFlags(ETextureCreateFlags::ShaderResource);
                Desc.SetInitialState(ERHIAccess::CopyDest);
                Color = RHICreateTexture(Desc);
            }
            if (!Color || (!Capture && (!Match || State->Ready.Load() != Ticket)))
            {
                State->Failed.Store(true);
                return;
            }
            const auto Access = Capture ? ERHIAccess::CopySrc : ERHIAccess::CopyDest;
            Cmd.Transition(FRHITransitionInfo(Target.GetReference(), ERHIAccess::Unknown, Access));
            if (Capture)
            {
                if (Match)
                    Cmd.Transition(FRHITransitionInfo(Color.GetReference(), ERHIAccess::CopySrc, ERHIAccess::CopyDest));
                Cmd.CopyTexture(Target.GetReference(), Color.GetReference(), FRHICopyTextureInfo());
                Cmd.Transition(FRHITransitionInfo(Color.GetReference(), ERHIAccess::CopyDest, ERHIAccess::CopySrc));
                State->Ready.Store(Ticket);
            }
            else
                Cmd.CopyTexture(Color.GetReference(), Target.GetReference(), FRHICopyTextureInfo());
            Cmd.Transition(FRHITransitionInfo(Target.GetReference(), Access, ERHIAccess::RTV));
        });
}

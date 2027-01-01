// Shared with the isolated baseline harness. Do not read or write personal data.
if (bBenchmark)
{
    using Kestrel::Route;
    const int32 Phase = Route::Apply(Cabin, BenchFrame);
    Blend = 0;
    bZoom = false;
    if (BenchFrame == Route::Warm)
        PC->ConsoleCommand(TEXT("csvprofile start"), false);
    if (BenchFrame == Route::End)
        PC->ConsoleCommand(TEXT("csvprofile stop"), false);
    if (BenchFrame >= Route::End + 180)
    {
        UKismetSystemLibrary::QuitGame(this, PC, EQuitPreference::Quit, false);
        return;
    }
    if (Phase && (BenchFrame - Route::Warm) % Route::Samples == 0)
    {
        UE_LOG(LogTemp, Display, TEXT("Kestrel benchmark phase %d"), Phase);
    }
#if CSV_PROFILER
    CSV_CUSTOM_STAT(Kestrel, Phase, Phase, ECsvCustomStatOp::Set);
    CSV_CUSTOM_STAT(Kestrel, FrameIndex, BenchFrame, ECsvCustomStatOp::Set);
    CSV_CUSTOM_STAT(Kestrel, Reuse, (bLastReuse ? 1 : 0), ECsvCustomStatOp::Set);
    CSV_CUSTOM_STAT(Kestrel, Vista, (bVista ? 1 : 0), ECsvCustomStatOp::Set);
    int32 BenchW = 0, BenchH = 0;
    PC->GetViewportSize(BenchW, BenchH);
    CSV_CUSTOM_STAT(Kestrel, Width, BenchW, ECsvCustomStatOp::Set);
    CSV_CUSTOM_STAT(Kestrel, Height, BenchH, ECsvCustomStatOp::Set);
    CSV_CUSTOM_STAT(Kestrel, ScalePct, (SceneScale() ? SceneScale()->GetFloat() : 0.f), ECsvCustomStatOp::Set);
    CSV_CUSTOM_STAT(Kestrel, Limit, GEngine->GetMaxFPS(), ECsvCustomStatOp::Set);
#endif
    ++BenchFrame;
}

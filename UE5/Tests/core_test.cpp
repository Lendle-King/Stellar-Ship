#include "../Source/StellarShip/CachePolicy.h"
#include "../Source/StellarShip/Route.h"
#include "../Source/StellarShip/DisplayPolicy.h"
#include "../Source/StellarShip/HabitatCore.h"
#include <cassert>
#include <iostream>
#include <random>

using namespace Kestrel;

int main()
{
    Cabin Pilot;
    assert(Walkable(Pilot.Foot));
    Pilot.Use(false);
    assert(Pilot.State == Mode::Walking && !Pilot.AtDesk());
    Pilot.Move(1, 0, 141);
    assert(Pilot.AtDesk());
    const auto Start = Pilot.Foot;
    Pilot.Use(true);
    assert(Pilot.State == Mode::Chair && Pilot.Eye().Z == 121);
    Pilot.Move(1, 1, 500);
    Pilot.Use(false);
    assert(Pilot.State == Mode::Terminal);
    Pilot.Return();
    assert(Pilot.State == Mode::Chair);
    Pilot.Use(true);
    assert(Pilot.State == Mode::Walking && Pilot.Foot.X == Start.X && Pilot.Foot.Y == Start.Y);
    Pilot.Use(false);
    assert(Pilot.State == Mode::Terminal);
    Pilot.Return();
    assert(Pilot.State == Mode::Walking);
    Pilot.Move(0, 1, 400);
    assert(Pilot.Foot.Y <= 8 && Pilot.Foot.Y >= 5);
    Pilot.Move(1, 0, 600);
    assert(Pilot.Foot.X > 179 && Pilot.Foot.X <= 182 && Pilot.AtWindow());
    Pilot.Use(true);
    assert(Pilot.State == Mode::Bench);
    Pilot.Use(false);
    Pilot.Look(-148, 97);
    assert(Pilot.State == Mode::Orbit && Pilot.Heading == -74 && Pilot.Elevation == 59);
    Pilot.Return();
    assert(Pilot.State == Mode::Bench);
    Pilot.Return();
    assert(Pilot.State == Mode::Walking && Pilot.Heading == 0);
    Pilot.Use(false);
    assert(Pilot.State == Mode::Orbit);
    Pilot.Return();
    assert(Pilot.State == Mode::Walking);
    Pilot.Move(-1, 0, 880);
    assert(Pilot.Foot.X < -307 && Pilot.Foot.X >= -310);
    std::mt19937 Gen(701);
    for (int I = 0; I < 15000; ++I)
    {
        Pilot.Look(Gen() % 360, 0);
        Pilot.Move(1, 1, Gen() % 350);
        assert(Walkable(Pilot.Foot));
    }
    int D = 20000, M[5] = {}, H[14] = {};
    Adjust(M, H, 0, 55);
    Adjust(M, H, 1, 1500);
    Adjust(M, H, 4, -5);
    assert(M[0] == 55 && M[1] == 1440 && M[4] == 0 && H[13] == 55);
    assert(Rollover(20003, D, M, H));
    assert(H[10] == 55 && H[13] == 0 && M[1] == 0 && D == 20003);
    assert(!Rollover(20003, D, M, H) && !Rollover(20002, D, M, H));
    assert(Rollover(20100, D, M, H) && H[10] == 0);
    Focus Watch;
    Watch.Toggle();
    assert(Watch.Tick(59) == 0 && Watch.Tick(1) == 1 && Watch.Tick(120) == 2);
    Watch.Toggle();
    assert(Watch.Tick(180) == 0);
    Watch.Toggle();
    assert(Watch.Tick(1750) == 25 && Watch.Remaining == 0 && Watch.Tick(100) == 0);
    // Non-temporal display policy is independent of the simulation clock.
    constexpr auto Balanced = Profile::Balanced;
    constexpr auto Eco = Profile::Eco;
    constexpr auto Native = Profile::Native;
    assert(NextProfile(Balanced) == Eco && NextProfile(Eco) == Native && NextProfile(Native) == Balanced);
    assert(ScenePercent(Balanced, 1920, 1080, false) == 100);
    assert(ScenePercent(Balanced, 2560, 1440, false) == 100);
    assert(ScenePercent(Balanced, 3840, 2160, false) == 67);
    assert(ScenePercent(Balanced, 3440, 1440, false) == 86);
    assert(ScenePercent(Eco, 1920, 1080, false) == 85);
    assert(ScenePercent(Eco, 2560, 1440, false) == 75);
    assert(ScenePercent(Eco, 3840, 2160, false) == 50);
    assert(ScenePercent(Native, 3840, 2160, false) == 100);
    assert(ScenePercent(Native, 3840, 2160, true) == 100);
    assert(ScenePercent(Balanced, 1920, 1080, true) == 50);
    assert(ScenePercent(Eco, 0, 0, false) == 100);
    assert(FontPoints(22 * 1080.f / 810) == 19);
    assert(FontPoints(22 * 2160.f / 810) == 38);
    assert(FontPoints(12) == 10);
    assert(FrameLimit(60, 30, 0) == 30);
    assert(FrameLimit(60, 30, 20) == 20);
    assert(FrameLimit(60, -1, 0) == 15);
    assert(FrameLimit(8, 60, 0) == 8);
    Pacing Rate;
    assert(Rate.Step(Balanced, 1.49, true, false, false) == 45);
    assert(Rate.Step(Balanced, .02, true, false, false) == 18);
    assert(Rate.Step(Balanced, .05, true, true, false) == 45);
    assert(Rate.Step(Eco, .02, true, true, false) == 30);
    assert(Rate.Step(Eco, 2, true, false, false) == 12);
    assert(Rate.Step(Native, 2, true, false, false) == 60);
    assert(Rate.Step(Native, .03, true, true, false) == 60);
    assert(Rate.Step(Balanced, .1, true, false, true) == 15);
    assert(Rate.Step(Balanced, .1, false, true, true) == 8);
    assert(Rate.Step(Balanced, .125, true, false, false) == 45);
    assert(Rate.Step(Native, 10, true, false, true) == 60);
    assert(Rate.Step(Native, 10, false, false, true) == 8);
    CachePolicy Cache;
    auto Step = [&](bool Allowed, unsigned Ready, unsigned Revision = 1, int Width = 1920) {
        return Cache.Step(Allowed, .2, Width, 1080, Revision, Ready);
    };
    assert(Step(true,0)==Draw::Live && Step(true,0)==Draw::Live);
    assert(Step(true,0)==Draw::Capture && Step(true,0)==Draw::Live);
    assert(Step(true,1)==Draw::Reuse && Step(false,1)==Draw::Live);
    assert(Step(true,1)==Draw::Live && Step(true,1)==Draw::Capture);
    assert(Step(true,1)==Draw::Live && Step(true,2)==Draw::Reuse);
    assert(Step(true,2,2)==Draw::Live && Step(true,2,2)==Draw::Live);
    assert(Step(true,2,2)==Draw::Capture && Step(true,3,2)==Draw::Reuse);
    assert(Step(true,3,2,2560)==Draw::Live && Step(true,3,2,0)==Draw::Live);
    assert(Vista(false,true,2,2,72,1920,1080));
    assert(Vista(true,true,-3,2,72,1440,1080));
    assert(!Vista(false,true,3,2,72,1920,1080));
    assert(!Vista(true,true,6,1,72,1920,1080));
    assert(!Vista(true,false,0,0,72,1920,1080));
    assert(!Vista(true,true,0,0,73,1920,1080));
    assert(!Vista(true,true,0,0,72,1080,1920));
    int Phases[7]{};
    for (int Frame=0; Frame<Route::End; ++Frame)
    {
        const int Phase = Route::Apply(Pilot,Frame);
        ++Phases[Phase];
        assert(Walkable(Pilot.Foot));
        if (Phase>=5)
            assert(Vista(false,true,Pilot.Heading,Pilot.Elevation,72,1920,1080));
    }
    for (int I=1; I<=6; ++I) assert(Phases[I]==Route::Samples);
    Focus Background;
    Background.Toggle();
    int Minutes = 0;
    for (int Frame = 0; Frame < 8 * 1500; ++Frame)
        Minutes += Background.Tick(1.0 / Rate.Step(Eco, .125, false, false, false));
    assert(Minutes == 25 && Background.Remaining == 0);
    std::cout << "PASS: cache, vista, route, display policy, desk, bench, orbit, terminal, movement, 15000 sweeps, timer, history\n";
}

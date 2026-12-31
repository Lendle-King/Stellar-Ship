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
    std::cout << "PASS: desk, bench, orbit, terminal, movement, 15000 sweeps, timer, history\n";
}

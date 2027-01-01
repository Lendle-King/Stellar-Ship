#pragma once
#include "HabitatCore.h"

namespace Kestrel
{
// Frame-indexed path: the same poses even when one GPU misses the cap.
struct Route
{
    static constexpr int Warm = 300;
    static constexpr int Samples = 360;
    static constexpr int End = Warm + 6 * Samples;
    static int Apply(Cabin& Room, int Frame)
    {
        Room = Cabin{};
        if (Frame < Warm || Frame >= End)
            return 0;
        const int Phase = (Frame-Warm)/Samples + 1;
        const double A = (Frame-Warm)%Samples * 6.283185307179586 / Samples;
        switch (Phase)
        {
        case 1:
            Room.Foot.X = -80 - 208 * std::cos(A);
            Room.Heading = 50 * std::sin(A);
            break;
        case 3:
        case 4:
            Room.State = Phase == 3 ? Mode::Chair : Mode::Terminal;
            Room.Heading = 37;
            Room.Elevation = 0;
            break;
        case 5:
        case 6:
            Room.State = Mode::Orbit;
            Room.Heading = Phase == 5 ? 2.4 * std::sin(A) : 0;
            Room.Elevation = 1;
            break;
        default:
            break;
        }
        return Phase;
    }
};
}

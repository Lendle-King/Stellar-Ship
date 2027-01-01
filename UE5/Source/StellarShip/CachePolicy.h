#pragma once
#include <cmath>
#include <cstdint>

namespace Kestrel
{
// The precomputed eye and frustum in Tools/optimize.py include 6 degrees
// of combined angular freedom. Use a tighter runtime bound and hysteresis.
inline bool Vista(bool Active, bool AtEye, double Yaw, double Pitch, double Fov, int W, int H)
{
    return AtEye && H > 0 && W >= H * (4.0 / 3.0) && Fov <= 72.01 &&
           std::abs(Yaw) + std::abs(Pitch) <= (Active ? 5.9 : 4.5);
}

enum class Draw { Live, Capture, Reuse };
struct CachePolicy
{
    uint32_t Ticket = 0;
    bool Pending = false;
    double Stable = 0;
    int Width = 0, Height = 0;
    uint32_t Revision = 0;

    Draw Step(bool CanReuse, double Delta, int W, int H, uint32_t Version, uint32_t Ready)
    {
        if (!CanReuse || W <= 0 || H <= 0 || W != Width || H != Height || Version != Revision)
        {
            Width = W;
            Height = H;
            Revision = Version;
            Stable = 0;
            Pending = false;
            return Draw::Live;
        }
        Stable += Delta;
        if (Pending)
            return Ready == Ticket ? Draw::Reuse : Draw::Live;
        if (Stable < .35)
            return Draw::Live;
        if (++Ticket == 0)
            ++Ticket;
        Pending = true;
        return Draw::Capture;
    }
};
} // namespace Kestrel

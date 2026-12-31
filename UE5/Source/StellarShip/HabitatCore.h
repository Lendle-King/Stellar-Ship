#pragma once

#include <algorithm>
#include <cmath>

// All coordinates in centimetres. X faces the window, +Y is starboard.
// A flat, single-storey walkable area avoids complex collision on 1700 props.
namespace Kestrel
{
struct Point
{
    double X, Y;
};
struct Pose
{
    double X, Y, Z, Yaw, Pitch;
};
enum class Mode
{
    Walking,
    Chair,
    Bench,
    Orbit,
    Terminal
};

inline bool Walkable(Point P)
{
    if (P.X < -310 || P.X > 182 || std::abs(P.Y) > 184)
        return false;
    if (P.X > -228 && P.X < 124 && P.Y < -83)
        return false; // berth
    if (P.X > -254 && P.X < 67 && P.Y > 68)
        return false; // console
    if (P.X > -230 && P.X < -112 && P.Y > 8)
        return false; // chair
    if (P.X > 2 && P.X < 139 && std::abs(P.Y) > 82)
        return false;
    if (P.X >= 120 && std::abs(P.Y) > 170)
        return false;
    return true;
}

inline double Wrap(double Degrees)
{
    return Degrees - 360.0 * std::floor((Degrees + 180.0) / 360.0);
}

struct Cabin
{
    Point Foot{-294, 0};
    Mode State = Mode::Walking;
    Mode BackTo = Mode::Walking;
    double Heading = 0, Elevation = -5;
    double StandingYaw = 0, StandingPitch = 0;
    int Row = 0;
    bool Seated() const
    {
        return State == Mode::Chair || State == Mode::Bench;
    }
    bool AtDesk() const
    {
        return Foot.X >= -237 && Foot.X <= 1 && Foot.Y >= -46;
    }
    bool AtWindow() const
    {
        return Foot.X >= 110 && std::abs(Foot.Y) <= 119;
    }

    void Move(double Forward, double Right, double Travel)
    {
        if (State != Mode::Walking)
            return;
        const double Scale = Travel / std::max(1.0, std::hypot(Forward, Right));
        const double R = Heading * 0.017453292519943295;
        const int Steps = std::max(1, static_cast<int>(std::ceil(Travel / 3.0)));
        const double Dx = (std::cos(R) * Forward - std::sin(R) * Right) * Scale / Steps;
        const double Dy = (std::sin(R) * Forward + std::cos(R) * Right) * Scale / Steps;
        for (int I = 0; I < Steps; ++I)
        {
            if (Walkable({Foot.X + Dx, Foot.Y}))
                Foot.X += Dx;
            if (Walkable({Foot.X, Foot.Y + Dy}))
                Foot.Y += Dy;
        }
    }
    void Look(double H, double V)
    {
        if (State == Mode::Terminal)
            return;
        Heading = Wrap(Heading + H);
        Elevation = std::clamp(Elevation + V, -78.0, 78.0);
        if (State == Mode::Orbit || State == Mode::Bench)
        {
            Heading = std::clamp(Heading, -74.0, 74.0);
            Elevation = std::clamp(Elevation, -49.0, 59.0);
        }
    }
    void Return()
    {
        if (State == Mode::Walking)
            return;
        if (State == Mode::Terminal || State == Mode::Orbit)
        {
            State = BackTo;
            if (Seated())
            {
                Heading = State == Mode::Chair ? 37 : 0;
                Elevation = 0;
                return;
            }
        }
        State = Mode::Walking;
        Heading = StandingYaw;
        Elevation = StandingPitch;
    }
    void Use(bool Sit)
    {
        if (State == Mode::Terminal || State == Mode::Orbit || (Seated() && Sit))
        {
            Return();
            return;
        }
        if (!AtDesk() && !AtWindow())
            return;
        BackTo = State;
        if (State == Mode::Walking)
        {
            StandingYaw = Heading;
            StandingPitch = Elevation;
        }
        if (AtDesk())
        {
            State = Sit ? Mode::Chair : Mode::Terminal;
            Heading = 37;
            Elevation = 0;
        }
        else
        {
            State = Sit ? Mode::Bench : Mode::Orbit;
            Heading = 0;
            Elevation = 2;
        }
    }
    Pose Eye() const
    {
        switch (State)
        {
        case Mode::Terminal:
        case Mode::Chair:
            return {-162, 76, 121, Heading, Elevation};
        case Mode::Orbit:
            return {238, 0, 142, Heading, Elevation};
        case Mode::Bench:
            return {226, 0, 119, Heading, Elevation};
        default:
            return {Foot.X, Foot.Y, 151, Heading, Elevation};
        }
    }
};

// Index 13 is today. Delta is measured in local calendar days, not 24h periods.
inline bool Rollover(int Today, int& Last, int* Minutes, int* History)
{
    if (Today <= Last)
        return false;
    const int Shift = std::min(14, Today - Last);
    for (int I = 0; I < 14; ++I)
        History[I] = I + Shift < 14 ? History[I + Shift] : 0;
    std::fill_n(Minutes, 5, 0);
    Last = Today;
    return true;
}

inline void Adjust(int* Minutes, int* History, int Row, int Delta)
{
    if (Row < 0 || Row >= 5)
        return;
    Minutes[Row] = std::clamp(Minutes[Row] + Delta, 0, 1440);
    History[13] = Minutes[0];
}

struct Focus
{
    double Remaining = 0;
    int Credited = 0;
    void Toggle()
    {
        Remaining = Remaining > 0 ? 0 : 1500;
        Credited = 0;
    }
    int Tick(double Elapsed)
    {
        if (Remaining <= 0)
            return 0;
        Remaining = std::max(0.0, Remaining - Elapsed);
        const int Done = static_cast<int>((1500 - Remaining) / 60);
        const int Added = Done - Credited;
        Credited = Done;
        return Added;
    }
};
} // namespace Kestrel

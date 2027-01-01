#pragma once

#include <algorithm>
#include <cmath>

namespace Kestrel
{
enum class Profile { Balanced, Eco, Native };

inline Profile NextProfile(Profile Current)
{
    return Current == Profile::Balanced ? Profile::Eco :
           Current == Profile::Eco ? Profile::Native : Profile::Balanced;
}

// All sizes refer to the output viewport. Only the 3D view is undersampled.
inline int ScenePercent(Profile Quality, int Width, int Height, bool Terminal)
{
    if (Width <= 0 || Height <= 0 || Quality == Profile::Native)
        return 100;
    // Behind the opaque dashboard only a dim strip of cabin remains visible.
    if (Terminal)
        return 50;
    const bool Eco = Quality == Profile::Eco;
    const double Budget = Eco ? 1920.0 * 1080 : 2560.0 * 1440;
    const double Ratio = std::sqrt(Budget / (static_cast<double>(Width) * Height));
    return std::clamp(static_cast<int>(std::round(100 * Ratio)), 50, Eco ? 85 : 100);
}

inline float FrameLimit(int Target, int UserLimit, float ExistingLimit)
{
    const float Requested = static_cast<float>(std::min(Target, std::clamp(UserLimit, 15, 60)));
    return ExistingLimit > 0 ? std::min(ExistingLimit, Requested) : Requested;
}

struct Pacing
{
    double IdleTime = 0;

    int Step(Profile Quality, double Elapsed, bool Foreground, bool CameraMoving, bool Terminal)
    {
        IdleTime = CameraMoving || !Foreground ? 0.0 : IdleTime + Elapsed;
        if (!Foreground)
            return 8;
        if (Quality == Profile::Native)
            return 60;
        if (Terminal)
            return 15;
        const bool Idle = IdleTime >= 1.5;
        switch (Quality)
        {
        case Profile::Eco:    return Idle ? 12 : 30;
        default:              return Idle ? 18 : 45;
        }
    }
};

// UE's Slate font size is in points. Leave room for the line's ascent/descent.
// Integer sizes keep the glyph atlas small and avoid rescaling a bitmap font.
inline int FontPoints(float LinePixels)
{
    return std::max(10, static_cast<int>(std::round(LinePixels * 0.65f)));
}
} // namespace Kestrel

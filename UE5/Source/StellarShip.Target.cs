using UnrealBuildTool;

public class StellarShipTarget : TargetRules
{
    public StellarShipTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.V5;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_6;
        ExtraModuleNames.Add("StellarShip");
    }
}

using UnrealBuildTool;

public class StellarShipEditorTarget : TargetRules
{
    public StellarShipEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.V5;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_6;
        ExtraModuleNames.Add("StellarShip");
    }
}

#include "CurtainWallClassCommands.hpp"
#include "OnExit.hpp"

namespace {
constexpr UInt64 ClassMask = APIMemoMask_CWallPanelClasses;

GSErrCode ReadWall (const GS::UniString& guid, API_Element& element, API_ElementMemo& memo)
{
    element.header.guid = APIGuidFromString (guid.ToCStr ().Get ());
    if (element.header.guid == APINULLGuid)
        return APIERR_BADID;
    const GSErrCode error = ACAPI_Element_Get (&element);
    if (error != NoError)
        return error;
    if (element.header.type != API_ElemType (API_CurtainWallID) ||
        element.header.hotlinkGuid != APINULLGuid)
        return APIERR_BADID;
    return ACAPI_Element_GetMemo (element.header.guid, &memo, ClassMask);
}

bool SameMaterials (const API_CWPanelType& first, const API_CWPanelType& second)
{
    const auto sameOverride = [] (const auto& a, const auto& b) {
        return a.hasValue == b.hasValue && (!a.hasValue || a.value == b.value);
    };
    return first.buildingMaterial == second.buildingMaterial &&
           sameOverride (first.outerSurfaceMaterial, second.outerSurfaceMaterial) &&
           sameOverride (first.innerSurfaceMaterial, second.innerSurfaceMaterial) &&
           sameOverride (first.cutSurfaceMaterial, second.cutSurfaceMaterial);
}
}

GS::String CopyCurtainWallPanelClassMaterialsCommand::GetName () const
{
    return "CopyCurtainWallPanelClassMaterials";
}

GS::Optional<GS::UniString> CopyCurtainWallPanelClassMaterialsCommand::GetInputParametersSchema () const
{
    return R"({
        "type":"object",
        "properties":{
            "targetGuid":{"type":"string"},
            "sourceGuid":{"type":"string"},
            "targetClass":{"type":"integer","minimum":1},
            "sourceClass":{"type":"integer","minimum":1}
        },
        "required":["targetGuid","sourceGuid","targetClass","sourceClass"],
        "additionalProperties":false
    })";
}

GS::ObjectState CopyCurtainWallPanelClassMaterialsCommand::Execute (
    const GS::ObjectState& parameters, GS::ProcessControl&) const
{
    GS::UniString targetGuid, sourceGuid;
    Int32 targetClass = 0, sourceClass = 0;
    parameters.Get ("targetGuid", targetGuid);
    parameters.Get ("sourceGuid", sourceGuid);
    parameters.Get ("targetClass", targetClass);
    parameters.Get ("sourceClass", sourceClass);

    API_Element target {}, source {};
    API_ElementMemo targetMemo {}, sourceMemo {};
    const GS::OnExit cleanup ([&] {
        ACAPI_DisposeElemMemoHdls (&targetMemo);
        ACAPI_DisposeElemMemoHdls (&sourceMemo);
    });
    if (ReadWall (targetGuid, target, targetMemo) != NoError ||
        ReadWall (sourceGuid, source, sourceMemo) != NoError ||
        target.header.guid == source.header.guid)
        return CreateErrorResponse (APIERR_BADID, "Use two distinct local curtain walls.");
    if (!ACAPI_Element_Filter (target.header.guid, APIFilt_IsEditable))
        return CreateErrorResponse (APIERR_BADPARS, "Target curtain wall is not editable.");
    if (targetClass < 1 || sourceClass < 1 ||
        static_cast<UInt32> (targetClass) > target.curtainWall.nPanelDefaults ||
        static_cast<UInt32> (sourceClass) > source.curtainWall.nPanelDefaults ||
        targetMemo.cWallPanelDefaults == nullptr || sourceMemo.cWallPanelDefaults == nullptr)
        return CreateErrorResponse (APIERR_BADPARS, "Panel class is outside the wall's class table.");

    const auto& donor = sourceMemo.cWallPanelDefaults[sourceClass - 1];
    auto& recipient = targetMemo.cWallPanelDefaults[targetClass - 1];
    recipient.buildingMaterial = donor.buildingMaterial;
    recipient.outerSurfaceMaterial = donor.outerSurfaceMaterial;
    recipient.innerSurfaceMaterial = donor.innerSurfaceMaterial;
    recipient.cutSurfaceMaterial = donor.cutSurfaceMaterial;

    const GSErrCode error = ACAPI_CallUndoableCommand ("Copy Curtain Wall Panel Class Materials", [&] () -> GSErrCode {
        API_Element mask {};
        ACAPI_ELEMENT_MASK_CLEAR (mask);
        const GSErrCode change = ACAPI_Element_Change (&target, &mask, &targetMemo, ClassMask, true);
        if (change != NoError)
            return change;
        API_Element reread {};
        API_ElementMemo rereadMemo {};
        const GS::OnExit release ([&] { ACAPI_DisposeElemMemoHdls (&rereadMemo); });
        if (ReadWall (targetGuid, reread, rereadMemo) != NoError ||
            rereadMemo.cWallPanelDefaults == nullptr ||
            reread.curtainWall.nPanelDefaults != target.curtainWall.nPanelDefaults)
            return APIERR_BADID;
        for (UInt32 i = 0; i < reread.curtainWall.nPanelDefaults; ++i) {
            if (!SameMaterials (targetMemo.cWallPanelDefaults[i], rereadMemo.cWallPanelDefaults[i]))
                return APIERR_BADPARS;
        }
        return NoError;
    });
    if (error != NoError)
        return CreateErrorResponse (error, "Curtain wall class material change failed verification.");
    return GS::ObjectState ("verified", true);
}

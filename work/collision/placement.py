"""Verify building-placement symbols and fields in this DevKit on disk, with no process attachment."""

import sys, pathlib, struct

sys.dont_write_bytecode = True
here = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent / "order"), str(here.parent / "native" / "deps")]
from read import (
    proc,
    check,
    dll,
    c,
    p,
    s,
    b,
    q,
    h,
    base,
    info,
    sym,
    typeid,
    name,
    prop,
    fields,
)
import pefile, capstone

pe = pefile.PE(str(dll), fast_load=True)
cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)


def byname(nm):
    buf, obj = info()
    check(proc("SymFromName", b, p, s, p)(h, nm.encode(), buf))
    return obj.address - base, obj.size


def direct_calls(nm, labels):
    start, size = byname(nm)
    for i in cs.disasm(pe.get_data(start, size), start):
        if i.mnemonic == "call" and i.op_str.startswith("0x"):
            label = (sym(int(i.op_str, 16)) or ["?"])[0]
            if label.split("::")[-1] in labels:
                print(f"{nm} +{i.address - start:#x} -> {label}")


def parameter_names(cls, fn):
    target = cls + "::" + fn
    for f in fields(typeid(cls)):
        if name(f) == target:
            values = {
                name(obj): prop(obj, 10)
                for obj in fields(f)
                if name(obj) and prop(obj, 10) is not None
            }
            first = values["this"]
            print(target, [k for k, v in values.items() if v >= first])
            return


def properties(cls, desired):
    for f in fields(typeid(cls)):
        label = name(f)
        if label in desired:
            print(cls, hex(prop(f, 10)), prop(f, 14), label)


try:
    vt, _ = byname("APrimalStructure::\x60vftable'")
    start, _ = byname("APrimalStructureTemplate::CanBuildTemplateEntry")
    op = next(cs.disasm(pe.get_data(start + 0xA62, 16), start + 0xA62))
    assert op.mnemonic == "call" and op.op_str == "qword ptr [r10 + 0x13c0]"
    addr = (
        struct.unpack("<Q", pe.get_data(vt + 0x13C0, 8))[0]
        - pe.OPTIONAL_HEADER.ImageBase
    )
    assert addr == byname("APrimalStructure::IsAllowedToBuild")[0]
    print(
        "CanBuildTemplateEntry +0xa62",
        op.mnemonic,
        op.op_str,
        hex(vt),
        hex(addr),
        sym(addr)[0],
    )
    parameter_names("APrimalStructureTemplate", "CanBuildTemplateEntry")
    parameter_names("APrimalStructure", "IsAllowedToBuild")
    direct_calls("APrimalStructureTemplate::TryBuildEntry", {"CanBuildTemplateEntry"})
    direct_calls(
        "APrimalStructure::IsAllowedToBuild",
        {
            "CheckNotEncroaching",
            "AdjustPlacementOnCollision",
            "BPIsAllowedToBuildEx",
            "BPIsAllowedToBuild",
            "SetSnapPreviewOverride",
        },
    )
    direct_calls("APrimalStructure::CheckNotEncroaching", {"IsValidEncroachment"})
    properties(
        "FPlacementData",
        {
            "bDisableEncroachmentCheck",
            "bSnapped",
            "TemplateStructure",
            "TemplateIndex",
            "FloorHitActor",
            "ParentStructure",
            "ForcePlacedOnFloorParentStructure",
            "AttachToPawn",
            "ReplacesStructure",
            "PlacingAlignmentMode",
        },
    )
    properties(
        "APrimalStructure",
        {
            "PlacementEncroachmentCheckOffset",
            "PlacementEncroachmentBoxExtent",
            "PlacementTraceScale",
        },
    )
    properties(
        "FPrimalStructureSparseClassData",
        {
            "bUsePlacementCollisionCheck",
            "bAdjustPlacementIfCollide",
            "bDontCheckSnapsForObstruction",
            "EncroachmentCheckIgnoreStructureTypeTags",
            "bUseMeshOverlapInsteadOfEncroachmentPoints",
            "bTraceThruEncroachmentPoints",
        },
    )
    properties(
        "FPrimalStructureSnapPoint",
        {
            "bSnapToUseAlternatePlacemenTraceScale",
            "bIgnoreParentEncroachmentCheck",
            "bAttachToDisableEncroachmentCheck",
        },
    )
    properties("AShooterGameState", {"bDisableStructurePlacementCollision"})
finally:
    proc("SymCleanup", b, p)(h)

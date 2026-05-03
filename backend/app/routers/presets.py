from fastapi import APIRouter, HTTPException

from app.presets import find_preset, list_presets
from app.schemas import PresetSaveRequest, PresetSummary

router = APIRouter(prefix="/api/presets", tags=["presets"])

# Spec 10.3: user-saved presets. Kept in memory until a `presets` table exists.
_USER_PRESETS: dict[str, PresetSummary] = {}


@router.get("", response_model=list[PresetSummary])
def get_presets() -> list[PresetSummary]:
    return list_presets() + list(_USER_PRESETS.values())


@router.post("", response_model=PresetSummary)
def save_preset(req: PresetSaveRequest) -> PresetSummary:
    if find_preset(req.key) is not None:
        raise HTTPException(status_code=400, detail=f"key '{req.key}' is built-in")
    summary = PresetSummary(
        key=req.key, name=req.name, description=req.description, config=req.config
    )
    _USER_PRESETS[req.key] = summary
    return summary

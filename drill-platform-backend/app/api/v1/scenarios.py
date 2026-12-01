from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import LibComponent, LibEnvTemplate, LibScenario, SysUser
from app.schemas.dto import ComponentOut, EnvTemplateOut, ScenarioCreate, ScenarioOut

router = APIRouter(prefix="/scenarios", tags=["演练场景与组件库"])


@router.get("", response_model=list[ScenarioOut])
def list_scenarios(
    category: str | None = None,
    industry: str | None = None,
    keyword: str | None = None,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    items = db.query(LibScenario).order_by(LibScenario.id).all()
    result = []
    for item in items:
        if category and item.category != category:
            continue
        if industry and industry not in (item.industry_tags or []):
            continue
        if keyword and keyword.lower() not in f"{item.code} {item.title} {item.description}".lower():
            continue
        result.append(ScenarioOut.model_validate(item))
    return result


@router.get("/components", response_model=list[ComponentOut])
def list_components(
    comp_type: str | None = None,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    q = db.query(LibComponent)
    if comp_type:
        q = q.filter(LibComponent.comp_type == comp_type)
    return [ComponentOut.model_validate(c) for c in q.order_by(LibComponent.id).all()]


@router.get("/templates", response_model=list[EnvTemplateOut])
def list_env_templates(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    return [EnvTemplateOut.model_validate(t) for t in db.query(LibEnvTemplate).order_by(LibEnvTemplate.id).all()]


@router.get("/{scenario_id}", response_model=ScenarioOut)
def get_scenario(
    scenario_id: int,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    scn = db.query(LibScenario).filter(LibScenario.id == scenario_id).first()
    if not scn:
        raise HTTPException(status_code=404, detail="演练场景不存在")
    return ScenarioOut.model_validate(scn)


@router.post("", response_model=ScenarioOut)
def create_scenario(
    payload: ScenarioCreate,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    exists = db.query(LibScenario).filter(LibScenario.code == payload.code).first()
    if exists:
        raise HTTPException(status_code=400, detail=f"场景编码 {payload.code} 已存在")
    scn = LibScenario(**payload.model_dump())
    db.add(scn)
    db.commit()
    db.refresh(scn)
    return ScenarioOut.model_validate(scn)

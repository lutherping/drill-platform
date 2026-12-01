from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.entities import BizCustomer, DocSolution, DocVersion, LibScenario, LogSysAudit, SysUser
from app.schemas.dto import (
    SolutionCreate,
    SolutionDeriveRequest,
    SolutionOut,
    SolutionRenderRequest,
)
from app.services.doc_engine import doc_engine

router = APIRouter(prefix="/solutions", tags=["历史方案保护与智能派生"])


@router.get("", response_model=list[SolutionOut])
def list_solutions(
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    q = db.query(DocSolution)
    if status_filter:
        q = q.filter(DocSolution.status == status_filter)
    return [SolutionOut.model_validate(s) for s in q.order_by(DocSolution.id.desc()).all()]


@router.get("/template-variables")
def get_default_template_variables(_: SysUser = Depends(get_current_user)):
    tpl_path = doc_engine.ensure_default_templates()
    variables = doc_engine.extract_template_variables(tpl_path)
    return {"template_name": tpl_path.name, "variables": variables}


@router.post("", response_model=SolutionOut)
def create_solution(
    payload: SolutionCreate,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    sol = DocSolution(
        customer_id=payload.customer_id,
        scenario_id=payload.scenario_id,
        title=payload.title,
        summary=payload.summary,
        status="draft",
        is_locked=False,
        created_by=current_user.username,
    )
    db.add(sol)
    db.flush()

    scn = db.query(LibScenario).filter(LibScenario.id == payload.scenario_id).first() if payload.scenario_id else None
    cust = db.query(BizCustomer).filter(BizCustomer.id == payload.customer_id).first() if payload.customer_id else None

    merged_vars = {
        "customer_name": cust.name if cust else "目标演练单位",
        "industry": cust.industry if cust else "政企",
        "drill_date": datetime.now().strftime("%Y-%m-%d"),
        "scenario_title": scn.title if scn else payload.title,
        **payload.variables_json,
    }
    rendered = doc_engine.render_solution_doc(sol.id, "v1.0", merged_vars)
    ver = DocVersion(
        solution_id=sol.id,
        version_no="v1.0",
        variables_json=merged_vars,
        template_path=rendered["template_path"],
        docx_path=rendered["docx_path"],
        pdf_path=rendered["pdf_path"],
    )
    db.add(ver)
    db.commit()
    db.refresh(sol)
    return SolutionOut.model_validate(sol)


@router.post("/upload-archive", response_model=SolutionOut)
async def upload_historical_template(
    title: str = Form(...),
    summary: str = Form(""),
    scenario_id: int | None = Form(None),
    lock_immediately: bool = Form(True),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """上传历史标准 Word 方案归档入库，支持一键设为只读锁定母版"""
    if not file.filename or not file.filename.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="仅支持上传 .docx 格式的 Word 方案或 Jinja2 模板")

    doc_engine.ensure_default_templates()
    save_name = f"uploaded_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
    save_path = doc_engine.tpl_dir / save_name
    save_path.write_bytes(await file.read())

    extracted_vars = doc_engine.extract_template_variables(save_path)
    init_vars = {k: f"待填写_{k}" for k in extracted_vars}

    sol = DocSolution(
        scenario_id=scenario_id,
        title=title,
        summary=summary or f"历史上传方案（提取动态变量 {len(extracted_vars)} 项）",
        status="archived" if lock_immediately else "draft",
        is_locked=lock_immediately,
        created_by=current_user.username,
    )
    db.add(sol)
    db.flush()

    ver = DocVersion(
        solution_id=sol.id,
        version_no="v1.0-原始归档",
        variables_json=init_vars,
        template_path=str(save_path),
        docx_path=str(save_path),
        pdf_path="",
    )
    db.add(ver)
    db.commit()
    db.refresh(sol)
    return SolutionOut.model_validate(sol)


@router.post("/{solution_id}/archive", response_model=SolutionOut)
def archive_and_lock_solution(
    solution_id: int,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """不可变归档铁律：一旦归档即永久锁定只读，仅允许克隆派生新副本"""
    sol = db.query(DocSolution).filter(DocSolution.id == solution_id).first()
    if not sol:
        raise HTTPException(status_code=404, detail="方案不存在")
    sol.status = "archived"
    sol.is_locked = True
    db.add(
        LogSysAudit(
            user_id=current_user.id,
            username=current_user.username,
            module="Solutions",
            operation="归档锁定历史演练方案",
            detail_json={"solution_id": sol.id, "title": sol.title},
        )
    )
    db.commit()
    db.refresh(sol)
    return SolutionOut.model_validate(sol)


@router.post("/{solution_id}/derive", response_model=SolutionOut)
def derive_customer_solution(
    solution_id: int,
    payload: SolutionDeriveRequest,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """一键克隆派生：从已归档母版派生《v1.0-客户名副本》并渲染专属 Word/PDF"""
    parent = db.query(DocSolution).filter(DocSolution.id == solution_id).first()
    if not parent:
        raise HTTPException(status_code=404, detail="母版方案不存在")

    latest_ver = parent.versions[0] if parent.versions else None
    base_vars = dict(latest_ver.variables_json) if latest_ver and latest_ver.variables_json else {}
    tpl_path = latest_ver.template_path if latest_ver else ""

    version_no = payload.version_suffix or f"v1.0-{payload.customer_name}副本"
    merged_vars = {
        **base_vars,
        **payload.variables_json,
        "customer_name": payload.customer_name,
        "version_no": version_no,
    }

    derived_sol = DocSolution(
        customer_id=payload.customer_id,
        scenario_id=parent.scenario_id,
        title=f"《{payload.customer_name}》专属演练实施方案（派生自 #{parent.id}）",
        summary=f"基于历史母版《{parent.title}》智能派生生成",
        status="draft",
        is_locked=False,
        parent_id=parent.id,
        created_by=current_user.username,
    )
    db.add(derived_sol)
    db.flush()

    rendered = doc_engine.render_solution_doc(
        derived_sol.id,
        version_no=version_no,
        variables=merged_vars,
        template_path=tpl_path,
        export_pdf=True,
    )
    new_ver = DocVersion(
        solution_id=derived_sol.id,
        version_no=version_no,
        variables_json=merged_vars,
        template_path=rendered["template_path"],
        docx_path=rendered["docx_path"],
        pdf_path=rendered["pdf_path"],
    )
    db.add(new_ver)
    db.commit()
    db.refresh(derived_sol)
    return SolutionOut.model_validate(derived_sol)


@router.post("/{solution_id}/render", response_model=SolutionOut)
def render_new_version_for_draft(
    solution_id: int,
    payload: SolutionRenderRequest,
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    sol = db.query(DocSolution).filter(DocSolution.id == solution_id).first()
    if not sol:
        raise HTTPException(status_code=404, detail="方案不存在")
    if sol.is_locked:
        raise HTTPException(
            status_code=403,
            detail="不可变归档铁律保护：该历史方案已归档只读锁定，请点击“一键复用派生”生成新客户副本！",
        )

    prev_ver = sol.versions[0] if sol.versions else None
    tpl_path = prev_ver.template_path if prev_ver else ""
    next_ver_no = payload.version_no or f"v1.{len(sol.versions)}"

    rendered = doc_engine.render_solution_doc(
        sol.id,
        version_no=next_ver_no,
        variables=payload.variables_json,
        template_path=tpl_path,
        export_pdf=payload.export_pdf,
    )
    ver = DocVersion(
        solution_id=sol.id,
        version_no=next_ver_no,
        variables_json=payload.variables_json,
        template_path=rendered["template_path"],
        docx_path=rendered["docx_path"],
        pdf_path=rendered["pdf_path"],
    )
    db.add(ver)
    db.commit()
    db.refresh(sol)
    return SolutionOut.model_validate(sol)


@router.get("/versions/{version_id}/download")
def download_solution_document(
    version_id: int,
    fmt: str = "docx",
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    ver = db.query(DocVersion).filter(DocVersion.id == version_id).first()
    if not ver:
        raise HTTPException(status_code=404, detail="方案版本不存在")

    target_str = ver.pdf_path if fmt == "pdf" else ver.docx_path
    if fmt == "pdf" and (not target_str or not Path(target_str).exists()):
        # 若宿主机/本地未装 LibreOffice，尝试即时转换一次
        if ver.docx_path and Path(ver.docx_path).exists():
            pdf_file = doc_engine.convert_to_pdf(Path(ver.docx_path))
            if pdf_file and pdf_file.exists():
                ver.pdf_path = str(pdf_file)
                db.commit()
                target_str = str(pdf_file)

    if not target_str or not Path(target_str).exists():
        raise HTTPException(
            status_code=404,
            detail="目标文档不存在（如需导出 PDF 请在 CT-100 Docker 环境或安装 LibreOffice 的环境运行，当前可直接下载 Word .docx）",
        )

    file_path = Path(target_str)
    media_type = (
        "application/pdf"
        if file_path.suffix.lower() == ".pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(path=str(file_path), filename=file_path.name, media_type=media_type)

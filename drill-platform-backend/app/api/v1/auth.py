from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, get_current_user, hash_password, require_roles, verify_password
from app.models.entities import LogSysAudit, SysUser
from app.schemas.dto import (
    AdminUserCreateRequest,
    AdminUserUpdateRequest,
    LoginRequest,
    ProfileUpdateRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["认证与用户"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(SysUser).filter(SysUser.username == payload.username.strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已被禁用")

    token = create_access_token(user.id, {"username": user.username, "role": user.role})
    db.add(
        LogSysAudit(
            user_id=user.id,
            username=user.username,
            module="Auth",
            operation="用户登录演练平台",
            risk_level="normal",
            ip_addr=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: SysUser = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@router.put("/profile", response_model=TokenResponse)
def update_my_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="当前原密码校验不正确")

    next_username = payload.username.strip()
    if len(next_username) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="账号名称至少需要 2 个字符")

    if next_username != current_user.username:
        exists = db.query(SysUser).filter(SysUser.username == next_username, SysUser.id != current_user.id).first()
        if exists:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"账号名「{next_username}」已被占用")
        current_user.username = next_username

    current_user.full_name = payload.full_name.strip()

    new_pwd = payload.new_password.strip()
    if new_pwd:
        if len(new_pwd) < 6:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="新密码长度不能少于 6 位")
        current_user.password_hash = hash_password(new_pwd)

    db.add(
        LogSysAudit(
            user_id=current_user.id,
            username=current_user.username,
            module="Auth",
            operation="修改个人账户信息/密码",
            risk_level="medium",
            ip_addr=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    db.refresh(current_user)

    token = create_access_token(current_user.id, {"username": current_user.username, "role": current_user.role})
    return TokenResponse(access_token=token, user=UserOut.model_validate(current_user))


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _: SysUser = Depends(get_current_user),
):
    return [UserOut.model_validate(u) for u in db.query(SysUser).order_by(SysUser.id).all()]


@router.post("/users", response_model=UserOut)
def create_user_by_admin(
    payload: AdminUserCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin_user: SysUser = Depends(require_roles("admin")),
):
    uname = payload.username.strip()
    if db.query(SysUser).filter(SysUser.username == uname).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"账号「{uname}」已存在")

    user = SysUser(
        username=uname,
        full_name=payload.full_name.strip(),
        role=payload.role,
        password_hash=hash_password(payload.password.strip()),
        is_active=payload.is_active,
    )
    db.add(user)
    db.add(
        LogSysAudit(
            user_id=admin_user.id,
            username=admin_user.username,
            module="Auth",
            operation=f"新增平台账号: {uname}",
            risk_level="medium",
            ip_addr=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.put("/users/{user_id}", response_model=UserOut)
def update_user_by_admin(
    user_id: int,
    payload: AdminUserUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin_user: SysUser = Depends(require_roles("admin")),
):
    user = db.query(SysUser).filter(SysUser.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="目标用户不存在")

    if user.id == admin_user.id:
        if not payload.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能禁用当前正在登录的管理员账号")
        if payload.role != "admin":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能降级当前正在登录的管理员角色")

    uname = payload.username.strip()
    dup = db.query(SysUser).filter(SysUser.username == uname, SysUser.id != user.id).first()
    if dup:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"账号名「{uname}」已被占用")

    user.username = uname
    user.full_name = payload.full_name.strip()
    user.role = payload.role
    user.is_active = payload.is_active

    if payload.new_password.strip():
        if len(payload.new_password.strip()) < 6:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="重置密码长度不能少于 6 位")
        user.password_hash = hash_password(payload.new_password.strip())

    db.add(
        LogSysAudit(
            user_id=admin_user.id,
            username=admin_user.username,
            module="Auth",
            operation=f"更新平台账号: {uname}",
            risk_level="medium",
            ip_addr=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.delete("/users/{user_id}")
def delete_user_by_admin(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    admin_user: SysUser = Depends(require_roles("admin")),
):
    if user_id == admin_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能删除当前正在登录的账号")

    user = db.query(SysUser).filter(SysUser.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="目标用户不存在")

    uname = user.username
    db.delete(user)
    db.add(
        LogSysAudit(
            user_id=admin_user.id,
            username=admin_user.username,
            module="Auth",
            operation=f"删除平台账号: {uname}",
            risk_level="high",
            ip_addr=request.client.host if request.client else "127.0.0.1",
        )
    )
    db.commit()
    return {"ok": True}

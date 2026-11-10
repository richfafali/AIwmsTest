"""认证 API"""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from ..deps import get_db
from ..schemas.auth import RegisterRequest, LoginRequest
from ..schemas.common import ok, fail
from ..crud import user as crud_user
from ..core.security import create_token, verify_token
from ..models.user import User

router = APIRouter()
security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    """从 token 解析当前用户"""
    if not credentials:
        raise HTTPException(status_code=401, detail="未登录")
    payload = verify_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="token 已过期或无效")
    user = crud_user.get_user_by_id(db, payload["user_id"])
    if not user:
        raise HTTPException(status_code=401, detail="用户不存在")
    return user


@router.post("/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if len(payload.username) < 3:
        return fail("用户名至少 3 个字符", 422)
    if len(payload.password) < 6:
        return fail("密码至少 6 个字符", 422)
    if crud_user.get_user_by_username(db, payload.username):
        return fail("用户名已存在", 409)
    user = crud_user.create_user(db, payload.username, payload.password, payload.display_name)
    token = create_token(user.id, user.username)
    return ok({
        "token": token,
        "user": {"id": user.id, "username": user.username, "display_name": user.display_name, "role": user.role},
    }, "注册成功")


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = crud_user.authenticate(db, payload.username, payload.password)
    if not user:
        return fail("用户名或密码错误", 401)
    token = create_token(user.id, user.username)
    return ok({
        "token": token,
        "user": {"id": user.id, "username": user.username, "display_name": user.display_name, "role": user.role},
    }, "登录成功")


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return ok({
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
    })

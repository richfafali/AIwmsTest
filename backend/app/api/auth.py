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
    user = crud_user.get_user_by_id(db, payload.get("user_id"))
    if not user or not user.is_active or payload.get("auth_version") != user.auth_version:
        raise HTTPException(status_code=401, detail="用户不存在")
    return user


@router.post("/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    # Public provisioning cannot decide role or resource scope. Await an
    # approved administrator provisioning workflow; never grant by registration.
    raise HTTPException(status_code=403)


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = crud_user.authenticate(db, payload.username, payload.password)
    if not user:
        return fail("用户名或密码错误", 401)
    token = create_token(user.id, user.username, user.auth_version)
    return ok({
        "token": token,
        "user": {"id": user.id, "username": user.username, "display_name": user.display_name, "role": user.role},
    }, "登录成功")


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from ..core.access import ResourceGrant, role_allows
    capabilities = [{"method": grant.method, "path": grant.path}
                    for grant in db.query(ResourceGrant).filter_by(user_id=user.id).all()
                    if role_allows(user.role, grant.method, grant.path)]
    return ok({
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name,
        "role": user.role,
        "capabilities": capabilities,
    })

"""File Drop 接口"""

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_client_ip, get_current_user
from app.core.permissions import Perm
from app.core.ratelimit import LoginRateLimiter
from app.core.response import ok
from app.models.user import User
from app.modules.filedrop import service
from app.modules.filedrop.service import FileDropAccess
from app.schemas.common import Page
from app.schemas.file_drop import DropStatus, FileDropOut, PairConsumeIn
from app.services.log import write_operation_log

router = APIRouter(prefix="/filedrop", tags=["File Drop"])
mobile_bearer = HTTPBearer(auto_error=False)

pair_create_limiter = LoginRateLimiter(
    max_attempts=20,
    window_seconds=300,
    action="配对会话创建",
)
pair_exchange_limiter = LoginRateLimiter(
    max_attempts=10,
    window_seconds=300,
    action="配对尝试",
)
upload_limiter = LoginRateLimiter(
    max_attempts=60,
    window_seconds=60,
    action="文件上传",
)


def require_filedrop_user(
    user: User = Depends(get_current_user),
) -> User:
    """电脑端 File Drop 接口沿用博客 JWT 与现有上传业务权限"""
    if not ({Perm.POST_CREATE, Perm.MEDIA_MANAGE} & user.permission_codes):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无文件投递权限",
        )
    return user


def require_mobile_access(
    credentials: HTTPAuthorizationCredentials | None = Depends(mobile_bearer),
    db: Session = Depends(get_db),
) -> FileDropAccess:
    """只接受为当前配对会话签发的随机投递令牌"""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="缺少投递令牌")
    return service.authenticate_drop_token(db, credentials.credentials)


@router.post("/pair", response_model=dict)
def create_pairing(
    request: Request,
    user: User = Depends(require_filedrop_user),
    db: Session = Depends(get_db),
):
    """创建一次性配对会话与二维码 URL"""
    pair_create_limiter.check(f"user:{user.id}")
    result = service.create_pairing(db, user)
    write_operation_log(
        db,
        request=request,
        user=user,
        module=service.MODULE_ID,
        action="create_pairing",
        target_type="file_drop_pairing",
        target_id=result.pairing_id,
    )
    return ok(result, "配对会话已创建")


@router.post("/pair/consume", response_model=dict)
def consume_pairing(
    data: PairConsumeIn,
    request: Request,
    db: Session = Depends(get_db),
):
    """手机兑换一次性配对凭证, 成功后获得受限投递令牌"""
    pair_exchange_limiter.check(f"ip:{get_client_ip(request)}")
    result = service.consume_pairing(db, data.pairing_code)
    return ok(result, "配对成功")


@router.get("/session", response_model=dict)
def get_mobile_session(
    access: FileDropAccess = Depends(require_mobile_access),
):
    """手机刷新页面后查询当前令牌绑定的会话"""
    return ok(service.mobile_session(access))


@router.post("/upload", response_model=dict)
def upload_files(
    request: Request,
    files: list[UploadFile] = File(...),
    access: FileDropAccess = Depends(require_mobile_access),
    db: Session = Depends(get_db),
):
    """使用受限投递令牌上传一个或多个文件"""
    upload_limiter.check(f"pairing:{access.pairing_id}")
    result = service.upload_files(db, access, files)
    write_operation_log(
        db,
        request=request,
        user=access.user,
        module=service.MODULE_ID,
        action="upload",
        target_type="file_drop_pairing",
        target_id=access.pairing_id,
        detail={"count": len(result)},
    )
    return ok(result, "上传成功")


@router.get("/inbox", response_model=dict)
def list_inbox(
    pairing_id: int | None = Query(default=None, ge=1),
    drop_status: DropStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(require_filedrop_user),
    db: Session = Depends(get_db),
):
    """查询当前用户的收件箱文件"""
    items, total = service.list_inbox(
        db,
        user.id,
        pairing_id=pairing_id,
        drop_status=drop_status,
        page=page,
        page_size=page_size,
    )
    return ok(
        Page[FileDropOut](
            items=items,
            total=total,
            page=page,
            page_size=page_size,
        )
    )


@router.get("/status", response_model=dict)
def get_pairing_status(
    pairing_id: int | None = Query(default=None, ge=1),
    user: User = Depends(require_filedrop_user),
    db: Session = Depends(get_db),
):
    """查询当前用户最近一次或指定配对会话的状态"""
    return ok(service.get_pairing_status(db, user.id, pairing_id=pairing_id))


@router.post("/{drop_id}/consume", response_model=dict)
def consume_file_drop(
    drop_id: int,
    user: User = Depends(require_filedrop_user),
    db: Session = Depends(get_db),
):
    """标记收件箱文件已使用, 不删除对应媒体"""
    return ok(service.consume_file_drop(db, user.id, drop_id), "已标记为已使用")


@router.delete("/pair/{pairing_id}", response_model=dict)
def revoke_pairing(
    pairing_id: int,
    user: User = Depends(require_filedrop_user),
    db: Session = Depends(get_db),
):
    """撤销配对会话并立即使手机令牌失效"""
    return ok(service.revoke_pairing(db, user.id, pairing_id), "配对已撤销")


@router.delete("/{drop_id}", response_model=dict)
def delete_file_drop(
    drop_id: int,
    user: User = Depends(require_filedrop_user),
    db: Session = Depends(get_db),
):
    """从收件箱删除投递记录, 保留媒体资源"""
    service.delete_file_drop(db, user.id, drop_id)
    return ok(message="投递记录已删除")

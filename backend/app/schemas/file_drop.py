"""File Drop 接口模型"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

PairingStatus = Literal["pending", "paired", "expired", "revoked"]
DropStatus = Literal["pending", "consumed", "expired", "deleted"]


class PairConsumeIn(BaseModel):
    """兑换一次性配对凭证"""

    pairing_code: str = Field(min_length=16, max_length=128)


class PairingCreatedOut(BaseModel):
    """新创建的配对会话"""

    pairing_id: int
    pairing_url: str
    expires_at: datetime


class DropTokenOut(BaseModel):
    """兑换配对凭证后签发的受限投递令牌"""

    pairing_id: int
    token: str
    token_type: str = "bearer"
    expires_at: datetime


class MobileSessionOut(BaseModel):
    """手机端当前有效的配对状态"""

    pairing_id: int
    status: PairingStatus
    expires_at: datetime


class FileDropOut(BaseModel):
    """收件箱文件"""

    id: int
    pairing_id: int | None
    media_id: int | None
    name: str
    url: str
    mime_type: str | None
    size: int
    type: str
    status: DropStatus
    available: bool
    created_at: datetime
    consumed_at: datetime | None
    expires_at: datetime


class PairedDeviceOut(BaseModel):
    """当前仍有效的已配对手机设备"""

    pairing_id: int
    paired_at: datetime | None
    expires_at: datetime
    is_latest: bool


class PairingStatusOut(BaseModel):
    """电脑端配对状态与待处理数量"""

    pairing_id: int | None
    status: PairingStatus | None
    created_at: datetime | None
    expires_at: datetime | None
    paired_at: datetime | None
    can_upload: bool
    pending_count: int
    devices: list[PairedDeviceOut] = Field(default_factory=list)

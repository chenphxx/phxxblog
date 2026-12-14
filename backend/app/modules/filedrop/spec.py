"""File Drop 模块元数据"""

from app.core.permissions import Perm
from app.modules.base import VISIBILITY_PUBLIC, ModuleSetting, ModuleSpec
from app.modules.filedrop.router import router
from app.modules.registry import registry

SPEC = registry.register(
    ModuleSpec(
        id="filedrop",
        name="File Drop",
        description="用手机扫描二维码向博客投递图片和文件",
        category="extension",
        default_visibility=VISIBILITY_PUBLIC,
        permissions=(Perm.POST_CREATE, Perm.MEDIA_MANAGE),
        settings=(
            ModuleSetting(
                key="pair_ttl_minutes",
                name="配对二维码有效期(分钟)",
                default="5",
                description="一次性配对凭证的有效分钟数",
                kind="int",
                minimum=1,
                maximum=60,
            ),
            ModuleSetting(
                key="token_ttl_hours",
                name="手机令牌有效期(小时)",
                default="24",
                description="配对成功后手机投递令牌的有效小时数",
                kind="int",
                minimum=1,
                maximum=168,
            ),
            ModuleSetting(
                key="max_paired_devices",
                name="同时有效设备数",
                default="3",
                description="每个账号最多可同时保留的已配对手机数量",
                kind="int",
                minimum=1,
                maximum=10,
            ),
            ModuleSetting(
                key="max_upload_count",
                name="单次上传文件数",
                default="20",
                description="手机一次请求最多可上传的文件数量",
                kind="int",
                minimum=1,
                maximum=100,
                public=True,
            ),
            ModuleSetting(
                key="retention_days",
                name="收件箱保留天数(天)",
                default="7",
                description="未使用投递记录在收件箱中的保留天数",
                kind="int",
                minimum=1,
                maximum=30,
            ),
            ModuleSetting(
                key="poll_interval_seconds",
                name="收件箱轮询间隔(秒)",
                default="3",
                description="电脑端检查新文件的间隔秒数",
                kind="int",
                minimum=1,
                maximum=60,
                public=True,
            ),
        ),
        routers=(router,),
        api_prefix="/api/v1/filedrop",
        tags=("content",),
    )
)

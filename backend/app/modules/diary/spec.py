"""日记模块(扩展)

与文章分开的私人记录, 默认只有管理员可见. 属于"可以整体下线"的扩展能力

可见范围可调, 默认"仅管理员": 配成公开后访客也能读日记(读取接口放行"有权限或模块公开"),
写与导入导出仍然要求 diary:manage 前台的日记入口由模块开关与可见范围共同决定
"""

import json

from app.core.permissions import Perm
from app.modules.base import VISIBILITY_ADMIN, ModuleSetting, ModuleSpec
from app.modules.diary.router import router
from app.modules.registry import registry


def _rows_default(rows: list[dict[str, str]]) -> str:
    """把模块行列表默认值序列化为设置表所需的 JSON 字符串"""
    return json.dumps(rows, ensure_ascii=False)


DEFAULT_STATUS_OPTIONS = [
    {"text": "开心", "emoji": "😄", "image_url": ""},
    {"text": "平静", "emoji": "🙂", "image_url": ""},
    {"text": "充实", "emoji": "✨", "image_url": ""},
    {"text": "疲惫", "emoji": "😴", "image_url": ""},
    {"text": "焦虑", "emoji": "😰", "image_url": ""},
    {"text": "低落", "emoji": "😔", "image_url": ""},
    {"text": "烦躁", "emoji": "😤", "image_url": ""},
    {"text": "不适", "emoji": "🤒", "image_url": ""},
]

DEFAULT_QUESTIONS = [
    {"question": "今天最值得记住的一件小事是什么？"},
    {"question": "今天最强烈的情绪是什么？它由什么引起？"},
    {"question": "今天完成了什么？哪里还可以做得更好？"},
    {"question": "今天遇到了什么困难？我是怎么应对的？"},
    {"question": "今天学到了什么新东西？"},
    {"question": "今天和谁相处得最久？我有什么感受？"},
    {"question": "明天想尝试或改变的一件小事是什么？"},
]

DEFAULT_WEEK_QUESTIONS = [
    {"question": "本周有什么值得记录的？"},
    {"question": "本周的精神以及身体状况"},
    {"question": "本周的生活总结"},
    {"question": "本周的工作总结"},
]

DEFAULT_MONTH_QUESTIONS = [
    {"question": "本月有什么值得记录的？"},
    {"question": "我的精神以及身体状态"},
    {"question": "我的月度最佳音乐/电影/图书"},
    {"question": "月度计划的完成情况以及下月要实现的目标"},
]

DEFAULT_YEAR_QUESTIONS = [
    {"question": "今年最值得记录的一些事情"},
    {"question": "今年的目标完成情况以及下一年的目标"},
    {"question": "我的年度最佳音乐/电影/图书"},
    {"question": "今年我相处最多的五个人是谁？"},
    {"question": "今年的身体以及精神状况"},
]


SPEC = registry.register(
    ModuleSpec(
        id="diary",
        name="日记",
        description="日记与周/月/年总结的撰写, 检索与导入导出",
        category="extension",
        default_visibility=VISIBILITY_ADMIN,
        permissions=(Perm.DIARY_MANAGE,),
        routers=(router,),
        api_prefix="/api/v1/diaries",
        settings=(
            ModuleSetting(
                key="status_options",
                name="状态选项",
                default=_rows_default(DEFAULT_STATUS_OPTIONS),
                description="可多选；图标可填写 Emoji 或媒体库图片 URL，图片优先",
                kind="rows",
                columns=("text", "emoji", "image_url"),
            ),
            ModuleSetting(
                key="locations",
                name="常用地点",
                default="[]",
                description="地址必填，Emoji 与备注可选；日记保存时会记录地址与备注快照",
                kind="rows",
                columns=("address", "emoji", "note"),
            ),
            ModuleSetting(
                key="questions",
                name="写作引导问题",
                default=_rows_default(DEFAULT_QUESTIONS),
                description="写日记时可点击插入正文；留空则不显示引导区",
                kind="rows",
                columns=("question",),
            ),
            ModuleSetting(
                key="week_questions",
                name="周总结引导问题",
                default=_rows_default(DEFAULT_WEEK_QUESTIONS),
                description="新建周总结时可点击插入正文；留空则不显示引导区",
                kind="rows",
                columns=("question",),
            ),
            ModuleSetting(
                key="month_questions",
                name="月总结引导问题",
                default=_rows_default(DEFAULT_MONTH_QUESTIONS),
                description="新建月总结时可点击插入正文；留空则不显示引导区",
                kind="rows",
                columns=("question",),
            ),
            ModuleSetting(
                key="year_questions",
                name="年总结引导问题",
                default=_rows_default(DEFAULT_YEAR_QUESTIONS),
                description="新建年总结时可点击插入正文；留空则不显示引导区",
                kind="rows",
                columns=("question",),
            ),
            ModuleSetting(
                key="show_location_address",
                name="展示地点地址",
                default="1",
                description="关闭后日记卡片与放大预览不展示地点地址",
                kind="bool",
            ),
            ModuleSetting(
                key="show_location_note",
                name="展示地点备注",
                default="1",
                description="关闭后日记卡片与放大预览不展示地点备注",
                kind="bool",
            ),
            ModuleSetting(
                key="location_public",
                name="公开地点信息",
                default="0",
                description="关闭时仅管理员能读取日记中的地点地址与备注",
                kind="bool",
            ),
        ),
        tags=("extension",),
    )
)

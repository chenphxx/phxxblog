"""日记模型"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DiaryWeather = Literal[
    "sunny",
    "partly_cloudy",
    "overcast",
    "light_rain",
    "rainy",
    "heavy_rain",
    "thunderstorm",
    "snow",
    "fog",
    "windy",
    "cool",
]
DiaryEntryKind = Literal["day", "week", "month", "year"]


class DiaryStatus(BaseModel):
    """日记中的状态快照"""

    text: str = Field(min_length=1, max_length=20)
    emoji: str | None = Field(default=None, max_length=16)
    image_url: str | None = Field(default=None, max_length=255)


class DiaryStatusOptionIn(DiaryStatus):
    """后台或日记页快速新增的状态选项"""


class DiaryStatusMergeIn(DiaryStatusOptionIn):
    """把多个状态选项合并成一个"""

    sources: list[str] = Field(min_length=2, max_length=100)


class DiaryStatusDeleteIn(BaseModel):
    """删除一个状态选项"""

    text: str = Field(min_length=1, max_length=20)


class DiaryLocationOptionIn(BaseModel):
    """后台或日记页快速新增的地点选项"""

    address: str = Field(min_length=1, max_length=200)
    emoji: str | None = Field(default=None, max_length=16)
    note: str | None = Field(default=None, max_length=255)


class DiaryLocationMergeIn(DiaryLocationOptionIn):
    """把多个常用地点合并成一个"""

    sources: list[str] = Field(min_length=2, max_length=100)


class DiaryLocationDeleteIn(BaseModel):
    """删除一个常用地点"""

    address: str = Field(min_length=1, max_length=200)


class DiaryIn(BaseModel):
    """创建/编辑日记"""

    content_md: str = Field(min_length=1, max_length=50000)
    entry_kind: DiaryEntryKind = "day"
    entry_date: date | None = None
    statuses: list[DiaryStatus] | None = Field(default=None, max_length=12)
    weather: DiaryWeather | None = None
    location_address: str | None = Field(default=None, max_length=200)
    location_note: str | None = Field(default=None, max_length=255)


class DiaryOut(BaseModel):
    """日记输出"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    content_md: str
    content_html: str | None = None
    entry_kind: DiaryEntryKind
    entry_date: date
    statuses: list[DiaryStatus] | None = None
    weather: DiaryWeather | None = None
    location_address: str | None = None
    location_note: str | None = None
    location_emoji: str | None = None
    created_at: datetime
    updated_at: datetime

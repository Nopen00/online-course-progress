"""KST 날짜·시간: API 입출력은 'YYYY-MM-DD HH:mm:ss' 문자열만."""
import re
from datetime import datetime, timedelta, timezone
from typing import Annotated

from pydantic import BeforeValidator, PlainSerializer
from pydantic_core import PydanticCustomError

FMT = "%Y-%m-%d %H:%M:%S"
_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
KST_TZ = timezone(timedelta(hours=9))


def parse_kst(value: object) -> datetime:
    if isinstance(value, datetime):
        return value.replace(microsecond=0, tzinfo=None)
    if not isinstance(value, str) or not _RE.match(value):
        raise PydanticCustomError("INVALID_DATETIME", "날짜·시간은 YYYY-MM-DD HH:mm:ss 형식이어야 합니다.")
    try:
        return datetime.strptime(value, FMT)
    except ValueError:
        raise PydanticCustomError("INVALID_DATETIME", "존재하지 않는 날짜·시간입니다.")


def fmt(value: datetime | None) -> str | None:
    return value.strftime(FMT) if value else None


def now_kst() -> datetime:
    return datetime.now(KST_TZ).replace(microsecond=0, tzinfo=None)


KstDateTime = Annotated[datetime, BeforeValidator(parse_kst), PlainSerializer(fmt, return_type=str)]

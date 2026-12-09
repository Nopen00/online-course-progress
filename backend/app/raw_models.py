"""원본 DB(edu_raw) 테이블. 적재 스크립트만 쓰고 앱은 SELECT만 한다."""
from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import RawBase


class _Loaded:
    source_file: Mapped[str] = mapped_column(String(100))
    row_no: Mapped[int] = mapped_column(Integer)
    loaded_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class RawCourse(_Loaded, RawBase):
    __tablename__ = "raw_courses"
    course_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    course_name: Mapped[str] = mapped_column(String(200))
    category_id: Mapped[str] = mapped_column(String(20), index=True)
    category_name: Mapped[str] = mapped_column(String(100))
    required_stages: Mapped[str] = mapped_column(String(100))


class RawEnrollment(_Loaded, RawBase):
    __tablename__ = "raw_enrollments"
    enrollment_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    learner_id: Mapped[str] = mapped_column(String(20), index=True)
    course_id: Mapped[str] = mapped_column(String(20), index=True)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class _Event(_Loaded):
    event_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    enrollment_id: Mapped[str] = mapped_column(String(20), index=True)
    stage: Mapped[str] = mapped_column(String(10), index=True)
    event_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class RawLearningEvent(_Event, RawBase):
    __tablename__ = "raw_learning_events"


class RawLearningEventUpdate(_Event, RawBase):
    """갱신 파일(learning_events_update.csv). 원본 3개와 섞지 않고 마지막 관측 시각에만 쓴다 (T08)."""
    __tablename__ = "raw_learning_event_updates"


class RawLoadError(RawBase):
    __tablename__ = "raw_load_errors"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_file: Mapped[str] = mapped_column(String(100))
    row_no: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(255))
    raw_line: Mapped[str] = mapped_column(String(1000))
    loaded_at: Mapped[datetime] = mapped_column(DateTime)

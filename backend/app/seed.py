"""관리자 메뉴·기본 권한 시드(T02). 이미 있으면 건드리지 않는다. 위임 범위는 비워 둔다(최고관리자가 설정).
사용자 화면은 메뉴·권한 관리 대상이 아니다(T02 답변) → USER_MENUS 고정, 로그인한 사용자 역할이면 모두 사용."""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Delegation, Menu, RolePermission

USER_MENUS = [
    {"code": "dashboard", "name": "대시보드"}, {"code": "courses", "name": "강좌 목록·상세"}, {"code": "compare", "name": "기간 비교"},
    {"code": "requests", "name": "점검 요청"}, {"code": "dropoff", "name": "단계 이탈률 비교"},
]
MENUS = [
    ("members", "회원 관리", "admin"), ("permissions", "권한·메뉴 관리", "admin"), ("results", "전처리 결과 관리", "admin"),
    ("rawdata", "별도 데이터 관리", "admin"), ("actions", "조치 요청 관리", "admin"), ("memos", "운영 메모", "admin"),
]
# 최고관리자는 권한 표와 관계없이 전부 가능. 중간·일반 관리자는 관리자 메뉴 조회만.
DEFAULT_PERMS = [(role, code, "view") for role in ("MIDDLE", "GENERAL") for code, _, _ in MENUS]


def seed_menus(db: Session) -> None:
    old = select(Menu.code).where(Menu.side == "user")  # 이전 시드에 있던 사용자 메뉴 정리(T02)
    if db.scalar(old.limit(1)):
        for model in (RolePermission, Delegation):
            db.execute(delete(model).where(model.menu_code.in_(old)))
        db.execute(delete(Menu).where(Menu.side == "user"))
        db.commit()
    if db.get(Menu, MENUS[0][0]):
        return
    for i, (code, name, side) in enumerate(MENUS, start=1):
        db.add(Menu(code=code, name=name, side=side, sort_order=i, is_active=True))
    db.flush()
    for role, code, action in DEFAULT_PERMS:
        db.add(RolePermission(role=role, menu_code=code, action=action))
    db.commit()

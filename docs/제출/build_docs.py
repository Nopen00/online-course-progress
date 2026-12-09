# -*- coding: utf-8 -*-
"""제출 문서 4종(Word) 생성: 요구사항 정의서 · API 명세서 · 테이블 정의서 · 아키텍처 구성도.
순서: backend/.venv/Scripts/python backend/scripts/dump_spec.py → python docs/제출/diagram.py → python docs/제출/build_docs.py
강조는 굵게 + 색(보라)으로만 한다."""
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE / "spec.json").read_text(encoding="utf-8"))
ACCENT = RGBColor(0x6D, 0x28, 0xD9)
TEXT = RGBColor(0x24, 0x1A, 0x45)
HEAD_FILL = "EDE9FE"
DATE = "2026-12-04"


# ---------- 공통 ----------
def new_doc(title: str, subtitle: str) -> Document:
    d = Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    for side in ("left_margin", "right_margin"):
        setattr(sec, side, Cm(2))
    sec.top_margin = sec.bottom_margin = Cm(2)
    st = d.styles["Normal"]
    st.font.name = "맑은 고딕"
    st.font.size = Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "맑은 고딕")
    for name, size in (("Heading 1", 15), ("Heading 2", 12.5), ("Heading 3", 11)):
        h = d.styles[name]
        h.font.name, h.font.size, h.font.bold, h.font.color.rgb = "맑은 고딕", Pt(size), True, TEXT
        h.element.rPr.rFonts.set(qn("w:eastAsia"), "맑은 고딕")
    t = d.add_paragraph()
    r = t.add_run(title)
    r.bold, r.font.size, r.font.color.rgb = True, Pt(20), ACCENT
    p = d.add_paragraph(subtitle)
    p.runs[0].font.color.rgb = TEXT
    d.add_paragraph(f"작성일 {DATE} · 온라인 강좌 수강 진도 분석 (개인 프로젝트) · 저장소 github.com/Nopen00/online-course-progress")
    return d


def para(d, *parts):
    """parts: 문자열 또는 ('강조', True). 강조는 굵게 + 보라."""
    p = d.add_paragraph()
    for part in parts:
        if isinstance(part, tuple):
            r = p.add_run(part[0])
            r.bold, r.font.color.rgb = True, ACCENT
        else:
            p.add_run(part)
    return p


def bullet(d, *parts):
    p = para(d, *parts)
    p.style = d.styles["List Bullet"]
    return p


def _shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def table(d, header, rows, widths=None, size=9):
    t = d.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold, r.font.size = True, Pt(size)
        _shade(c, HEAD_FILL)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            if isinstance(v, tuple):
                r = cells[i].paragraphs[0].add_run(str(v[0]))
                r.bold, r.font.color.rgb = True, ACCENT
            else:
                r = cells[i].paragraphs[0].add_run("" if v is None else str(v))
            r.font.size = Pt(size)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    d.add_paragraph()
    return t


# ---------- 1. 요구사항 정의서 ----------
USER_MENUS = [
    ("대시보드", "dashboard", "KPI 2개(완료한 유효 등록 수, 이수율+분모), 강좌별 이수율·단계별 인원 차트, 기간·분야·강좌 필터, 조회 조건 저장·불러오기·삭제"),
    ("강좌 목록·상세", "courses", "강좌 기준 100개 + 현재 결과(없으면 0건·계산 불가), 검색·정렬·페이지, 조회 조건 저장, 상세(단계별 건수·이수율·운영 메모·점검 요청 등록)"),
    ("기간 비교", "compare", "강좌 1개 + 반영된 기간 중 선택 기간·비교 기간(같은 길이) 이수율과 차이(%p)"),
    ("점검 요청", "requests", "본인 요청 목록·상세(상태·처리자·처리 사유), 접수 상태일 때 수정·취소"),
    ("단계 이탈률 비교", "dropoff", "같은 기간 두 강좌의 시작 전·중간 전·완료 전 이탈률"),
]
ADMIN_MENUS = [
    ("회원 관리", "members", "목록·검색·필터, 상세·이력, 신규 사용자 등록, 정보 수정·활성/비활성·역할 변경·삭제(소프트 딜리트), 최고·중간 관리자가 위임 범위 안에서"),
    ("권한·메뉴 관리", "permissions", "관리자 메뉴 이름·순서·활성, 중간·일반 관리자 기능 권한 부여·회수, 위임 범위, 권한 변경 이력"),
    ("전처리 결과 관리", "results", "xlsx 업로드 → 미리보기(전체 행 검사) → 반영, 현재 결과 목록, 오류 업로드 내역·오류 행 CSV"),
    ("별도 데이터 관리", "rawdata", "원본 3개 파일 탭, 날짜 범위 + 헤더별 조건 조회(조회만)"),
    ("조치 요청 관리", "actions", "점검 요청 처리(접수→검토 중→완료/보류, 보류→검토 중), 낙관적 잠금. 사용자가 취소한 요청은 처리 불가"),
    ("운영 메모", "memos", "강좌·단계별 메모, 담당 관리자 1명, 상태(접수/진행 중/완료)"),
]
FUNCS = [
    ("AU-01", "회원가입", "사용자 프런트에만. 아이디(영문 소문자·숫자·_ 4~20자, 소문자 저장), 표시 이름 2~50자, 이메일(대소문자 무시 고유), 비밀번호 12~128자 + 확인, 휴대전화 선택(숫자 10~11자리). 중복 409"),
    ("AU-02", "로그인", "활성 계정만. 실패 문구는 계정 상태를 숨기는 공통 문구. 역할이 맞지 않는 프런트에서는 로그인하지 않고 '관리자 페이지(또는 사용자 페이지)에서 로그인하세요'(403)"),
    ("AU-03", "토큰", "액세스 8시간(요청마다 연장)·리프레시 24시간(재발급 때 새로 발급) HttpOnly·SameSite=Lax 쿠키, DB 저장. 둘 다 만료면 401"),
    ("AU-04~07", "로그인 상태·로그아웃·내 정보·비밀번호 변경", "새로고침 시 상태 재조회(POST). 로그아웃 시 토큰 폐기·쿠키 삭제. 내 정보는 표시 이름·이메일·휴대전화만 수정. 비밀번호 변경은 현재 비밀번호 확인"),
    ("AU-08·09", "최초 최고관리자·마지막 보호", "콘솔 시드 명령(재실행해도 덮어쓰지 않음). 마지막 활성 최고관리자의 비활성화·삭제·역할 변경은 409"),
    ("US-01~08", "대시보드·목록·상세", "여러 강좌 이수율 = 완료 합 ÷ 등록 합(단순 평균 금지), 소수 둘째 자리, 분모 표시. 상태 문구 3종(반영된 결과 없음 / 조건에 맞는 데이터 없음 / 불러오지 못함 + 다시 시도). 차트 클릭 → 같은 조건 목록·상세. 상세에서 돌아오면 조건·위치 복원(URL 조건)"),
    ("US-09", "기간 비교", "같은 길이 두 기간만(아니면 400). 한쪽 결과 없음 → '비교 기간 데이터 없음', 판정 시각 > 마지막 관측 시각(적재된 학습 이벤트 최대 event_at, 갱신 파일 포함, T08) → '관측 기간 부족', 차이 빈칸"),
    ("US-10 / AD-12", "점검 요청 / 조치 요청 관리", "사용자는 강좌·단계·사유로 등록, 본인 것만 조회, 접수 상태일 때만 단계·사유 수정과 취소(T10). 관리자는 접수→검토 중, 검토 중→완료/보류(사유 필수), 보류→검토 중. 다른 전이 409, version 불일치 409"),
    ("AD-01~08", "회원·권한", "역할 4등급(최고/중간/일반 관리자/사용자). 권한 = 메뉴 접근 + 기능(조회·등록·수정·다운로드·파일 반영), API에서 매 요청 검사(변경 즉시 적용). 위임 범위 = 위임받는 관리자·하위 역할·메뉴·기능·유효. 비활성 메뉴 = 접근 회수. 사용자 화면은 권한 관리 대상이 아니다(T02)"),
    ("AD-09·10", "전처리 결과 관리", "결과 종류 course_progress 고정, Pin 이름 자유 입력(앞뒤 공백 제거). 미리보기: 기간·전체 행 수·앞 10행·전체 행 오류(ID 숫자 셀, 기간 한 쌍, 시작<종료, 등록≥시작≥중간≥완료≥0, 이수율, T09). 오류는 업로드별로 계속 보관(T01). 현재 결과 = Pin+종류+등록 기간 단위, 같은 내용은 '이미 반영됨', 다른 내용은 한 트랜잭션으로 교체"),
    ("AD-11", "별도 데이터 관리", "원본 3개 파일, 날짜는 날짜로 입력(종료일 포함 → 서버는 종료일+1일 00:00:00 미만), ID·코드 일치·이름 부분 일치. 이벤트는 event_at(기본)/updated_at 선택"),
    ("EX-01~04", "추가 기능", "운영 메모(사용자 상세에는 내용·상태만), 단계 이탈률 비교(분모 0이면 계산 불가), 업로드 오류 행 CSV(오류 업로드 내역에서, 다운로드 권한 관리자), 조회 조건 저장·불러오기·삭제(대시보드·강좌 목록)"),
]


def build_requirements():
    d = new_doc("요구사항 정의서", "범위 · 사용자·관리자 메뉴 · 기능별 동작 · 역할별 권한")
    d.add_heading("1. 범위", 1)
    para(d, "고객 질문 ", ("\"어떤 강좌와 학습 단계에서 수강생이 자주 멈추는지\"", True), "에 답하기 위해, SYNCBOX로 집계한 강좌별 단계 도달 결과(course_progress.xlsx)를 관리자가 웹에 반영하고 사용자가 대시보드로 조회한다.")
    bullet(d, ("포함: ", True), "회원·인증, 역할·메뉴·위임 권한, Excel 미리보기·검증·반영, 사용자 분석 화면(대시보드·목록·상세·기간 비교·이탈률), 점검 요청 처리, 원본 데이터 조회, 운영 메모, 조회 조건 저장, 오류 행 CSV")
    bullet(d, ("제외: ", True), "CSRF 토큰, 비밀번호·토큰 해시(구술), 지도, 웹에서 원본 CSV 적재(스크립트로만), 이전 업로드 목록·파일 다운로드, 같은 기간 두 판정 시각 동시 조회, FAQ 챗봇(선택 기능, 일정 남으면)")
    bullet(d, ("구성: ", True), "사용자 프런트 :5173 / 관리자 프런트 :5174 (React) · FastAPI :8000 · MariaDB 10.11 (edu_app 앱 / edu_raw 원본, 읽기 전용)")
    bullet(d, ("3차 질문(T01~T14): ", True), "2026-12-04 답변을 반영했다. SYNCBOX REPORT 필터 4개(T14)는 현재 Pin에 Drill Through Filter(등록 기간·판정 시각·교육 분야·강좌)로 추가했다.")
    bullet(d, ("반영 결과 선택(T05): ", True), "11-30 하루 기간은 Pin course_progress의 판정 시각 14:00:00 결과(C001 50.00%)를 반영했다.")

    d.add_heading("2. 메뉴", 1)
    d.add_heading("2.1 사용자 프런트", 2)
    table(d, ["메뉴", "코드", "내용"], USER_MENUS, [3.2, 2.3, 11.5])
    d.add_heading("2.2 관리자 프런트", 2)
    table(d, ["메뉴", "코드", "내용"], ADMIN_MENUS, [3.2, 2.3, 11.5])
    para(d, "공통: 로그인(두 프런트 같은 모양), 내 정보·비밀번호 변경. 회원가입은 사용자 프런트에만. 사용자↔관리자 화면은 서로 접근할 수 없다.")

    d.add_heading("3. 기능별 동작", 1)
    table(d, ["ID", "기능", "동작"], FUNCS, [2.2, 3.3, 11.5])
    d.add_heading("3.1 집계·검산 기준", 2)
    bullet(d, "분모 = 등록 기간(시작 이상·종료 미만)의 유효 등록, 이벤트 없는 등록 포함. 단계별 도달 수는 등록 ID 고유 개수.")
    bullet(d, "이수율 = 완료 ÷ 등록 × 100 (소수 둘째 자리 반올림), 등록 0이면 계산 불가. 업로드 때 이 값과 다르면 행 오류.")
    table(d, ["등록 기간", "as_of_at", "C001 등록/시작/중간/완료 · 이수율", "전체"], [
        ("11-09 ~ 11-16", "11-23 00:00:00", "53/51/39/31 · 58.49%", "1,307/1,200/925/635 · 48.58%"),
        ("11-16 ~ 11-23", "11-30 00:00:00", "50/49/37/23 · 46.00%", "1,204/1,120/833/540 · 44.85%"),
        ("11-30 ~ 12-01", "11-30 13:59:59", "10/8/6/4 · 40.00%", "C001만"),
        ("11-30 ~ 12-01", "11-30 14:00:00", ("10/8/6/5 · 50.00%",), "C001만"),
    ], [3, 3, 5.5, 5.5])
    para(d, "기간 비교 C001: 46.00 − 58.49 = ", ("−12.49%p", True), ". 위 값은 pytest(backend/tests/test_query.py)로 확인한다.")

    d.add_heading("4. 역할별 권한 (기본 시드)", 1)
    para(d, "최고 관리자는 권한 표와 관계없이 모든 메뉴·기능을 쓴다. 아래는 관리자 메뉴의 시드 기본값이며, 최고 관리자가 권한·위임 화면에서 바꾼다(변경은 다음 요청부터 적용, 이력 기록). 사용자 화면은 메뉴·권한 관리 대상이 아니며 사용자 역할로 로그인하면 사용자 메뉴 전부를 쓴다(T02). 관리자는 사용자 화면을 쓸 수 없다.")
    rows = [(name, "전체", "조회", "조회", "×") for name, _, _ in ADMIN_MENUS]
    rows += [(name, "×", "×", "×", "전체") for name, _, _ in USER_MENUS]
    table(d, ["메뉴", "최고 관리자", "중간 관리자", "일반 관리자", "사용자"], rows, [4, 3, 3, 3, 3])
    d.add_heading("4.1 회원 관리 위임 규칙", 2)
    bullet(d, "최고 관리자: 모든 회원 수정·상태·역할 변경. 본인도 가능하지만 마지막 활성 최고 관리자면 409.")
    bullet(d, "중간 관리자: 권한이 있고, 최고 관리자가 준 위임 범위(하위 역할·메뉴·기능) 안의 회원만 수정·상태 변경·역할 변경·삭제. 동급·상위·범위 밖은 403.")
    bullet(d, "일반 관리자: 회원 조회·신규 사용자 등록(권한·위임이 있을 때)만. 수정·상태 변경·역할 변경·삭제는 403(T03).")
    bullet(d, "삭제는 소프트 딜리트: 행·작업 이력은 남기고 목록·상세·로그인에서 제외, 세션 전부 폐기, 아이디·이메일은 재사용하지 않음. 비활성화해도 세션 전부 폐기.")
    bullet(d, "위임 범위 설정은 최고 관리자만. 메뉴 이름·순서·활성 변경은 최고 관리자 또는 '메뉴 관리' 위임을 받은 관리자.")

    d.add_heading("5. 공통 규칙", 1)
    bullet(d, "날짜·시간: KST, API 입출력은 ", ("YYYY-MM-DD HH:mm:ss", True), " 문자열만. T·시간대·소수 초·날짜만 → 400 INVALID_DATETIME.")
    bullet(d, "검증 오류는 422 대신 ", ("400 {code, message, field}", True), ". 401 미인증·만료 / 403 권한 없음 / 404 없음 / 409 중복·상태·버전 충돌. 서버 오류는 일반 안내 + 추적 ID.")
    bullet(d, "모든 API는 POST(조회·다운로드 포함), /docs·/openapi.json만 GET. 비밀번호·토큰은 화면·응답·로그에 내보내지 않는다.")
    bullet(d, "화면: 배경 #F5F3FF, 본문 #241A45, 강조 #6D28D9, Pretendard, 모바일 1열·넓은 화면 차트 2개 나란히, EDU 로고(alt=EDU), '가상 데이터' 표시.")
    d.save(HERE / "요구사항_정의서.docx")


# ---------- 2. API 명세서 ----------
DESC = {
    "/auth/login": ("로그인", "회원 정보(비밀번호 제외). 액세스·리프레시 쿠키 발급"),
    "/auth/logout": ("로그아웃", "{ok}. 현재 쿠키의 토큰 폐기·쿠키 삭제"),
    "/auth/me": ("로그인 상태 확인", "회원 정보"),
    "/auth/signup": ("회원가입 (사용자만)", "201, 회원 정보(역할 USER)"),
    "/me/update": ("내 정보 수정", "회원 정보"),
    "/me/password": ("비밀번호 변경", "{ok}"),
    "/menus/mine": ("내 메뉴·기능 목록", "[{code, name, actions[]}] — 관리자: 활성 메뉴 중 조회 권한 있는 것 / 사용자: 고정 메뉴 5개(T02)"),
    "/api/admin/members/list": ("회원 목록", "{items[회원], total, page, size}"),
    "/api/admin/members/detail": ("회원 상세 + 작업 이력", "회원 정보 + history[{action, detail, actor, at}]"),
    "/api/admin/members/create": ("신규 사용자 등록", "201, 회원 정보(USER, 등록 경로 ADMIN)"),
    "/api/admin/members/update": ("회원 기본 정보 수정", "회원 정보"),
    "/api/admin/members/status": ("활성/비활성", "회원 정보. 비활성화 시 세션 전부 폐기"),
    "/api/admin/members/role": ("역할 변경 (최고·중간 관리자)", "회원 정보"),
    "/api/admin/members/delete": ("회원 삭제 (소프트 딜리트, 최고·중간 관리자)", "{ok}. 비활성 + deleted_at, 세션 전부 폐기, 마지막 최고관리자 409"),
    "/api/admin/admins": ("활성 관리자 목록 (메모 담당자 선택)", "[{id, login_id, display_name}]"),
    "/api/admin/menus/list": ("메뉴 목록", "[{code, name, side, sort_order, is_active}]"),
    "/api/admin/menus/update": ("메뉴 이름·순서·활성 변경", "{ok}. 활성 변경은 이력 기록"),
    "/api/admin/permissions/list": ("역할별 권한 목록", "[{role, menu_code, action}]"),
    "/api/admin/permissions/set": ("권한 부여·회수", "{ok}. 이력 기록"),
    "/api/admin/delegations/list": ("위임 범위 목록", "[{id, grantee, sub_role, menu_code, action, is_valid}]"),
    "/api/admin/delegations/save": ("위임 범위 추가·변경 (최고 관리자만)", "{ok}. 이력 기록"),
    "/api/admin/permissions/history": ("권한 변경 이력", "{items[{target, menu_code, action, change, changed_by, changed_at}], total}"),
    "/api/admin/results/preview": ("Excel 미리보기·전체 행 검사 (multipart)", "{upload_id, status, period_start, period_end, as_of_at, row_count, head[10], error_count, errors[{row, field, reason}]}. 현재 결과는 바뀌지 않음"),
    "/api/admin/results/apply": ("미리보기한 업로드 반영", "{upload_id, result: '반영 완료' | '이미 반영됨', row_count}"),
    "/api/admin/results/current": ("현재 결과 목록", "{items[Pin·파일명·업로드 시각·기간·강좌·건수·이수율], total}"),
    "/api/admin/results/pins": ("사용한 Pin 이름 (추천 목록)", "[pin_name]"),
    "/api/admin/results/error-uploads": ("오류 업로드 내역", "{items[{upload_id, pin_name, file_name, uploaded_at, period_start, period_end, error_count}], total}"),
    "/api/admin/results/errors-csv": ("업로드 오류 행 CSV", "text/csv (UTF-8 BOM), 열 row, field, reason"),
    "/api/admin/raw/search": ("원본 데이터 조회", "{file, date_field, columns, items, total, page, size}"),
    "/api/admin/actions/list": ("조치 요청 목록", "{items[요청], total}"),
    "/api/admin/actions/transition": ("요청 상태 변경", "요청(version + 1, 처리자·시각·사유)"),
    "/api/admin/memos/list": ("운영 메모 목록", "{items[메모], total}"),
    "/api/admin/memos/create": ("운영 메모 등록", "201, 메모"),
    "/api/admin/memos/update": ("운영 메모 수정", "메모"),
    "/api/user/meta": ("필터용 기간·분야·강좌 목록", "{periods[{current_id, pin_name, 기간, as_of_at, uploaded_at, label}](최근 업로드 순), categories, courses, virtual_data}"),
    "/api/user/dashboard": ("대시보드", "{state: OK|NO_RESULT|NO_MATCH, period, kpi{completed_count, enrolled_count, completion_rate_pct, rate_label}, course_rates[], stages[]}"),
    "/api/user/courses": ("강좌 목록 (기준 100개)", "{state, period, items[강좌·건수·rate_label·has_result], total, page, size}"),
    "/api/user/courses/detail": ("강좌 상세", "분야·기간·건수·이수율(계산 불가) + memos[{stage, content, status}]"),
    "/api/user/compare": ("기간 비교", "{before, after: {period, completion_rate_pct, note}, diff_pp, last_observed_at}"),
    "/api/user/dropoff": ("단계 이탈률 비교", "{state, period, courses[{건수, before_start, before_midpoint, before_complete}]}"),
    "/api/user/requests/create": ("점검 요청 등록", "201, 요청(상태 접수)"),
    "/api/user/requests/list": ("내 점검 요청 목록", "{items[요청], total}"),
    "/api/user/requests/detail": ("내 점검 요청 상세", "요청(상태·처리자·처리 시각·처리 사유)"),
    "/api/user/requests/update": ("내 점검 요청 수정 (접수 상태만)", "요청. 접수가 아니거나 version 불일치면 409 NOT_EDITABLE"),
    "/api/user/requests/cancel": ("내 점검 요청 취소 (접수 상태만)", "요청(상태 취소). 접수가 아니거나 version 불일치면 409 NOT_EDITABLE"),
    "/api/user/filters/list": ("저장된 조회 조건", "[{id, name, conditions}]"),
    "/api/user/filters/save": ("조회 조건 저장 (같은 이름이면 덮어씀)", "{id, name, conditions}"),
    "/api/user/filters/delete": ("조회 조건 삭제", "{ok}"),
    "/api/health": ("서버 상태", "{status: ok}"),
}
EXTRA_ERRORS = {
    "/auth/login": [(401, "LOGIN_FAILED"), (403, "WRONG_SIDE")],
    "/auth/signup": [(409, "DUPLICATE_LOGIN_ID"), (409, "DUPLICATE_EMAIL")],
    "/me/update": [(409, "DUPLICATE_EMAIL")],
    "/api/admin/members/create": [(409, "DUPLICATE_LOGIN_ID"), (409, "DUPLICATE_EMAIL")],
    "/api/admin/members/update": [(409, "DUPLICATE_EMAIL")],
    "/api/admin/results/preview": [(400, "MISSING_HEADER")],
}
ERROR_CODES = [
    (400, "VALIDATION_ERROR", "형식·필수값 오류 (field에 항목 이름)"),
    (400, "INVALID_DATETIME / INVALID_DATE", "날짜·시간 형식 오류"),
    (400, "INVALID_LOGIN_ID · INVALID_PASSWORD · INVALID_EMAIL · INVALID_PHONE · INVALID_NAME · PASSWORD_MISMATCH", "회원 입력 형식 (T11)"),
    (400, "INVALID_FILE · MISSING_HEADER · FILE_TOO_LARGE · UPLOAD_HAS_ERRORS", "업로드 파일 오류"),
    (400, "PERIOD_LENGTH_MISMATCH · SAME_PERIOD · REASON_REQUIRED 등", "업무 규칙 위반"),
    (401, "AUTH_REQUIRED / LOGIN_FAILED", "미인증·세션 만료 / 로그인 실패(계정 상태 숨김)"),
    (403, "FORBIDDEN / WRONG_SIDE", "권한·위임 범위 밖, 비활성 메뉴 / 역할이 다른 프런트 로그인"),
    (404, "NOT_FOUND", "대상 없음 (남의 요청·조건도 404로 숨김)"),
    (409, "DUPLICATE_* · LAST_SUPER_ADMIN · INVALID_TRANSITION · VERSION_CONFLICT · ALREADY_PROCESSED · STALE_UPLOAD · CONCURRENT_APPLY", "중복·상태·버전 충돌"),
    (500, "SERVER_ERROR", "일반 안내 + trace_id (SQL·스택·토큰 비노출)"),
]
TAG_ORDER = ["user 인증·내 정보", "admin 인증·내 정보", "사용자 분석", "사용자 점검 요청·조회 조건", "관리자 회원 관리",
             "관리자 권한·메뉴 관리", "관리자 전처리 결과 관리", "관리자 별도 데이터 관리", "관리자 조치 요청·운영 메모", "공통"]
TAG_NAME = {"user 인증·내 정보": "사용자 인증·내 정보", "admin 인증·내 정보": "관리자 인증·내 정보"}


def _desc(path):
    if path in DESC:
        return DESC[path]
    for k, v in DESC.items():
        if k.startswith("/") and not k.startswith("/api") and path.endswith(k):
            return v
    return ("", "")


def _extra(path):
    for k, v in EXTRA_ERRORS.items():
        if path == k or (not k.startswith("/api") and path.endswith(k)):
            return v
    return []


def _tag(a):
    if a["path"].endswith("/menus/mine"):  # 메뉴 목록은 로그인 직후 쓰므로 인증 묶음에 둔다
        return "user 인증·내 정보" if a["path"].startswith("/api/user") else "admin 인증·내 정보"
    return a["tag"]


def build_api():
    d = new_doc("API 명세서", "경로 · 메서드 · 입력·출력 · 인증 · 권한 · 오류 코드 (FastAPI /docs와 같은 내용)")
    d.add_heading("1. 공통", 1)
    bullet(d, "기본 주소 ", ("http://localhost:8000", True), " · 메서드는 모두 ", ("POST", True), "(JSON 본문, 업로드만 multipart). /docs·/openapi.json만 GET.")
    bullet(d, "인증: 로그인 성공 시 HttpOnly·SameSite=Lax 쿠키. 사용자 쪽 u_access·u_refresh, 관리자 쪽 a_access·a_refresh (Path=/api). 프런트는 credentials: \"include\".")
    bullet(d, "액세스 8시간(요청마다 연장), 만료 시 리프레시(24시간)로 서버가 자동 재발급하고 리프레시도 새로 발급. 둘 다 만료면 401.")
    bullet(d, "권한: 표의 '권한'은 require_permission(메뉴/기능). 최고 관리자는 항상 통과. 비활성 메뉴는 403.")
    bullet(d, "모든 API는 입력 형식 오류 시 400, 로그인 필요한 API는 401, 권한 API는 403을 공통으로 반환한다(표에는 그 밖의 오류만 적음).")
    bullet(d, "날짜·시간 입출력 ", ("YYYY-MM-DD HH:mm:ss", True), "(KST). 목록은 page(1~)·size(1~100, 기본 20).")
    d.add_heading("1.1 오류 응답", 2)
    para(d, "형식: ", ("{\"code\": \"...\", \"message\": \"...\", \"field\": \"...\"}", True), " (업로드 헤더 오류는 row 포함). 입력 원문·비밀번호는 넣지 않는다.")
    table(d, ["상태", "code", "의미"], ERROR_CODES, [1.4, 9, 6.6], size=8.5)
    d.add_heading("1.2 API 목록", 2)
    apis = SPEC["apis"]
    table(d, ["경로", "설명", "인증", "권한"], [(a["path"], _desc(a["path"])[0], a["auth"], a["permission"] or "-") for a in apis],
          [6.8, 5.5, 1.7, 3.0], size=8)

    d.add_heading("2. API 상세", 1)
    n = 0
    for tag in TAG_ORDER:
        group = [a for a in apis if _tag(a) == tag]
        if not group:
            continue
        n += 1
        d.add_heading(f"2.{n} {TAG_NAME.get(tag, tag)}", 2)
        for a in group:
            title, resp = _desc(a["path"])
            d.add_heading(f"POST {a['path']} — {title}", 3)
            info = [("인증", a["auth"]), ("권한", a["permission"] or "-"), ("요청 형식", a["content_type"] or "본문 없음"),
                    ("성공", f"{a['status']} · {resp}")]
            errs = sorted(set(map(tuple, a["errors"])) | set(_extra(a["path"])))
            info.append(("오류", ", ".join(f"{s} {c}" for s, c in errs) or "공통 오류만"))
            table(d, ["항목", "내용"], info, [2.5, 14.5], size=8.5)
            if a["fields"]:
                table(d, ["입력", "형식", "필수", "제한·기본"],
                      [(f["name"], f["type"], "예" if f["required"] else "", f["limits"]) for f in a["fields"]],
                      [4, 6, 1.5, 5.5], size=8.5)
    d.save(HERE / "API_명세서.docx")


# ---------- 3. 테이블 정의서 ----------
TABLE_DESC = {
    "users": "회원 (비밀번호는 구술에 따라 해시 없이 저장, 응답·로그 비노출)",
    "auth_tokens": "액세스·리프레시 토큰 (해시 없음, 폐기 시각 기록)",
    "menus": "메뉴 (사용자/관리자 구분, 이름·순서·활성)",
    "role_permissions": "역할별 메뉴·기능 권한",
    "delegations": "관리자별 위임 범위 (하위 역할·메뉴·기능)",
    "permission_history": "권한·메뉴·위임 변경 이력",
    "member_history": "회원 관리 작업 이력 (대상·작업자·시각)",
    "uploads": "Excel 업로드 메타데이터 (파일은 반영 성공 후 이전 것 삭제)",
    "upload_errors": "업로드 검증 오류 행 (오류 CSV 출처, 보관 기간 없이 계속 보관, T01)",
    "current_results": "현재 결과 (Pin + 결과 종류 + 등록 기간 단위 1건)",
    "progress_rows": "현재 결과의 강좌별 집계 행 (course_progress 헤더)",
    "inspection_requests": "점검 요청 / 조치 요청 (version 낙관적 잠금)",
    "memos": "강좌·단계별 운영 메모",
    "saved_filters": "사용자별 저장 조회 조건",
    "raw_courses": "원본 master.csv (강좌 기준 목록)",
    "raw_enrollments": "원본 enrollments.csv",
    "raw_learning_events": "원본 learning_events.csv (갱신 파일 제외)",
    "raw_learning_event_updates": "갱신 파일 learning_events_update.csv (마지막 관측 시각 계산용, T08)",
    "raw_load_errors": "원본 적재 오류 행 (화면 표시 안 함)",
}
COL_DESC = {
    "id": "일련번호", "login_id": "아이디(소문자)", "display_name": "표시 이름", "email": "이메일", "email_key": "소문자 이메일(대소문자 무시 고유)",
    "phone": "휴대전화(숫자)", "password": "비밀번호", "role": "역할 SUPER/MIDDLE/GENERAL/USER", "is_active": "활성 여부", "deleted_at": "삭제 시각(소프트 딜리트, 없으면 NULL)",
    "signup_source": "등록 경로 SELF/ADMIN/SEED", "created_at": "생성 시각", "updated_at": "수정 시각", "token": "토큰 값",
    "user_id": "회원", "kind": "access / refresh", "side": "user / admin", "expires_at": "만료 시각", "revoked_at": "폐기 시각",
    "code": "메뉴 코드", "name": "이름", "sort_order": "순서", "menu_code": "메뉴", "action": "기능 view/create/update/download/apply(위임은 menu 포함)",
    "grantee_id": "위임받는 관리자", "sub_role": "하위 역할", "is_valid": "유효 여부", "created_by": "작성자", "target": "대상(역할·위임·메뉴)",
    "change": "GRANT/REVOKE/DELEGATE/UNDELEGATE/MENU_ON/MENU_OFF", "changed_by": "변경자", "changed_at": "변경 시각",
    "target_id": "대상 회원", "actor_id": "작업자", "detail": "내용", "at": "시각", "result_type": "결과 종류(course_progress)",
    "pin_name": "출력 Pin 이름", "file_name": "원본 파일명", "stored_path": "저장 경로(교체 후 비움)",
    "status": "상태", "period_start": "등록 기간 시작(포함)", "period_end": "등록 기간 종료(미포함)", "as_of_at": "판정 시각",
    "row_count": "행 수", "content_key": "행 내용 해시(같은 내용 판정)", "uploaded_by": "업로드한 관리자", "uploaded_at": "업로드 시각",
    "applied_at": "반영 시각", "upload_id": "업로드", "row_no": "행 번호", "field": "열", "reason": "사유", "current_id": "현재 결과",
    "category_id": "교육 분야 ID", "category_name": "교육 분야명", "course_id": "강좌 ID", "course_name": "강좌명",
    "enrolled_count": "유효 등록 수", "started_count": "시작 도달 수", "midpoint_count": "중간 도달 수", "completed_count": "완료 도달 수",
    "completion_rate_pct": "이수율(%), 등록 0이면 NULL", "stage": "단계 START/MIDPOINT/COMPLETE", "handler_id": "처리자",
    "handled_at": "처리 시각", "handle_reason": "처리 사유", "version": "버전(낙관적 잠금)", "content": "메모", "assignee_id": "담당 관리자",
    "conditions": "조건(JSON)", "required_stages": "필수 단계", "enrollment_id": "등록 ID", "learner_id": "학습자 ID",
    "enrolled_at": "등록 시각", "event_id": "이벤트 ID", "event_at": "이벤트 시각", "source_file": "원본 파일명", "loaded_at": "적재 시각",
    "raw_line": "원본 행",
}
COL_OVERRIDE = {
    ("uploads", "status"): "PREVIEW/INVALID/APPLIED/SAME/REPLACED", ("inspection_requests", "status"): "접수/검토 중/완료/보류",
    ("memos", "status"): "접수/진행 중/완료", ("member_history", "action"): "작업 CREATE/UPDATE/STATUS/ROLE",
    ("upload_errors", "row_no"): "Excel 행 번호", ("raw_load_errors", "row_no"): "CSV 행 번호",
}


def build_tables():
    d = new_doc("테이블 정의서", "DB · 테이블 · 컬럼 · 자료형 · 필수 · PK · FK (SQLAlchemy 모델에서 추출)")
    d.add_heading("1. 개요", 1)
    bullet(d, "MariaDB 10.11.20, utf8mb4_unicode_ci. ", ("edu_app", True), "(앱, Alembic 마이그레이션) / ", ("edu_raw", True), "(원본, load_raw.py가 생성·적재, 앱 계정은 SELECT만).")
    bullet(d, "날짜·시간은 KST 초 단위 DATETIME, 연결마다 SET time_zone = '+09:00'.")
    table(d, ["DB", "테이블", "설명"], [(t["db"], t["name"], TABLE_DESC.get(t["name"], "")) for t in SPEC["tables"]], [2.2, 4, 10.8])
    d.add_heading("2. 테이블 상세", 1)
    for i, t in enumerate(SPEC["tables"], 1):
        d.add_heading(f"2.{i} {t['db']}.{t['name']} — {TABLE_DESC.get(t['name'], '')}", 2)
        rows = []
        for c in t["columns"]:
            desc = COL_OVERRIDE.get((t["name"], c["name"])) or COL_DESC.get(c["name"], "")
            keys = " ".join(k for k, on in (("UQ", c["unique"]), ("IDX", c["index"])) if on)
            rows.append((("PK",) if c["pk"] else "", c["name"], c["type"], "" if c["nullable"] else "예", c["fk"], keys, desc))
        table(d, ["PK", "컬럼", "자료형", "필수", "FK", "고유·인덱스", "설명"], rows, [1, 3.2, 2.6, 1.1, 3.2, 1.9, 4], size=8)
        if t["unique_together"]:
            para(d, "복합 고유: ", (" / ".join("(" + ", ".join(u) + ")" for u in t["unique_together"]), True))
    d.save(HERE / "테이블_정의서.docx")


# ---------- 4. 아키텍처 구성도 ----------
def build_arch():
    d = new_doc("아키텍처 구성도", "브라우저 – 프런트 – FastAPI – MariaDB, SYNCBOX → 웹 데이터 흐름")
    d.add_picture(str(HERE / "아키텍처_구성도.png"), width=Cm(17))
    d.add_heading("1. 구성 요소", 1)
    table(d, ["구성", "기술", "역할"], [
        ("사용자 프런트", "React 19 + Vite, :5173", "대시보드·강좌 목록/상세·기간 비교·이탈률·점검 요청·내 정보. 조건은 URL에 두어 뒤로 가기 시 복원"),
        ("관리자 프런트", "React 19 + Vite, :5174", "회원·권한/메뉴/위임·전처리 결과·별도 데이터·조치 요청·운영 메모"),
        ("백엔드", "Python 3.13, FastAPI, Pydantic v2, :8000", "인증·권한 검사, Excel 검증·반영(openpyxl), 집계 조회. 오류는 400/401/403/404/409 계약"),
        ("앱 DB", "MariaDB edu_app, SQLAlchemy 2 + PyMySQL, Alembic", "회원·토큰·권한·업로드·현재 결과·요청·메모·조회 조건"),
        ("원본 DB", "MariaDB edu_raw", "원본 CSV 3개(적재 스크립트), 강좌 기준 목록·Excel 검증 기준·마지막 관측 시각. 앱은 SELECT만"),
        ("SYNCBOX", "LIBRARY · PROJECT · Pin · REPORT", "원본 정제·집계 → course_progress.csv → xlsx"),
    ], [3, 5, 9])
    d.add_heading("2. 데이터 흐름", 1)
    for s in [
        "원본 CSV 3개를 SYNCBOX LIBRARY에 등록하고 PROJECT에서 정제·집계한다. 첫 결과 확인 뒤 갱신 CSV를 추가해 11-30 14:00:00 결과를 만든다.",
        "출력 Pin course_progress를 CSV로 내보내고 syncbox/csv_to_xlsx.py로 result 시트 xlsx를 만든다(기간마다 1개).",
        "관리자가 전처리 결과 관리에서 Pin 이름과 xlsx를 올린다 → 서버가 전체 행을 검사해 미리보기(오류는 DB에 보관, 오류 업로드 내역에서 CSV로 내려받음) → 반영하면 Pin+종류+기간 단위로 현재 결과를 한 트랜잭션으로 교체한다.",
        "사용자는 현재 결과(edu_app)를 대시보드·목록·비교로 본다. 강좌 기준 100개와 마지막 관측 시각(갱신 파일 포함 최대 event_at)은 edu_raw에서 읽는다.",
        "원본 CSV는 별도로 load_raw.py로 edu_raw에 적재하고(갱신 CSV는 별도 테이블), 관리자 별도 데이터 관리에서 조회만 한다. 다시 적재해도 반영된 Excel 결과는 그대로다.",
    ]:
        bullet(d, s)
    d.add_heading("3. 보안·통신", 1)
    bullet(d, "CORS 허용 출처 http://localhost:5173, http://localhost:5174, allow_credentials=True, 메서드 GET·POST, 헤더 Content-Type.")
    bullet(d, "토큰은 HttpOnly 쿠키로만 주고받는다(본문·localStorage 없음). 사용자/관리자 쿠키·API 경로를 나눠 서로의 화면·API를 막는다.")
    bullet(d, "DB 계정 분리: 앱 계정(edu_app 전체, edu_raw SELECT), 적재 계정(edu_raw 전체). 접속 정보는 backend/.env(Git 제외), 예시는 .env.example.")
    d.save(HERE / "아키텍처_구성도.docx")


if __name__ == "__main__":
    build_requirements()
    build_api()
    build_tables()
    build_arch()
    print("저장:", ", ".join(p.name for p in sorted(HERE.glob("*.docx"))))

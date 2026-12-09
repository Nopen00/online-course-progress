"""아키텍처 구성도 PNG 생성 (PyMuPDF). 사용: python docs/제출/diagram.py"""
from pathlib import Path

import fitz

HERE = Path(__file__).resolve().parent
FONT = "C:/Windows/Fonts/malgun.ttf"
FONT_B = "C:/Windows/Fonts/malgunbd.ttf"
ACCENT, TEXT, BG, LINE = (0.427, 0.157, 0.851), (0.141, 0.102, 0.271), (0.961, 0.953, 1.0), (0.80, 0.76, 0.95)
W, H = 1200, 715

doc = fitz.open()
page = doc.new_page(width=W, height=H)
page.insert_font(fontname="mg", fontfile=FONT)
page.insert_font(fontname="mgb", fontfile=FONT_B)
page.draw_rect(page.rect, fill=(1, 1, 1), color=None)


def box(x, y, w, h, title, lines=(), fill=BG, border=ACCENT):
    page.draw_rect(fitz.Rect(x, y, x + w, y + h), color=border, fill=fill, width=2, radius=0.08)
    page.insert_text((x + 12, y + 26), title, fontname="mgb", fontsize=15, color=TEXT)
    for i, t in enumerate(lines):
        page.insert_text((x + 12, y + 50 + i * 19), t, fontname="mg", fontsize=11.5, color=TEXT)


def arrow(x1, y1, x2, y2, label="", dx=6, dy=-6):
    page.draw_line((x1, y1), (x2, y2), color=ACCENT, width=2)
    import math
    a = math.atan2(y2 - y1, x2 - x1)
    for s in (-0.45, 0.45):
        page.draw_line((x2, y2), (x2 - 12 * math.cos(a + s), y2 - 12 * math.sin(a + s)), color=ACCENT, width=2)
    if label:
        page.insert_text(((x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy), label, fontname="mg", fontsize=10.5, color=ACCENT)


page.insert_text((30, 40), "온라인 강좌 수강 진도 분석 · 아키텍처 구성도", fontname="mgb", fontsize=20, color=TEXT)

# 1행: 브라우저 → 프런트 → FastAPI → MariaDB
box(30, 80, 200, 150, "브라우저", ["수강 운영 담당자(사용자)", "관리자", "쿠키: HttpOnly, SameSite=Lax"])
box(300, 70, 230, 80, "사용자 프런트 :5173", ["React + Vite (대시보드·목록·비교)"])
box(300, 165, 230, 80, "관리자 프런트 :5174", ["React + Vite (회원·권한·업로드)"])
box(600, 70, 260, 175, "FastAPI :8000", ["/api/user/… (쿠키 u_access·u_refresh)", "/api/admin/… (쿠키 a_access·a_refresh)",
                                              "인증·require_permission(메뉴, 기능)", "Pydantic v2 검증 → 400 {code,message,field}",
                                              "openpyxl Excel 검사·반영", "SQLAlchemy 2 + PyMySQL"])
box(930, 70, 240, 175, "MariaDB 10.11 :3306", ["edu_app (앱, 읽기·쓰기)", "  회원·토큰·권한·업로드·결과", "  요청·메모·조회 조건",
                                                    "edu_raw (원본, 앱은 SELECT만)", "  raw_courses·enrollments", "  raw_learning_events·오류"])
arrow(230, 130, 300, 110)
arrow(230, 180, 300, 205)
arrow(530, 110, 600, 120)
arrow(530, 205, 600, 195)
arrow(860, 157, 930, 157)

# 2행: SYNCBOX 데이터 흐름
page.insert_text((30, 300), "데이터 흐름", fontname="mgb", fontsize=17, color=TEXT)
box(30, 320, 190, 120, "원본 CSV 3개", ["master.csv", "enrollments.csv", "learning_events.csv", "(+ 갱신 CSV: 웹은 관측 시각만)"])
box(280, 320, 250, 120, "SYNCBOX", ["LIBRARY 등록 → PROJECT 정제·집계", "출력 Pin course_progress", "REPORT (강좌별 이수율)"])
box(590, 320, 220, 120, "course_progress.xlsx", ["CSV → xlsx (result 시트)", "기간마다 1개 (최소 3개)", "syncbox/csv_to_xlsx.py"])
box(870, 320, 300, 120, "관리자 전처리 결과 관리", ["미리보기: 전체 행 검사·오류 보관", "반영: Pin+종류+기간 단위 교체", "(한 트랜잭션, 같은 내용 = 이미 반영됨)"])
arrow(220, 380, 280, 380)
arrow(530, 380, 590, 380)
arrow(810, 380, 870, 380)
arrow(1020, 440, 1020, 500)
box(870, 500, 300, 90, "edu_app 현재 결과", ["current_results · progress_rows", "→ 사용자 대시보드·목록·비교"])
box(30, 500, 260, 90, "load_raw.py (적재 스크립트)", ["원본 CSV 3개 → edu_raw", "형식·중복 오류 행 → raw_load_errors"])
arrow(125, 440, 125, 500)
box(350, 500, 300, 90, "edu_raw (원본 DB)", ["관리자 별도 데이터 관리(조회만)", "강좌 기준 목록·Excel 검증·마지막 관측 시각"])
arrow(290, 545, 350, 545)

page.insert_text((30, 640), "· 모든 API는 POST(조회·다운로드 포함), /docs·/openapi.json만 GET. 날짜·시간은 KST 'YYYY-MM-DD HH:mm:ss' 문자열.",
                 fontname="mg", fontsize=12, color=TEXT)
page.insert_text((30, 665), "· 사용자↔관리자 화면·API는 서로 차단(다른 쪽 API는 401/403). 비밀번호·토큰은 응답·화면·로그에 내보내지 않음.",
                 fontname="mg", fontsize=12, color=TEXT)
page.insert_text((30, 690), "· 프런트→FastAPI: POST + credentials(쿠키). FastAPI→MariaDB: 연결마다 SET time_zone = '+09:00'. 표시 수치는 교육용 가상 데이터.", fontname="mg", fontsize=12, color=TEXT)

page.get_pixmap(dpi=144).save(HERE / "아키텍처_구성도.png")
print("저장:", HERE / "아키텍처_구성도.png")

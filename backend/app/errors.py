import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

log = logging.getLogger("app")


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str, field: str | None = None, row: int | None = None):
        self.status, self.code, self.message, self.field, self.row = status, code, message, field, row


def bad(code: str, message: str, field: str | None = None) -> AppError:
    return AppError(400, code, message, field)


def _body(code, message, field=None, row=None):
    body = {"code": code, "message": message, "field": field}
    if row is not None:
        body["row"] = row
    return body


def install(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(_: Request, e: AppError):
        return JSONResponse(_body(e.code, e.message, e.field, e.row), status_code=e.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, e: RequestValidationError):
        err = e.errors()[0]
        loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "form")]
        code = err["type"] if err["type"].isupper() else "VALIDATION_ERROR"
        msg = "필수 입력값입니다." if err["type"] == "missing" else err.get("msg", "입력값이 올바르지 않습니다.")
        # 입력 원문(input)은 비밀번호가 섞일 수 있어 응답에 넣지 않는다.
        return JSONResponse(_body(code, msg, ".".join(loc) or None), status_code=400)

    @app.exception_handler(Exception)
    async def server_error(_: Request, e: Exception):
        trace_id = uuid.uuid4().hex[:12]
        log.exception("server error trace_id=%s", trace_id)
        return JSONResponse({"code": "SERVER_ERROR", "message": "서버 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.", "trace_id": trace_id}, status_code=500)

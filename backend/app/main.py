from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import errors
from app.config import settings
from app.routers import auth, members, permissions, rawdata, requests, results, user

app = FastAPI(title="온라인 강좌 수강 진도 분석 API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
errors.install(app)
for side in ("user", "admin"):
    app.include_router(auth.build(side))
app.include_router(members.r)
app.include_router(permissions.r)
app.include_router(results.r)
app.include_router(user.r)
app.include_router(rawdata.r)
app.include_router(requests.user_r)
app.include_router(requests.admin_r)


@app.post("/api/health", tags=["공통"])
def health():
    return {"status": "ok"}

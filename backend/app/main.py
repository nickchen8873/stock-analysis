from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import presets, screener

app = FastAPI(title="Stock Analysis API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5300",
        "http://127.0.0.1:5300",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(screener.router)
app.include_router(presets.router)


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}

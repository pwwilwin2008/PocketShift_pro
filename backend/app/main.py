import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

load_dotenv()

from .database import engine, Base, SessionLocal
from .schemas import TranslateRequest
from .ai_translator import SUPPORTED_26_LANGUAGES, translate_batch_with_ai
from .routers import auth_router, payments_router, shifts_router, rtc_router
from .seed_data import seed_demo_data

Base.metadata.create_all(bind=engine)

with SessionLocal() as _db:
    seed_demo_data(_db)

app = FastAPI(title="PocketShift Pro v23 API", version="23.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(payments_router.router)
app.include_router(shifts_router.router)
app.include_router(rtc_router.router)

@app.get("/api/health")
def health_check():
    return {"status": "ok", "version": "23.0.0"}

@app.get("/api/languages")
def get_supported_languages():
    return {"languages": SUPPORTED_26_LANGUAGES}

@app.post("/api/translate")
async def translate_ui(payload: TranslateRequest):
    translations = await translate_batch_with_ai(payload.texts, payload.target_lang)
    return {"target_lang": payload.target_lang, "translations": translations}

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
landing_dir = os.path.join(BASE_DIR, "web_landing")
student_dir = os.path.join(BASE_DIR, "student_app")
shopkeeper_dir = os.path.join(BASE_DIR, "shopkeeper_app")

if os.path.isdir(student_dir):
    app.mount("/student", StaticFiles(directory=student_dir, html=True), name="student_app")
if os.path.isdir(shopkeeper_dir):
    app.mount("/shopkeeper", StaticFiles(directory=shopkeeper_dir, html=True), name="shopkeeper_app")
if os.path.isdir(landing_dir):
    app.mount("/", StaticFiles(directory=landing_dir, html=True), name="web_landing")

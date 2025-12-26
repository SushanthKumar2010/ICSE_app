from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai

from .config import GEMINI_API_KEY, ALLOWED_CLASSES, ALLOWED_SUBJECTS, CHAPTERS
from .prompts import build_prompt


# -------- Gemini client setup --------

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY not set in environment")

# Official Gemini Python SDK client[web:126][web:134]
client = genai.Client(api_key=GEMINI_API_KEY)

# Pick a model that actually has Free Tier quota in your project.
# Check in AI Studio → Usage & rate limits table (for example gemini-2.5-flash-lite).[file:1][web:147][web:151]
GEMINI_MODEL_NAME = "gemini-2.5-flash-lite"


# -------- FastAPI app --------

app = FastAPI(title="ICSE AI Tutor - Class 10 (Gemini)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -------- Pydantic models --------

class AskRequest(BaseModel):
    class_level: str
    subject: str
    chapter: str
    question: str


class AskResponse(BaseModel):
    answer: str
    meta: dict


# -------- Routes --------

@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/ask", response_model=AskResponse)
async def ask_icse_ai(payload: AskRequest):
    # 1. Validate inputs
    if payload.class_level not in ALLOWED_CLASSES:
        raise HTTPException(status_code=400, detail="Only Class 10 supported in v1.")

    if payload.subject not in ALLOWED_SUBJECTS:
        raise HTTPException(status_code=400, detail="Subject not supported in v1.")

    if payload.chapter not in CHAPTERS.get(payload.subject, []):
        raise HTTPException(status_code=400, detail="Chapter not supported for this subject.")

    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    # 2. Build ICSE-focused prompt
    prompt = build_prompt(
        class_level=payload.class_level,
        subject=payload.subject,
        chapter=payload.chapter,
        question=payload.question,
    )

    # 3. Call Gemini
    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL_NAME,  # e.g., gemini-2.5-flash-lite with free quota[web:148][file:1]
            contents=prompt,
        )
        answer = (response.text or "").strip()
        if not answer:
            raise HTTPException(status_code=500, detail="Empty response from Gemini.")
    except Exception as e:
        # 429 RESOURCE_EXHAUSTED etc. will appear here if you exceed limits.[file:1]
        raise HTTPException(status_code=500, detail=f"Gemini error: {str(e)}")

    # 4. Return answer
    return AskResponse(
        answer=answer,
        meta={
            "class_level": payload.class_level,
            "subject": payload.subject,
            "chapter": payload.chapter,
        },
    )

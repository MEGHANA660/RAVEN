from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from transformers import pipeline, AutoTokenizer
from supabase import create_client, Client
from dotenv import load_dotenv
from pathlib import Path
from typing import Optional, List
import os
import time

# -------------------------
# Load config from .env
# -------------------------
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

MODEL_NAME = os.getenv("MODEL_NAME", "facebook/bart-large-cnn")
MAX_INPUT_CHARS = int(os.getenv("MAX_INPUT_CHARS", "8000"))
CHUNK_TOKENS = int(os.getenv("CHUNK_TOKENS", "900"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))
SUM_MIN_TOKENS = int(os.getenv("SUM_MIN_TOKENS", "30"))
SUM_MAX_TOKENS = int(os.getenv("SUM_MAX_TOKENS", "130"))

# -------------------------
# App + model init
# -------------------------
app = FastAPI(title="AI Text Summarizer", version="1.0.0")

summarizer = None
tokenizer = None


@app.on_event("startup")
def load_model():
    global summarizer, tokenizer
    t0 = time.time()
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    summarizer = pipeline("summarization", model=MODEL_NAME)
    dt = time.time() - t0
    print(f"[startup] Loaded model '{MODEL_NAME}' in {dt:.2f}s")


# -------------------------
# Schemas
# -------------------------
class SummarizeRequest(BaseModel):
    text: str = Field(..., description="Raw input text to summarize")
    min_tokens: Optional[int] = Field(None)
    max_tokens: Optional[int] = Field(None)


class SummarizeResponse(BaseModel):
    summary: str
    chunks: int
    elapsed_ms: int


class NoteIn(BaseModel):
    note: str


# -------------------------
# Helpers
# -------------------------
def _validate_text(text: str) -> str:
    text = text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Text cannot be empty")
    if len(text) > MAX_INPUT_CHARS:
        raise HTTPException(status_code=413, detail="Input too long")
    return text


def _chunk_tokens(tokens: List[int], chunk_size: int, overlap: int) -> List[List[int]]:
    chunks = []
    i = 0
    step = max(1, chunk_size - overlap)
    while i < len(tokens):
        chunk = tokens[i:i + chunk_size]
        chunks.append(chunk)
        if i + chunk_size >= len(tokens):
            break
        i += step
    return chunks


def _summarize_block(text: str, min_toks: int, max_toks: int) -> str:
    result = summarizer(
        text,
        max_length=max_toks,
        min_length=min_toks,
        do_sample=False,
        truncation=True
    )
    return result[0]["summary_text"]


# -------------------------
# Routes
# -------------------------
@app.get("/")
def root():
    return {"message": "Backend running successfully 🚀"}


@app.post("/summarize", response_model=SummarizeResponse)
def summarize(req: SummarizeRequest):
    t0 = time.time()
    text = _validate_text(req.text)
    min_toks = req.min_tokens or SUM_MIN_TOKENS
    max_toks = req.max_tokens or SUM_MAX_TOKENS

    enc = tokenizer(text, return_tensors=None, truncation=False)
    input_ids = enc["input_ids"]

    if len(input_ids) <= CHUNK_TOKENS:
        summary = _summarize_block(text, min_toks, max_toks)
        chunks = 1
    else:
        chunk_ids_list = _chunk_tokens(input_ids, CHUNK_TOKENS, CHUNK_OVERLAP)
        summaries = []
        for ids in chunk_ids_list:
            chunk_text = tokenizer.decode(ids, skip_special_tokens=True)
            summaries.append(_summarize_block(chunk_text, min_toks, max_toks))
        combined = " ".join(summaries)
        summary = _summarize_block(combined, min_toks, max_toks)
        chunks = len(chunk_ids_list)

    elapsed = int((time.time() - t0) * 1000)
    return SummarizeResponse(summary=summary, chunks=chunks, elapsed_ms=elapsed)


@app.post("/save_summary")
def save_summary(req: SummarizeResponse):
    """
    Saves the generated summary to Supabase
    """
    try:
        data = {
            "summary_text": req.summary,
            "chunks": req.chunks,
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        supabase.table("summaries").insert(data).execute()
        return {"message": "Summary saved successfully!"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database insert failed: {str(e)}")


@app.post("/add_note")
def add_note(note: NoteIn):
    try:
        response = supabase.table("summaries").insert({"note": note.note}).execute()
        return {"message": "Note added successfully", "data": response.data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/get_notes")
def get_notes():
    try:
        response = supabase.table("summaries").select("*").execute()
        return {"notes": response.data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

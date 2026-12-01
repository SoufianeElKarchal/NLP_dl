import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

BASE = Path(__file__).resolve().parent.parent
RESULTS = BASE / "results_junior"


@asynccontextmanager
async def lifespan(app):
    state = app.state
    state.engine = None
    state.error = None
    state.data = Path(os.environ.get("SUMMARY_DATA_DIR", BASE / "mockups"))
    state.checkpoint = None
    try:
        from model_inference import Summarizer
        if "SUMMARY_CHECKPOINT" in os.environ:
            state.checkpoint = Path(os.environ["SUMMARY_CHECKPOINT"])
        else:
            name = (RESULTS / "current_run.txt").read_text(encoding="utf-8").strip()
            state.checkpoint = RESULTS / name / "best_model.pt"
        state.engine = Summarizer(state.data, state.checkpoint)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, ImportError) as error:
        state.error = str(error)
    yield


app = FastAPI(title="Résumé automatique arabe", lifespan=lifespan)


class SummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=50000)


class SummaryResponse(BaseModel):
    summary: str


@app.get("/health")
def health():
    state = app.state
    files = {
        "vocabulary": (state.data / "vocabulary.json").is_file(),
        "embeddings": (state.data / "embeddings.npy").is_file(),
        "checkpoint": state.checkpoint is not None and state.checkpoint.is_file(),
    }
    return {"files": files, "files_ready": all(files.values()),
            "model_loaded": state.engine is not None, "error": state.error}


def get_engine():
    if app.state.engine is None:
        raise HTTPException(status_code=503, detail=app.state.error or "Modèle indisponible.")
    return app.state.engine


@app.post("/summarize", response_model=SummaryResponse)
def summarize(request: SummaryRequest):
    engine = get_engine()
    try:
        return {"summary": engine.summarize(request.text)}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.post("/preprocess")
def inspect_text(request: SummaryRequest):
    engine = get_engine()
    from preprocessing import preprocess
    try:
        return preprocess(request.text, engine.lexicon)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

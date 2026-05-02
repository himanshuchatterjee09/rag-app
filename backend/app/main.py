from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse, FileResponse, HTMLResponse, Response
from contextlib import asynccontextmanager
import logging
import os

from app.models import (
    QueryRequest, QueryResponse, IndexRequest, IndexResponse, HealthResponse
)
from app.services.search_service import SearchService
from app.services.llm_service import LLMService
from app.config import settings

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

search_service = SearchService()
llm_service = LLMService()


@asynccontextmanager
async def lifespan(app: FastAPI):
    for route in app.routes:
        logger.info("Registered route: %s %s", getattr(route, "methods", "MOUNT"), getattr(route, "path", ""))
    search_service.ensure_index_exists()
    logger.info("Azure AI Search index ready")
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="RAG service powered by Azure AI Search + Claude",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
def health_check():
    return HealthResponse(status="healthy")


@app.post("/api/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    sources = search_service.search(request.question, request.top_k)

    if not sources:
        return QueryResponse(
            answer="No relevant documents found for your question.",
            sources=[],
            model=settings.claude_model,
        )

    if request.stream:
        def event_stream():
            for chunk in llm_service.stream_answer(request.question, sources):
                yield f"data: {chunk}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    try:
        answer = llm_service.generate_answer(request.question, sources)
    except Exception as e:
        logger.error("LLM error: %s", e)
        raise HTTPException(status_code=502, detail="LLM service error")

    return QueryResponse(answer=answer, sources=sources, model=settings.claude_model)


@app.post("/api/index", response_model=IndexResponse)
async def index_documents(request: IndexRequest):
    try:
        search_service.index_documents(request.documents)
        return IndexResponse(
            message="Documents indexed successfully",
            indexed_count=len(request.documents),
        )
    except Exception as e:
        logger.error("Index error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


# Serve the frontend — must be last
from pathlib import Path

_FRONTEND = Path(__file__).resolve().parent.parent.parent / "frontend"
logger.info("Frontend dir: %s — exists: %s", _FRONTEND, _FRONTEND.is_dir())


@app.get("/", response_class=HTMLResponse, include_in_schema=True)
def serve_index():
    logger.info("serve_index called, path=%s exists=%s", _FRONTEND / "index.html", (_FRONTEND / "index.html").exists())
    try:
        content = (_FRONTEND / "index.html").read_text(encoding="utf-8")
        logger.info("Read %d bytes", len(content))
        return HTMLResponse(content=content)
    except Exception as e:
        logger.error("serve_index error: %s", e)
        raise


@app.get("/style.css", include_in_schema=False)
def serve_css():
    return Response(content=(_FRONTEND / "style.css").read_text(encoding="utf-8"), media_type="text/css")


@app.get("/app.js", include_in_schema=False)
def serve_js():
    return Response(content=(_FRONTEND / "app.js").read_text(encoding="utf-8"), media_type="application/javascript")

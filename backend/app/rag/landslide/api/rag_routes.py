from fastapi import APIRouter
from backend.app.rag.landslide.schemas.rag_schemas import RagRequest, RagResponse
from backend.app.rag.landslide.engine.rag_engine import process_question

router = APIRouter(
    prefix="/api/v1/rag/landslide",
    tags=["Landslide RAG Chatbot"]
)

@router.post("/ask", response_model=RagResponse)
def ask_chatbot(request: RagRequest):
    answer = process_question(request.question)
    return RagResponse(question=request.question, answer=answer)
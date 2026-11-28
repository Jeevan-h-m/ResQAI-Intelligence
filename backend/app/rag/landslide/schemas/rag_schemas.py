from pydantic import BaseModel, Field
from typing import List, Dict, Any

class RagRequest(BaseModel):
    question: str = Field(..., description="The natural language question from the user")

class RagResponse(BaseModel):
    question: str
    answer: str
    data: List[Dict[str, Any]] = Field(
        default=[], 
        description="The actual landslide records returned by the query, ready for mapping."
    )
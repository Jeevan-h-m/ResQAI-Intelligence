from pydantic import BaseModel, Field

class RagRequest(BaseModel):
    question: str = Field(..., description="The natural language question from the user")

class RagResponse(BaseModel):
    question: str
    answer: str
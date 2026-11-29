import os
from dotenv import load_dotenv
from google import genai

# Load the API key and Model from the .env file
load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
# Default to flash-lite if not found in .env
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite") 

# Initialize the client
client = genai.Client(api_key=GEMINI_API_KEY)

def generate_polished_answer(question: str, raw_answer: str, record_count: int) -> str:
    """
    Takes the pure RAG answer and uses Gemini to make it sound natural and professional.
    """
    if not GEMINI_API_KEY:
        print("WARNING: GEMINI_API_KEY is missing. Falling back to raw answer.")
        return raw_answer

    prompt = f"""
    You are ResQAI, a disaster intelligence assistant for the Karnataka government.
    The user asked: "{question}"
    
    Our database search found {record_count} records.
    The factual answer is: "{raw_answer}"
    
    Please rewrite the factual answer into a professional, helpful sentence. 
    Keep it brief. Do not make up any numbers or invent data.
    """

    try:
        # Using the model configured in .env (or the default)
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
        )
        return response.text
        
    except Exception as e:
        # If the AI fails (e.g., internet down, or 429 rate limit), 
        # we gracefully return the original pure Python answer instead of crashing!
        print(f"LLM Error (Falling back to basic answer): {e}")
        return raw_answer
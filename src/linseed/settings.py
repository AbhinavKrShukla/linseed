from langchain_groq import ChatGroq
from dotenv import load_dotenv
import os

# Load variables from .env file
load_dotenv()

DEFAULT_LLM_MODEL = ["llama-3.3-70b-versatile", "llama-3.1-8b-instant"]

GROQ_API_KEY = os.getenv('GORQ_API_KEY')

llm = ChatGroq(model=DEFAULT_LLM_MODEL[1], api_key=GROQ_API_KEY, temperature=0.3)
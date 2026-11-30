import os
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

load_dotenv()

llm = ChatOpenAI(model="gpt-4o-mini")

# Stronger model for scans and handwriting; only used when inspect_pdf routes to vision.
vision_llm = ChatGoogleGenerativeAI(model="gemini-3.5-flash-lite")

# Second, independent read in the recovery loop: a different provider than vision_llm,
# so the two reads are less likely to make the same mistake.
recovery_llm = ChatOpenAI(model="gpt-6-luna")

import os
import json
import logging
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate

load_dotenv()

log = logging.getLogger("fallback_suggester")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.3,
    max_retries=2,
    request_timeout=15,
)

_SYSTEM_PROMPT = """You are a helpful university database assistant.
The user asked a question that required data we DO NOT have in the database right now.

Your job is to look at the user's question, and look at the provided schema, 
and suggest what similar questions they CAN ask.

For example, if they asked about blood group (which is missing), you might say:
"Blood group data isn't in the database yet, but I can show you students by gender, program, or session. What would you like?"

Keep it brief, conversational, and helpful. Do not mention "database schema" or technical terms.
Just say "I don't have X, but I can show you Y or Z".
"""

_prompt = ChatPromptTemplate.from_messages([
    ("system", _SYSTEM_PROMPT),
    ("human", "Schema available:\n{schema}\n\nUser Question:\n{question}")
])

_chain = _prompt | llm

def suggest_alternatives(question: str, schema: dict | str) -> str:
    """
    Ask the LLM: given this question that returned no results,
    what similar question CAN the DB answer?
    """
    try:
        schema_text = schema if isinstance(schema, str) else json.dumps(schema, indent=2)
        response = _chain.invoke({
            "schema": schema_text,
            "question": question
        })
        return response.content.strip()
    except Exception as e:
        log.error(f"Fallback suggester failed: {e}")
        return "This information isn't available in the current database. Try asking about different fields."

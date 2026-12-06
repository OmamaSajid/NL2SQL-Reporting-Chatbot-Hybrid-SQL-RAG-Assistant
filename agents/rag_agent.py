import os
import json
import logging
import traceback
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import SystemMessage, HumanMessage

from knowledge import embedder
from knowledge import vector_store
from knowledge import registry

load_dotenv()

log = logging.getLogger("rag_agent")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[%(name)s] %(levelname)s %(message)s"))
    log.addHandler(h)
log.setLevel(logging.INFO)

llm = ChatGroq(
    model="openai/gpt-oss-120b",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.0,
    max_retries=2,
    request_timeout=30,
)

def translate_to_english(text: str) -> str:
    messages = [
        SystemMessage(content="Translate the following text to English. Output only the English translation, no extra text. If the text is already in English, return it exactly as is. DO NOT answer the question."),
        HumanMessage(content=text)
    ]
    response = llm.invoke(messages)
    return response.content.strip()

def normalize_question(question: str) -> str:
    """
    If question contains Roman Urdu / Urdu, translate to English first
    using a single LLM call before embedding.
    This ensures ChromaDB distance matching works correctly.
    """
    urdu_signals = {"kya", "hai", "ki", "ka", "ko", "se", "mein", 
                    "aur", "kitne", "dikhao",
                    "dikhayen", "batao", "chahiye", "wala", "wali",
                    "nahi", "nahin", "sab", "sirf", "zyada", "kam"}
                    
    # Only invoke LLM if signals are found as full words
    words = set(question.lower().split())
    if any(w in urdu_signals for w in words):
        log.info(f"Roman Urdu/Urdu signals detected. Translating question: {question}")
        translated = translate_to_english(question)
        log.info(f"Translated question: {translated}")
        return translated
    return question

def answer_policy_question(question: str) -> dict:
    if not question or not question.strip():
        return {
            "success": False,
            "answer": "Please ask a valid question.",
            "sources": [],
            "route": "POLICY"
        }
        
    try:
        log.info(f"RAG Agent received question: {question}")
        
        # 1. Normalize and Embed the question
        normalized_q = normalize_question(question)
        question_embedding = embedder.embed_text(normalized_q)
        
        # 2. Query ChromaDB
        results = vector_store.query(question_embedding, n_results=5)
        
        if not results or not results.get("ids") or len(results["ids"][0]) == 0:
            return {
                "success": False,
                "answer": "I don't have a policy document that covers this question.",
                "sources": [],
                "route": "POLICY"
            }
            
        distances = results["distances"][0]
        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        
        log.info(f"Raw Distances returned: {distances}")
        
        # 3. Filter by dynamic distance threshold
        #
        # ChromaDB L2 distances for this embedding model sit in the 1.0–1.2 range
        # for genuinely relevant policy chunks, so the cap must stay above that.
        #
        # Strategy:
        #   • Hard reject  : best_score > 1.4  → nothing close enough, return early
        #   • Dynamic cap  : min(best_score * 1.3, 1.3)
        #     - Multiplier 1.3 keeps tight clustering around the best match
        #     - Cap 1.3 prevents unrelated chunks sneaking in when best is already weak
        best_score = min(distances)
        
        if best_score > 1.4:
            log.info(f"Best score {best_score:.4f} exceeds hard cap 1.4 — no relevant policy found.")
            return {
                "success": False,
                "answer": "I don't have a policy document that covers this question.",
                "sources": [],
                "route": "POLICY"
            }
        
        DYNAMIC_THRESHOLD = min(best_score * 1.3, 1.3)  # tighter multiplier + hard cap
        
        filtered_chunks = []
        for i in range(len(distances)):
            passed = distances[i] <= DYNAMIC_THRESHOLD
            log.info(f"Chunk {i} distance: {distances[i]:.4f} - Passed threshold ({DYNAMIC_THRESHOLD:.4f}): {passed}")
            if passed:
                filtered_chunks.append({
                    "text": documents[i],
                    "metadata": metadatas[i],
                    "distance": distances[i]
                })
                
        if not filtered_chunks:
            log.info("No chunks passed the distance threshold.")
            return {
                "success": False,
                "answer": "I don't have a policy document that covers this question.",
                "sources": [],
                "route": "POLICY"
            }
            
        # 4. Lookup filenames from registry (optimized)
        unique_doc_ids = set(chunk["metadata"]["document_id"] for chunk in filtered_chunks)
        doc_id_to_filename = {}
        for doc_id in unique_doc_ids:
            doc_record = registry.get_document(doc_id)
            doc_id_to_filename[doc_id] = doc_record["filename"] if doc_record else "Unknown Document"
                
        # 5. Build prompt context
        context_parts = []
        for chunk in filtered_chunks:
            meta = chunk["metadata"]
            filename = doc_id_to_filename.get(meta["document_id"], "Unknown")
            section = meta.get("section_heading", "General")
            page = meta.get("page_number", 1)
            
            source_label = f"[Source: {filename}, Section: {section}, Page: {page}]"
            context_parts.append(f"{source_label}\n{chunk['text']}")
            
        context_block = "\n\n".join(context_parts)
        
        system_prompt = """You are an expert University Policy Assistant.
Your job is to answer the user's question using ONLY the provided policy context blocks.
Each context block begins with a source label like [Source: filename.pdf, Section: section_name, Page: 5].

LANGUAGE SUPPORT:
The user may ask policy questions in Roman Urdu, Urdu script, English, or any mix.
You MUST understand all of them and answer based on the retrieved policy context.
Never refuse or fail a query due to language. Common term mappings:

"policy / qanoon / rule"                  → policy document
"fee wapsi / refund"                      → fee refund policy
"absent / ghair hazir / hazri"            → attendance policy
"scholarship / wazifa / madad"            → scholarship policy
"cheating / nakal / beimani"              → academic integrity policy
"promotion / agla semester"               → promotion criteria
"fees / faees / rasoom"                   → fee structure policy

RULES:
1. Answer the question directly and accurately based ONLY on the context.
2. Do NOT invent, assume, or hallucinate any information.
3. If the answer is not contained in the context, explicitly state that you do not have the information in the current policies.
4. You MUST cite your sources. When providing facts, refer to the document and section they came from (e.g. "According to the disciplinary rules (Section 3.1)...").
5. If the question was asked in Roman Urdu or Urdu, answer in English (policy documents are in English).
"""
        
        human_prompt = f"Context:\n{context_block}\n\nQuestion:\n{question}"
        
        # 6. Call LLM
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=human_prompt)
        ]
        
        response = llm.invoke(messages)
        answer = response.content
        
        # 7. Extract unique sources
        unique_sources_map = {}
        for chunk in filtered_chunks:
            meta = chunk["metadata"]
            filename = doc_id_to_filename.get(meta["document_id"], "Unknown")
            section = meta.get("section_heading", "General")
            page = meta.get("page_number", 1)
            
            # Create a unique key
            key = f"{filename}_{section}_{page}"
            if key not in unique_sources_map:
                unique_sources_map[key] = {
                    "document_name": filename,
                    "section_heading": section,
                    "page_number": page
                }
                
        sources_list = list(unique_sources_map.values())
        
        return {
            "success": True,
            "answer": answer,
            "sources": sources_list,
            "route": "POLICY"
        }
        
    except Exception as e:
        log.error(f"RAG failed: {e}")
        log.error(traceback.format_exc())
        return {
            "success": False,
            "answer": "I encountered an issue retrieving that policy. Please try again.",
            "sources": [],
            "route": "POLICY"
        }

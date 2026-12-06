from sentence_transformers import SentenceTransformer

# Load the model once at the module level to ensure consistency with schema RAG
# and prevent massive overhead on repeated calls.
model = SentenceTransformer('all-MiniLM-L6-v2')

def embed_text(text: str) -> list[float]:
    """Embeds a single string, returns a flat list."""
    return model.encode(text).tolist()

def embed_batch(texts: list[str]) -> list[list[float]]:
    """
    Embeds a list of strings efficiently in one model call, not a loop.
    SentenceTransformers natively handles batched matrix operations.
    """
    return model.encode(texts).tolist()

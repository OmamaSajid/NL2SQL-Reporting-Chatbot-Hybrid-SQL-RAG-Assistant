import os
import chromadb

# Ensure the database directory exists relative to this file
CHROMA_DB_PATH = os.path.join(os.path.dirname(__file__), 'chroma_db')
os.makedirs(CHROMA_DB_PATH, exist_ok=True)

# Module-level initialization. 
# PersistentClient ensures it stays on disk and is loaded once.
client = chromadb.PersistentClient(path=CHROMA_DB_PATH)

# get_or_create_collection guarantees we load existing data if it's there
collection = client.get_or_create_collection(name="university_policies")

def add_chunks(chunks: list[str], metadatas: list[dict], ids: list[str], embeddings: list[list[float]] = None):
    """
    Adds text chunks, their metadata, and unique IDs to the collection.
    If embeddings are provided, they are inserted directly.
    """
    if not chunks:
        return
        
    collection.add(
        documents=chunks,
        metadatas=metadatas,
        ids=ids,
        embeddings=embeddings
    )


def delete_document(document_id: str):
    """
    Deletes ALL chunks associated with a specific document_id.
    This enables dynamic policy add/remove capabilities.
    """
    collection.delete(
        where={"document_id": document_id}
    )

def query(question_embedding: list[float], n_results: int = 5):
    """
    Queries the collection using a pre-computed embedding vector.
    Returns the top N results (distances, documents, metadatas).
    """
    results = collection.query(
        query_embeddings=[question_embedding],
        n_results=n_results,
        include=['documents', 'metadatas', 'distances']
    )
    return results

def get_collection_stats() -> dict:
    """
    Returns the total number of chunks and the list of unique document names.
    Used for the admin list endpoint.
    """
    count = collection.count()
    
    # Extract unique document names from metadata
    unique_docs = set()
    result = collection.get(include=["metadatas"])
    
    if result and "metadatas" in result and result["metadatas"]:
        for metadata in result["metadatas"]:
            if metadata and "document_id" in metadata:
                unique_docs.add(metadata["document_id"])
                
    return {
        "chunk_count": count,
        "unique_documents": list(unique_docs)
    }

import json
import traceback

def run_tests():
    try:
        from knowledge.vector_store import add_chunks, query, delete_document, get_collection_stats
        
        print("=== TEST 1: Add 3 Chunks ===")
        chunks = ["Dummy chunk 1", "Dummy chunk 2", "Dummy chunk 3"]
        metadatas = [
            {"document_id": "fake_policy_v1.pdf", "chunk_index": 0},
            {"document_id": "fake_policy_v1.pdf", "chunk_index": 1},
            {"document_id": "fake_policy_v1.pdf", "chunk_index": 2}
        ]
        ids = ["fake_policy_v1.pdf_chunk_0", "fake_policy_v1.pdf_chunk_1", "fake_policy_v1.pdf_chunk_2"]
        
        add_chunks(chunks, metadatas, ids)
        stats1 = get_collection_stats()
        print(f"Stats after add: {json.dumps(stats1, indent=2)}")
        
        print("\n=== TEST 2: Query Chunks ===")
        # ChromaDB requires the embedding to be the same dimension as what we add.
        # But wait, we didn't specify an embedding function! 
        # By default, chromadb uses a SentenceTransformer embedding function for text if we don't provide vectors!
        # Wait, the add_chunks method uses `collection.add(documents=chunks, metadatas=metadatas, ids=ids)`.
        # This means Chroma computes the embeddings automatically using its default model.
        # BUT the requirement states: `query(question_embedding: list[float], n_results: int = 5)`
        # If we provide embeddings to query but NOT to add, it might crash.
        # Let's test providing an explicit dummy embedding for query that has 384 dimensions (default MiniLM size)
        
        # Actually, let's just let ChromaDB create the embeddings during add.
        dummy_vector = [0.1] * 384  # SentenceTransformer default dimension
        
        results = query(dummy_vector, n_results=3)
        print(f"Query returned distances? {'distances' in results and results['distances'] is not None}")
        print(f"Query results: {json.dumps(results, indent=2)}")
        
        print("\n=== TEST 3: Delete Document ===")
        delete_document("fake_policy_v1.pdf")
        stats2 = get_collection_stats()
        print(f"Stats after delete: {json.dumps(stats2, indent=2)}")

    except Exception as e:
        print("TEST FAILED WITH EXCEPTION:")
        print(traceback.format_exc())

if __name__ == "__main__":
    run_tests()

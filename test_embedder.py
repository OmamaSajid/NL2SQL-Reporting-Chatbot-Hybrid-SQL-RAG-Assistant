import time
import logging
from knowledge.document_loader import DocumentLoader
from knowledge.chunker import chunk_document
from knowledge.embedder import embed_batch

def run_tests():
    print("=== TEST PIPELINE STARTED ===")
    
    # 1. Load Document
    print("\n[1] Loading Document...")
    loader = DocumentLoader(documents_dir="policies")
    doc = loader.load_file("policies/Semester-Rules-Regulations-BS-Programs-UOH.pdf")
    
    if not doc:
        print("Failed to load document.")
        return
        
    # Check for warnings
    if doc.metadata.extraction_warnings:
        print(f"Extraction Warnings: {doc.metadata.extraction_warnings}")
    else:
        print("Extraction Warnings: None")
        
    pages = doc.pages
    print(f"Loaded {len(pages)} pages.")
    
    # 2. Chunk Document
    print("\n[2] Chunking Document...")
    chunks = chunk_document(pages)
    
    # Check if footer string appears anywhere
    footer_string = "Revised & approved by 17th Syndicate"
    found_footer = False
    for c in chunks:
        if footer_string in c["text"]:
            found_footer = True
            print(f"WARNING: Footer string found in chunk {c['chunk_index']}!")
            break
            
    if not found_footer:
        print(f"CONFIRMATION: '{footer_string}' does NOT appear in any chunk.")
        
    # Check page numbers
    print("\n[3] Checking Page Numbers (2 chunks from different sections)...")
    # find chunk on page 1
    c1 = next((c for c in chunks if c["page_number"] == 1), None)
    # find chunk on a later page (e.g. > 10)
    c2 = next((c for c in chunks if c["page_number"] > 10), None)
    
    if c1:
        print(f"Chunk A metadata: {c1['section_heading']} (Page {c1['page_number']})")
    if c2:
        print(f"Chunk B metadata: {c2['section_heading']} (Page {c2['page_number']})")
        
    # 3. Embed Chunks
    print("\n[4] Embedding Chunks (Batch)...")
    chunk_texts = [c["text"] for c in chunks]
    
    t0 = time.perf_counter()
    embeddings = embed_batch(chunk_texts)
    elapsed = time.perf_counter() - t0
    
    print(f"\n=== EMBEDDING RESULTS ===")
    print(f"Total embeddings produced: {len(embeddings)}")
    if embeddings:
        print(f"Shape of first embedding vector: {len(embeddings[0])} dimensions")
    print(f"Time taken to embed all {len(chunk_texts)} chunks: {elapsed:.4f} seconds")

if __name__ == "__main__":
    run_tests()

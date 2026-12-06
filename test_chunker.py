import json
import pdfplumber
from knowledge.chunker import chunk_document, estimate_tokens

def extract_pages(pdf_path: str) -> list[dict]:
    pages = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text()
            tables = page.extract_tables()
            pages.append({
                "page_number": i + 1,
                "text": text or "",
                "tables": tables or []
            })
    return pages

def run_tests():
    pdf_path = "policies/Semester-Rules-Regulations-BS-Programs-UOH.pdf"
    
    print("Extracting pages from PDF...")
    pages = extract_pages(pdf_path)
    
    print("Chunking document...")
    chunks = chunk_document(pages)
    
    print(f"\n=== TOTAL CHUNKS PRODUCED: {len(chunks)} ===")
    
    print("\n=== FIRST 3 CHUNKS ===")
    for i in range(min(3, len(chunks))):
        print(f"\nChunk {i}:")
        print(f"Metadata: {{'section_heading': '{chunks[i]['section_heading']}', 'page_number': {chunks[i]['page_number']}, 'chunk_index': {chunks[i]['chunk_index']}}}")
        print(f"Tokens: {estimate_tokens(chunks[i]['text'])}")
        print(f"Text Preview: {chunks[i]['text'][:400]}...")
        
    print("\n=== FIRST TABLE CHUNK ===")
    table_chunk = next((c for c in chunks if "TABLE:" in c["section_heading"]), None)
    if table_chunk:
        print(f"Metadata: {{'section_heading': '{table_chunk['section_heading']}', 'page_number': {table_chunk['page_number']}, 'chunk_index': {table_chunk['chunk_index']}}}")
        print(f"Tokens: {estimate_tokens(table_chunk['text'])}")
        print(f"Text Preview:\n{table_chunk['text'][:400]}...")
    else:
        print("No tables detected.")
        
    print("\n=== BOUNDARY ASSERTION RESULTS (200-700 tokens) ===")
    violations = []
    for c in chunks:
        # Ignore tables for boundary assertions since they are kept whole
        if "TABLE:" in c["section_heading"]:
            continue
        tokens = estimate_tokens(c["text"])
        if tokens < 200 or tokens > 700:
            violations.append(f"Chunk {c['chunk_index']} has {tokens} tokens! Heading: {c['section_heading']}")
            
    if not violations:
        print("All text chunks are within the 200-700 token range! SUCCESS.")
    else:
        for v in violations:
            print(v)
            
    print("\n=== FIRST 10 DETECTED SECTION HEADINGS ===")
    seen_headings = []
    for c in chunks:
        h = c["section_heading"]
        if "TABLE:" not in h and h not in seen_headings:
            seen_headings.append(h)
            if len(seen_headings) == 10:
                break
    for i, h in enumerate(seen_headings):
        print(f"{i+1}. {h}")

if __name__ == "__main__":
    run_tests()

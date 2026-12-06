import re

def estimate_tokens(text: str) -> int:
    """Estimates token count using simple word count * 1.3"""
    return int(len(text.split()) * 1.3)

def is_heading(line: str) -> bool:
    line = line.strip()
    if not line:
        return False
        
    # Priority 1: Numbered patterns ('1.', '2.1', '3.1.2', 'Section 1', 'SECTION 1')
    if re.match(r'^(?:[0-9]+\.)+[0-9]*\s+', line) or re.match(r'^[0-9]+\.\s+', line):
        return True
    if re.match(r'^(Section|SECTION)\s+\d+', line, re.IGNORECASE):
        return True
        
    # Priority 2: ALL CAPS lines under 60 chars
    if len(line) < 60 and line.isupper() and any(c.isalpha() for c in line):
        return True
        
    # Priority 3: Lines ending with a colon under 60 chars
    if len(line) < 60 and line.endswith(':'):
        return True
        
    return False

def truncate_heading(heading: str) -> str:
    if len(heading) > 80:
        return heading[:77] + "..."
    return heading

def split_into_sentences(text: str) -> list[str]:
    """Splits text into sentences keeping punctuation."""
    sentences = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', text.strip())
    return [s.strip() for s in sentences if s.strip()]

def chunk_document(pages: list[dict]) -> list[dict]:
    if not pages:
        return []
        
    sections = []
    current_section = {"heading": "General", "page_number": 1, "text": ""}
    
    # ==========================================
    # PASS 1: Build Sections & Tables
    # ==========================================
    for page in pages:
        page_num = page.get("page_number", 1)
        
        # Handle tables first
        if "tables" in page and page["tables"]:
            for table in page["tables"]:
                table_text = "\n".join([", ".join([str(cell) if cell else "" for cell in row]) for row in table])
                sections.append({
                    "heading": f"TABLE: {current_section['heading']}",
                    "page_number": page_num,
                    "text": table_text,
                    "is_table": True
                })
                
        text = page.get("text", "")
        if not text:
            continue
            
        for line in text.split("\n"):
            if is_heading(line):
                if current_section["text"].strip():
                    sections.append(current_section)
                current_section = {"heading": line.strip(), "page_number": page_num, "text": ""}
            else:
                current_section["text"] += line + " "

    if current_section["text"].strip():
        sections.append(current_section)

    # ==========================================
    # PASS 2: Merge Small Sections (< 200 tokens)
    # ==========================================
    merged_sections = []
    i = 0
    while i < len(sections):
        sec = sections[i]
        if sec.get("is_table"):
            merged_sections.append(sec)
            i += 1
            continue
            
        tokens = estimate_tokens(sec["text"])
        # If this section is < 200 tokens
        if tokens < 200:
            # Try merging forward
            if i + 1 < len(sections) and not sections[i+1].get("is_table"):
                next_sec = sections[i+1]
                next_sec["text"] = sec["text"] + " " + next_sec["heading"] + " " + next_sec["text"]
                next_sec["heading"] = sec["heading"] # Inherit the parent heading
                next_sec["page_number"] = sec["page_number"]
                i += 1
                continue
            # Otherwise, try merging backward
            elif len(merged_sections) > 0 and not merged_sections[-1].get("is_table"):
                prev_sec = merged_sections[-1]
                prev_sec["text"] += " " + sec["heading"] + " " + sec["text"]
                i += 1
                continue
            
        merged_sections.append(sec)
        i += 1

    # ==========================================
    # PASS 3: Sentence-Aware Chunk Slicing
    # ==========================================
    final_chunks = []
    chunk_index = 0
    
    for sec in merged_sections:
        if sec.get("is_table"):
            final_chunks.append({
                "text": sec["text"],
                "section_heading": truncate_heading(sec["heading"]),
                "page_number": sec["page_number"],
                "chunk_index": chunk_index
            })
            chunk_index += 1
            continue
            
        sentences = split_into_sentences(sec["text"])
        current_chunk = []
        current_tokens = 0
        
        j = 0
        while j < len(sentences):
            sentence = sentences[j]
            sentence_tokens = estimate_tokens(sentence)
            remaining_tokens = sum(estimate_tokens(s) for s in sentences[j:])
            
            # If we hit the 400 token minimum
            if current_tokens >= 400:
                # If cutting leaves an orphan (< 200) AND keeping it doesn't violate the 700 max, keep it!
                if remaining_tokens < 200 and current_tokens + remaining_tokens <= 700:
                    pass 
                # Otherwise, if we exceed 600, cut it.
                elif current_tokens + sentence_tokens > 600:
                    final_chunks.append({
                        "text": " ".join(current_chunk),
                        "section_heading": truncate_heading(sec["heading"]),
                        "page_number": sec["page_number"],
                        "chunk_index": chunk_index
                    })
                    chunk_index += 1
                    
                    # Calculate 50 token overlap
                    overlap = []
                    o_tokens = 0
                    for s in reversed(current_chunk):
                        if o_tokens >= 50:
                            break
                        if o_tokens + estimate_tokens(s) > 60:
                            # if it would push us over 60, break and just keep the current overlap (which is <50)
                            # unless we literally have nothing, but let's just stick to the rule
                            if o_tokens > 0: 
                                break
                            
                        overlap.insert(0, s)
                        o_tokens += estimate_tokens(s)
                    
                    current_chunk = overlap
                    current_tokens = o_tokens
                    continue
                    
            current_chunk.append(sentence)
            current_tokens += sentence_tokens
            j += 1
            
        # Flush the remainder
        if current_chunk:
            final_chunks.append({
                "text": " ".join(current_chunk),
                "section_heading": truncate_heading(sec["heading"]),
                "page_number": sec["page_number"],
                "chunk_index": chunk_index
            })
            chunk_index += 1
            
    return final_chunks

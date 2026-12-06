import os
import uuid
import logging
from flask import Blueprint, request, jsonify
from werkzeug.utils import secure_filename

from knowledge import registry
from knowledge.document_loader import DocumentLoader
from knowledge.chunker import chunk_document
from knowledge.embedder import embed_batch
from knowledge import vector_store

logger = logging.getLogger(__name__)

admin_bp = Blueprint('admin', __name__, url_prefix='/admin/policy')

def _check_auth():
    expected_key = os.environ.get("ADMIN_API_KEY", "default-admin-key")
    auth_header = request.headers.get("X-Admin-Key")
    print(f"DEBUG: expected='{expected_key}' received='{auth_header}'")
    return auth_header == expected_key

@admin_bp.before_request
def require_api_key():
    if not _check_auth():
        return jsonify({"success": False, "error": "Unauthorized"}), 401

def _extract_and_embed_pdf(file_storage, document_id: str) -> tuple[list[str], list[dict], list[str], list[list[float]]]:
    """Runs extraction, chunking, and embedding in memory. Returns vectors ready for ChromaDB."""
    temp_dir = os.path.join(os.path.dirname(__file__), "temp_uploads")
    os.makedirs(temp_dir, exist_ok=True)
    
    filename = secure_filename(file_storage.filename or "uploaded.pdf")
    temp_path = os.path.join(temp_dir, f"{document_id}_{filename}")
    
    try:
        file_storage.save(temp_path)
        
        # 1. Loader
        loader = DocumentLoader(documents_dir=temp_dir)
        doc = loader.load_file(temp_path)
        if not doc or doc.is_empty:
            raise ValueError("Failed to extract text from PDF or PDF is empty.")
            
        # 2. Chunker
        chunks = chunk_document(doc.pages)
        if not chunks:
            raise ValueError("Chunking produced 0 chunks.")
            
        # 3. Embedder (Batch)
        chunk_texts = [c["text"] for c in chunks]
        embeddings = embed_batch(chunk_texts)
        
        # 4. Prepare ChromaDB payloads
        metadatas = []
        ids = []
        for i, c in enumerate(chunks):
            metadatas.append({
                "document_id": document_id,
                "section_heading": c["section_heading"],
                "page_number": c["page_number"]
            })
            ids.append(f"{document_id}_chunk_{i}")
            
        return chunk_texts, metadatas, ids, embeddings
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

@admin_bp.route('/upload', methods=['POST'])
def upload_policy():
    try:
        if 'file' not in request.files:
            return jsonify({"success": False, "error": "No file part"}), 400
            
        file = request.files['file']
        if file.filename == '' or not file.filename.lower().endswith('.pdf'):
            return jsonify({"success": False, "error": "Invalid file. Must be a PDF."}), 400
            
        document_id = str(uuid.uuid4())
        filename = secure_filename(file.filename)
        
        chunk_texts, metadatas, ids, embeddings = _extract_and_embed_pdf(file, document_id)
        
        vector_store.add_chunks(
            chunks=chunk_texts,
            metadatas=metadatas,
            ids=ids,
            embeddings=embeddings
        )
        
        chunk_count = len(chunk_texts)
        registry.add_document(document_id, filename, chunk_count)
        
        return jsonify({
            "success": True,
            "document_id": document_id,
            "filename": filename,
            "chunk_count": chunk_count,
            "message": "Policy uploaded and ingested successfully."
        }), 201
        
    except Exception as e:
        logger.error(f"Upload failed: {str(e)}", exc_info=True)
        return jsonify({"success": False, "error": "Internal server error during ingestion."}), 500

@admin_bp.route('/<document_id>', methods=['DELETE'])
def delete_policy(document_id):
    try:
        doc = registry.get_document(document_id)
        if not doc:
            return jsonify({"success": False, "error": "Document not found."}), 404
            
        vector_store.delete_document(document_id)
        registry.delete_document(document_id)
        
        return jsonify({
            "success": True, 
            "message": f"Document {document_id} and all chunks deleted."
        }), 200
        
    except Exception as e:
        logger.error(f"Delete failed: {str(e)}", exc_info=True)
        return jsonify({"success": False, "error": "Internal server error during deletion."}), 500

@admin_bp.route('/<document_id>', methods=['PUT'])
def update_policy(document_id):
    try:
        doc = registry.get_document(document_id)
        if not doc:
            return jsonify({"success": False, "error": "Document not found."}), 404
            
        if 'file' not in request.files:
            return jsonify({"success": False, "error": "No file part"}), 400
            
        file = request.files['file']
        if file.filename == '' or not file.filename.lower().endswith('.pdf'):
            return jsonify({"success": False, "error": "Invalid file. Must be a PDF."}), 400
            
        # 1. Run the dangerous/volatile pipeline entirely in memory first
        chunk_texts, metadatas, ids, embeddings = _extract_and_embed_pdf(file, document_id)
        
        # 2. If we reach here, we safely hold the new data. Execute the atomic swap!
        vector_store.delete_document(document_id)  # Remove old
        vector_store.add_chunks(
            chunks=chunk_texts,
            metadatas=metadatas,
            ids=ids,
            embeddings=embeddings
        )  # Insert new
        
        # 3. Update SQLite registry
        new_chunk_count = len(chunk_texts)
        registry.update_document(document_id, new_chunk_count)
        
        return jsonify({
            "success": True,
            "document_id": document_id,
            "old_chunk_count": doc["chunk_count"],
            "new_chunk_count": new_chunk_count,
            "message": "Policy updated successfully."
        }), 200
        
    except Exception as e:
        logger.error(f"Update failed: {str(e)}", exc_info=True)
        return jsonify({"success": False, "error": "Internal server error during update."}), 500

@admin_bp.route('/list', methods=['GET'])
def list_policies():
    try:
        docs = registry.list_documents()
        return jsonify({"success": True, "documents": docs}), 200
    except Exception as e:
        logger.error(f"List failed: {str(e)}", exc_info=True)
        return jsonify({"success": False, "error": "Internal server error fetching list."}), 500

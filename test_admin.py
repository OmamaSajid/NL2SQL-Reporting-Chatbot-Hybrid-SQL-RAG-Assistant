import os
import json
import requests
from app import app
from knowledge import vector_store

os.environ["ADMIN_API_KEY"] = "test-secret"
HEADERS = {"ADMIN_API_KEY": "test-secret"}

def run_tests():
    client = app.test_client()
    
    print("\n=== TEST 1: POST upload Semester-Rules ===")
    with open("policies/Semester-Rules-Regulations-BS-Programs-UOH.pdf", "rb") as f:
        res1 = client.post("/admin/policy/upload", data={"file": f}, headers=HEADERS)
    print(f"Status: {res1.status_code}")
    print(json.dumps(res1.get_json(), indent=2))
    doc1_id = res1.get_json()["document_id"]
    
    print("\n=== TEST 2: GET /list ===")
    res2 = client.get("/admin/policy/list", headers=HEADERS)
    print(f"Status: {res2.status_code}")
    print(json.dumps(res2.get_json(), indent=2))
    
    print("\n=== TEST 3: POST upload disciplinary-rules ===")
    with open("policies/disciplinary-rules.pdf", "rb") as f:
        res3 = client.post("/admin/policy/upload", data={"file": (f, "disciplinary-rules.pdf")}, headers=HEADERS)
    print(f"Status: {res3.status_code}")
    print(json.dumps(res3.get_json(), indent=2))
    doc2_id = res3.get_json()["document_id"]
    doc2_chunks = res3.get_json()["chunk_count"]
    
    print("\n=== TEST 4: GET /list (Both Docs) ===")
    res4 = client.get("/admin/policy/list", headers=HEADERS)
    print(f"Status: {res4.status_code}")
    print(json.dumps(res4.get_json(), indent=2))
    
    print("\n=== TEST 5: DELETE first document ===")
    res5 = client.delete(f"/admin/policy/{doc1_id}", headers=HEADERS)
    print(f"Status: {res5.status_code}")
    print(json.dumps(res5.get_json(), indent=2))
    
    print("\n=== TEST 6: GET /list (One Doc Remains) ===")
    res6 = client.get("/admin/policy/list", headers=HEADERS)
    print(f"Status: {res6.status_code}")
    print(json.dumps(res6.get_json(), indent=2))
    
    print("\n=== TEST 7: DELETE with fake UUID ===")
    res7 = client.delete("/admin/policy/fake-uuid-123", headers=HEADERS)
    print(f"Status: {res7.status_code}")
    print(json.dumps(res7.get_json(), indent=2))
    
    print("\n=== TEST 8: Missing ADMIN_API_KEY ===")
    res8 = client.get("/admin/policy/list")
    print(f"Status: {res8.status_code}")
    print(json.dumps(res8.get_json(), indent=2))
    
    print("\n=== FINAL SYNC CHECK ===")
    stats = vector_store.get_collection_stats()
    chroma_chunks = stats["chunk_count"]
    print(f"ChromaDB Chunk Count: {chroma_chunks}")
    print(f"Expected Chunk Count (from doc2): {doc2_chunks}")
    if chroma_chunks == doc2_chunks:
        print("SYNC CHECK: PASSED")
    else:
        print("SYNC CHECK: FAILED")

if __name__ == "__main__":
    run_tests()

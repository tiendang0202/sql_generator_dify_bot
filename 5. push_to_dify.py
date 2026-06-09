import requests
import json
import os
import time

# ==========================================
# 1. CẤU HÌNH ĐƯỜNG DẪN & DATASET
# ==========================================
# Đường dẫn file credentials mà script "get_token_silently.py" vừa tạo ra
CRED_PATH = r"C:\Users\tien.dang_onemount\Desktop\Dify Chat bot - SQL Automation\the last one\final_new_method\final_1\_dify_credentials.txt"

DATASET_CONFIG = {
    "bb8b8035-dad7-48af-bbda-4ab7c2b1acc0": [
        r"C:\Users\tien.dang_onemount\Desktop\Dify Chat bot - SQL Automation\the last one\final_new_method\final_1\Sync_Results_Values.txt"
    ],
    "2532a22a-288d-4341-9b81-5d1220ed32e4": [
        r"C:\Users\tien.dang_onemount\Desktop\Dify Chat bot - SQL Automation\the last one\final_new_method\final_1\Dify_Knowledge_Full.txt"
    ],
    "e14660a3-881d-4586-a59b-8936329dcb10": [
        r"C:\Users\tien.dang_onemount\Desktop\Dify Chat bot - SQL Automation\the last one\final_new_method\final_1\Dify_Knowledge_Fact_Only.txt"
    ]
}

BASE_URL = "https://dify.ops.onemount.com/console/api"

# ==========================================
# 2. HÀM ĐỌC CREDENTIALS TỰ ĐỘNG
# ==========================================
def load_credentials(path):
    """Đọc Cookie và Token từ file txt (định dạng JSON)"""
    if not os.path.exists(path):
        print(f"❌ Lỗi: Không tìm thấy file credentials tại {path}")
        return None, None
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            creds = json.load(f)
            return creds.get("USER_COOKIE"), creds.get("CONSOLE_TOKEN")
    except Exception as e:
        print(f"❌ Lỗi khi đọc file credentials: {e}")
        return None, None

# Khởi tạo Headers
USER_COOKIE, CONSOLE_TOKEN = load_credentials(CRED_PATH)

if not USER_COOKIE or not CONSOLE_TOKEN:
    print("🛑 Dừng chương trình vì không có đủ thông tin đăng nhập!")
    exit()

headers_base = {
    'authorization': f'Bearer {CONSOLE_TOKEN}',
    'Cookie': USER_COOKIE,
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36'
}

# ==========================================
# 3. CÁC HÀM XỬ LÝ DIFY
# ==========================================

def get_all_documents(dataset_id):
    """Lấy danh sách Document (Đã nâng cấp hỗ trợ Pagination nếu cần)"""
    url = f"{BASE_URL}/datasets/{dataset_id}/documents?page=1&limit=100"
    res = requests.get(url, headers=headers_base)
    if res.status_code == 200:
        docs = res.json().get('data', [])
        return [doc['id'] for doc in docs]
    return []

def delete_document(dataset_id, doc_id):
    url = f"{BASE_URL}/datasets/{dataset_id}/documents/{doc_id}"
    res = requests.delete(url, headers=headers_base)
    return res.status_code in [200, 204]

def upload_file(file_path):
    url = f"{BASE_URL}/files/upload?source=datasets"
    file_name = os.path.basename(file_path)
    try:
        with open(file_path, 'rb') as f:
            files = [('file', (file_name, f, 'text/plain'))]
            res = requests.post(url, headers=headers_base, files=files)
        if res.status_code in [200, 201]:
            return res.json().get('id')
        print(f"  [!] Lỗi upload {file_name}: {res.text}")
    except Exception as e:
        print(f"  [!] Lỗi hệ thống khi upload {file_name}: {e}")
    return None

def create_document(dataset_id, file_id, file_path):
    url = f"{BASE_URL}/datasets/{dataset_id}/documents"
    
    payload = {
        "data_source": {
            "type": "upload_file",
            "info_list": {
                "data_source_type": "upload_file",
                "file_info_list": {"file_ids": [file_id]}
            }
        },
        "indexing_technique": "high_quality",
        "process_rule": {
            "rules": {
                "pre_processing_rules": [
                    {"id": "remove_extra_spaces", "enabled": True},
                    {"id": "remove_urls_emails", "enabled": False}
                ],
                "segmentation": {
                    "separator": "TABLE_START",
                    "max_tokens": 4000,
                    "chunk_overlap": 0
                }
            },
            "mode": "custom"
        },
        "doc_form": "text_model",
        "doc_language": "English",
        "retrieval_model": {
            "search_method": "hybrid_search",
            "reranking_enable": False,
            "weights": {
                "weight_type": "customized",
                "keyword_setting": {"keyword_weight": 0.3},
                "vector_setting": {
                    "vector_weight": 0.7, 
                    "embedding_model_name": "gemini-embedding-001",
                    "embedding_provider_name": "langgenius/gemini/google"
                }
            },
            "top_k": 2,
            "score_threshold_enabled": False
        },
        "embedding_model": "gemini-embedding-001",
        "embedding_model_provider": "langgenius/gemini/google"
    }
    
    headers_json = headers_base.copy()
    headers_json['content-type'] = 'application/json'
    res = requests.post(url, headers=headers_json, json=payload)
    return res.status_code in [200, 201]

# ==========================================
# 4. THỰC THI CHÍNH
# ==========================================

if __name__ == "__main__":
    print(f"🚀 BẮT ĐẦU CHẠY CẬP NHẬT CHO {len(DATASET_CONFIG)} DATASET(S)")
    print(f"🔑 Credentials loaded from: {os.path.basename(CRED_PATH)}")
    
    for ds_id, file_paths in DATASET_CONFIG.items():
        print(f"\n" + "="*60)
        print(f"📂 ĐANG XỬ LÝ DATASET: {ds_id}")
        print("="*60)
        
        # BƯỚC 1: XÓA SẠCH TÀI LIỆU CŨ
        all_doc_ids = get_all_documents(ds_id)
        if all_doc_ids:
            print(f"[*] Tìm thấy {len(all_doc_ids)} tài liệu cũ. Đang xóa...")
            for d_id in all_doc_ids:
                if delete_document(ds_id, d_id):
                    print(f"  [-] Đã xóa: {d_id}")
                time.sleep(0.3)
        else:
            print("[*] Dataset hiện tại đang trống.")

        # BƯỚC 2: UPLOAD VÀ TẠO MỚI
        print("\n[*] Đang upload dữ liệu mới (Delimiter: TABLE_START)...")
        for path in file_paths:
            file_name = os.path.basename(path)
            if not os.path.exists(path):
                print(f"  [!] Bỏ qua: File không tồn tại -> {path}")
                continue
                
            print(f"  [>] Đang xử lý file: {file_name}")
            
            new_file_id = upload_file(path)
            if new_file_id:
                if create_document(ds_id, new_file_id, path):
                    print(f"  [✓] Hoàn tất: {file_name}")
                else:
                    print(f"  [!] Thất bại khi tạo document cho: {file_name}")
            
            time.sleep(1)

    print(f"\n" + "!"*60)
    print("✅ TẤT CẢ DATASETS ĐÃ ĐƯỢC LÀM MỚI THÀNH CÔNG!")
    print("!"*60)
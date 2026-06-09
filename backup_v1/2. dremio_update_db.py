import requests
import os
import json
import time

# ==========================================
# 1. CONFIGURATION (Nạp từ file)
# ==========================================
cred_path = r"C:\Users\tien.dang_onemount\Desktop\Dify Chat bot - SQL Automation\the last one\final_new_method\final_1\_dremio_credentials.txt"

DREMIO_URL = ""
DREMIO_PAT = ""

try:
    with open(cred_path, 'r', encoding='utf-8') as f:
        config_content = f.read()
        local_scope = {}
        # Thực thi nội dung file txt để lấy biến
        exec(config_content, {}, local_scope)
        
        DREMIO_URL = local_scope.get('DREMIO_URL')
        DREMIO_PAT = local_scope.get('DREMIO_PAT')
        
    if not DREMIO_URL or not DREMIO_PAT:
        raise ValueError("Không tìm thấy DREMIO_URL hoặc DREMIO_PAT trong file config.")
        
    print("✅ Đã nạp cấu hình API thành công.")
except Exception as e:
    print(f"❌ Lỗi nạp cấu hình: {e}")
    exit(1)

# Khởi tạo Headers sau khi đã có PAT
headers_v3 = {
    "Authorization": f"Bearer {DREMIO_PAT}",
    "Content-Type": "application/json"
}

# Source File
FILE_PATH = r"C:\Users\tien.dang_onemount\Desktop\Dify Chat bot - SQL Automation\the last one\final_new_method\final_1\Dify_Knowledge_Full_json.txt"

# ==========================================
# 2. HELPER FUNCTIONS
# ==========================================
def get_home_info():
    print(f"[*] Checking connection to: {DREMIO_URL}...")
    try:
        res = requests.get(f"{DREMIO_URL}/api/v3/catalog", headers=headers_v3)
        if res.status_code == 200:
            catalog_data = res.json().get('data', [])
            for item in catalog_data:
                if item.get('containerType') == 'HOME':
                    return item['path'][0], item['id']
            print("[!] Home Space not found.")
        else:
            print(f"[X] Auth Error (Status {res.status_code}): {res.text}")
    except Exception as e:
        print(f"[X] Connection Error: {e}")
    return None, None

def run_sql(query):
    url = f"{DREMIO_URL}/api/v3/sql"
    payload = {"sql": query}
    print(f"[*] Running SQL: {query[:100]}...")
    res = requests.post(url, headers=headers_v3, json=payload)
    if res.status_code == 200:
        job_id = res.json().get("id")
        print(f"[*] SQL Job ID: {job_id}")
        return job_id
    else:
        print(f"[X] SQL Error: {res.text}")
        return None

def update_via_sql(home_name, table_name):
    print(f"[*] Attempting update via SQL VIEW workaround...")
    try:
        if not os.path.exists(FILE_PATH):
            print(f"[X] File not found: {FILE_PATH}")
            return False
            
        with open(FILE_PATH, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Escape single quotes for SQL
        escaped_content = content.replace("'", "''")
        
        # SQL to create/replace a view with the JSON content
        sql = f'CREATE OR REPLACE VIEW "{home_name}"."{table_name}" AS SELECT convert_from(\'{escaped_content}\', \'json\') as data'
        
        job_id = run_sql(sql)
        if job_id:
            # Wait for completion
            for _ in range(15):
                job_res = requests.get(f"{DREMIO_URL}/api/v3/job/{job_id}", headers=headers_v3)
                state = job_res.json().get("jobState")
                if state == "COMPLETED":
                    print(f"[V] SUCCESS! View '{table_name}' updated via SQL.")
                    return True
                elif state in ["FAILED", "CANCELED"]:
                    print(f"[X] SQL Workaround failed: {state}")
                    return False
                time.sleep(1)
        return False
    except Exception as e:
        print(f"[X] SQL Workaround Error: {e}")
        return False

# ==========================================
# MAIN
# ==========================================
if __name__ == "__main__":
    h_name, h_id = get_home_info()
    if not h_name:
        exit(1)
        
    t_name = os.path.splitext(os.path.basename(FILE_PATH))[0]
    
    if update_via_sql(h_name, t_name):
        print("\n[V] Knowledge update finished successfully.")
    else:
        print("\n[X] Could not update knowledge. Please check your PAT permissions.")
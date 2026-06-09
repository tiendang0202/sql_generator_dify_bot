import pandas as pd
import numpy as np
import pyodbc
import os
import json
import re

# ==========================================
# 1. CẤU HÌNH & KHỞI TẠO BIẾN
# ==========================================
cred_path = r"C:\Users\tien.dang_onemount\Desktop\Dify Chat bot - SQL Automation\the last one\final_new_method\final_1\_dremio_credentials.txt"
base_dir = r"C:\Users\tien.dang_onemount\Desktop\Dify Chat bot - SQL Automation\the last one\final_new_method\final_1"

dremio_config = {}
cnx = None  # Đưa cnx ra ngoài để đảm bảo phạm vi truy cập

# ==========================================
# 2. CÁC HÀM LOGIC
# ==========================================

def sync_data_from_dremio(df_db, cnx, base_dir):
    df = df_db.copy()
    df['stt'] = pd.to_numeric(df['stt'], errors='coerce')
    df = df.sort_values('stt').reset_index(drop=True)
    df = df.replace(r'^\s*$', np.nan, regex=True)
    df['full_table_path'] = df['full_table_path'].ffill()
    
    df_lookup = df.copy() 
    df_yes = df[df['value'].astype(str).str.lower() == 'yes'].copy()
    value_map = {}
    all_queries = []
    
    groups = list(df_yes.groupby('full_table_path', sort=False))
    total_tables = len(groups)

    print(f"\n=== BẮT ĐẦU SYNC DỮ LIỆU FULL (GIỚI HẠN < 200 GIÁ TRỊ/CỘT) ===")

    for i, (table_path, group) in enumerate(groups):
        table_all_rows = df_lookup[df_lookup['full_table_path'] == table_path]
        time_filter_clause = ""
        m_display = 12
        
        for _, r in table_all_rows.iterrows():
            defn = str(r.get('definition', ''))
            if "Giới hạn dữ liệu" in defn:
                time_col = str(r['column_name'])
                match = re.search(r'(\d+)M', defn)
                if match: m_display = int(match.group(1))
                time_filter_clause = f"WHERE \"{time_col}\" >= current_date - interval '{m_display}' month"
                break

        cols = group['column_name'].unique().tolist()
        quoted_table = ".".join([f'"{part}"' for part in str(table_path).split(".")])
        cols_quoted_str = ", ".join([f'"{c}"' for c in cols])
        
        cte_part = f"WITH base AS (SELECT DISTINCT {cols_quoted_str} FROM {quoted_table} {time_filter_clause})"
        unpivot_queries = [f"SELECT DISTINCT '{c}' AS column_name, CAST(\"{c}\" AS VARCHAR) AS column_value FROM base WHERE \"{c}\" IS NOT NULL" for c in cols]
        sql = f"{cte_part}\n" + "\nUNION ALL\n".join(unpivot_queries)
        
        all_queries.append(f"-- Table {i+1}: {table_path}\n{sql};")
        print(f"[{i+1}/{total_tables}] Đang xử lý: {table_path}...")
        
        try:
            df_result = pd.read_sql(sql, cnx) 
            if not df_result.empty:
                for col_name, sub_df in df_result.groupby('column_name'):
                    unique_vals = sub_df['column_value'].dropna().unique().tolist()
                    if len(unique_vals) <= 200:
                        value_map[(table_path, col_name)] = ", ".join([str(v) for v in unique_vals])
        except Exception as e:
            print(f"   ! LỖI khi query table {table_path}: {e}")

    if not os.path.exists(base_dir): os.makedirs(base_dir)
    with open(os.path.join(base_dir, "Sync_Queries.txt"), 'w', encoding='utf-8') as f:
        f.write("\n\n".join(all_queries))
    
    export_sync_results_json(value_map, os.path.join(base_dir, "Sync_Results_Values.txt"))
    return value_map

def export_sync_results_json(value_map, output_path, max_chars=3800):
    expanded_data = {} 
    for (t_path, c_name), vals in value_map.items():
        if t_path not in expanded_data: expanded_data[t_path] = []
        safe_limit = max_chars - 500
        if len(vals) <= safe_limit:
            expanded_data[t_path].append(f"{c_name}: {vals}")
        else:
            val_list = vals.split(", ")
            curr_chunk, sub_idx = [], 1
            for v in val_list:
                if len(", ".join(curr_chunk + [v])) > safe_limit:
                    expanded_data[t_path].append(f"{c_name} (Part {sub_idx}): {', '.join(curr_chunk)}")
                    curr_chunk, sub_idx = [v], sub_idx + 1
                else:
                    curr_chunk.append(v)
            if curr_chunk:
                expanded_data[t_path].append(f"{c_name} (Part {sub_idx}): {', '.join(curr_chunk)}")

    output_lines = ["{"]
    table_list = list(expanded_data.keys())
    for t_idx, t_path in enumerate(table_list):
        all_items = expanded_data[t_path]
        parts, current, p_idx, i = [], [], 1, 0
        while i < len(all_items):
            current.append(all_items[i])
            test_chunk = {"type": "distinct_values", "values": current}
            if len(json.dumps(test_chunk, ensure_ascii=False)) > max_chars and len(current) > 1:
                current.pop()
                parts.append((f"TABLE_START_P{p_idx}", {"type": "distinct_values", "values": current}))
                current, p_idx = [], p_idx + 1
            else: i += 1
        parts.append((f"TABLE_START_P{p_idx}", {"type": "distinct_values", "values": current}))
        for j, (p_key, p_val) in enumerate(parts):
            final_key = "TABLE_START" if len(parts) == 1 else p_key
            json_str = json.dumps(p_val, ensure_ascii=False, indent=2).replace('\n', '\n  ')
            is_last = (t_idx == len(table_list) - 1) and (j == len(parts) - 1)
            output_lines.append(f'  "{final_key}": "{t_path}": {json_str}{"" if is_last else ","}')
    output_lines.append("}")
    with open(output_path, 'w', encoding='utf-8') as f: f.write("\n".join(output_lines))

def export_knowledge_txt(df_db, df_rel, output_path, fact_only=False, max_chars=3800, value_map=None):
    df_db = df_db.copy()
    df_db['stt'] = pd.to_numeric(df_db['stt'], errors='coerce')
    df_db = df_db.sort_values('stt').reset_index(drop=True)
    df_db = df_db.replace(r'^\s*$', np.nan, regex=True)
    df_db['table_group'] = df_db['full_table_path'].notna().cumsum()

    output_lines = ["{"]
    grouped = df_db.groupby('table_group', sort=False)
    valid_groups = [g for _, g in grouped if pd.notna(g.iloc[0]['full_table_path']) and (not fact_only or 'fact' in str(g.iloc[0]['table_type']).lower())]

    for table_idx, group in enumerate(valid_groups):
        first_row = group.iloc[0]
        table_path, table_desc, table_type = str(first_row['full_table_path']), str(first_row['table_desctiption']), str(first_row['table_type'])
        rows_content, conditions, formulas = [], [], []
        
        for _, row in group.iterrows():
            c_name = str(row['column_name'])
            if c_name and c_name != 'nan':
                kw, defn = str(row['key_word']), str(row['definition'])
                if value_map and (table_path, c_name) in value_map:
                    defn = f"{defn} (Giá trị: {value_map[(table_path, c_name)]})"
                if str(row.get('key', '')).lower() == 'yes': defn = f"{defn} (PK của bảng)".strip()
                if str(row.get('value', '')).lower() == 'yes': defn = f"{defn} (Có giá trị cụ thể để so sánh)".strip()
                
                safe_limit = max_chars - 600
                if len(defn) > safe_limit:
                    defn_parts = [defn[k:k+safe_limit] for k in range(0, len(defn), safe_limit)]
                    for p_idx, p_val in enumerate(defn_parts):
                        rows_content.append(f"{c_name} (Part {p_idx+1}): {kw} | {p_val}")
                else: rows_content.append(f"{c_name}: {kw} | {defn}")

            if pd.notna(row.get('condition')):
                txt = "Lưu ý người dùng cần filter phù hợp ngữ cảnh" if str(row['condition']).strip() == "Lưu ý" else f"Điều kiện bắt buộc phải có trong SQL: {row['condition']}"
                conditions.append(f"{c_name}: {txt}")
            if pd.notna(row.get('formula')):
                res_n = str(row['key_word']) if pd.notna(row['key_word']) else c_name
                formulas.append(f"{res_n} = {row['formula']}")

        # --- ĐÃ CẬP NHẬT: Xử lý cột note cho file Full.txt và Fact_Only.txt ---
        rels = []
        if df_rel is not None:
            for _, r in df_rel[df_rel['from_table'] == table_path].iterrows():
                rel_str = f"{r['from_column']} -> {r['to_table']}.{r['to_column']}"
                if pd.notna(r.get('note')) and str(r['note']).strip() != "" and str(r['note']).lower() != "nan":
                    rel_str += f" (Ghi chú: {str(r['note']).strip()})"
                rels.append(rel_str)

        parts, current, p_idx, i = [], [], 1, 0
        while i < len(rows_content):
            current.append(rows_content[i])
            test_d = {"type": table_type, "description": table_desc, "columns": current} if p_idx == 1 else {"columns": current}
            if len(json.dumps(test_d, ensure_ascii=False)) > max_chars and len(current) > 1:
                current.pop()
                parts.append((f"TABLE_START_P{p_idx}", {"type": table_type, "description": table_desc, "columns": current} if p_idx == 1 else {"columns": current}))
                current, p_idx = [], p_idx + 1
            else: i += 1

        last_p = {"columns": current, "conditions": conditions, "relationships": rels}
        if formulas: last_p["formulas"] = formulas
        if p_idx == 1: last_p = {"type": table_type, "description": table_desc, **last_p}
        parts.append((f"TABLE_START_P{p_idx}", last_p))

        for j, (p_key, p_val) in enumerate(parts):
            final_key = "TABLE_START" if len(parts) == 1 else p_key
            json_str = json.dumps(p_val, ensure_ascii=False, indent=2).replace('\n', '\n  ')
            is_last = (table_idx == len(valid_groups) - 1) and (j == len(parts) - 1)
            output_lines.append(f'  "{final_key}": "{table_path}": {json_str}{"" if is_last else ","}')

    output_lines.append("}")
    with open(output_path, 'w', encoding='utf-8') as f: f.write("\n".join(output_lines))

def export_knowledge_json_full(df_db, df_rel, output_path):
    df_db = df_db.copy()
    df_db['stt'] = pd.to_numeric(df_db['stt'], errors='coerce')
    df_db = df_db.sort_values('stt').reset_index(drop=True)
    df_db = df_db.replace(r'^\s*$', np.nan, regex=True)
    df_db['table_group'] = df_db['full_table_path'].notna().cumsum()

    final_json_data = {}
    grouped = df_db.groupby('table_group', sort=False)
    valid_groups = [g for _, g in grouped if pd.notna(g.iloc[0]['full_table_path'])]

    for group in valid_groups:
        first_row = group.iloc[0]
        table_path = str(first_row['full_table_path'])
        table_entry = {"type": str(first_row['table_type']), "description": str(first_row['table_desctiption']), "columns": [], "conditions": [], "relationships": []}
        table_formulas = []
        
        for _, row in group.iterrows():
            c_name = str(row['column_name'])
            if c_name and c_name != 'nan':
                kw, defn = str(row['key_word']), str(row['definition'])
                if str(row.get('key', '')).lower() == 'yes': defn = f"{defn} (PK của bảng)".strip()
                if str(row.get('value', '')).lower() == 'yes': defn = f"{defn} (Có giá trị cụ thể để so sánh)".strip()
                table_entry["columns"].append(f"{c_name}: {kw} | {defn}")

            if pd.notna(row.get('condition')):
                txt = "Lưu ý người dùng cần filter phù hợp ngữ cảnh" if str(row['condition']).strip() == "Lưu ý" else f"Điều kiện bắt buộc phải có trong SQL: {row['condition']}"
                table_entry["conditions"].append(f"{c_name}: {txt}")
            if pd.notna(row.get('formula')):
                res_n = str(row['key_word']) if pd.notna(row['key_word']) else c_name
                table_formulas.append(f"{res_n} = {row['formula']}")

        # --- ĐÃ CẬP NHẬT: Xử lý cột note cho file Full_json.txt ---
        rels = []
        if df_rel is not None:
            for _, r in df_rel[df_rel['from_table'] == table_path].iterrows():
                rel_str = f"{r['from_column']} -> {r['to_table']}.{r['to_column']}"
                if pd.notna(r.get('note')) and str(r['note']).strip() != "" and str(r['note']).lower() != "nan":
                    rel_str += f" (Ghi chú: {str(r['note']).strip()})"
                rels.append(rel_str)
                
        table_entry["relationships"] = rels
        if table_formulas: table_entry["formulas"] = table_formulas
        final_json_data[table_path] = table_entry

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(final_json_data, f, ensure_ascii=False, indent=2)

# ==========================================
# 3. THỰC THI CHÍNH (MAIN FLOW)
# ==========================================

try:
    # --- Nạp cấu hình ---
    with open(cred_path, 'r', encoding='utf-8') as f:
        local_scope = {}
        exec(f.read(), {}, local_scope)
        dremio_config = local_scope.get('dremio_config')
    
    if not dremio_config:
        raise ValueError("Không tìm thấy dremio_config.")
    print("✅ Đã nạp cấu hình.")

    # --- Kết nối ODBC ---
    conn_str = (
        f"Driver={dremio_config['driver']};ConnectionType=Direct;HOST={dremio_config['host']};"
        f"PORT={dremio_config['port']};AuthenticationType=Plain;UID={dremio_config['uid']};"
        f"PWD={dremio_config['pwd']};SCHEMA=dwh"
    )
    cnx = pyodbc.connect(conn_str, autocommit=True)
    print("✅ Kết nối Dremio thành công.")

    # --- Tải Metadata ---
    query_db = 'select * from dp.omd.application."omd_bi_workspace"."dify_knowledge_db_v1_test"'
    query_rel = 'select * from dp.omd.application."omd_bi_workspace"."dify_knowledge_relationship_v1_test"'
    
    df_db = pd.read_sql(query_db, cnx)
    df_rel = pd.read_sql(query_rel, cnx)
    print(f"📊 Đã tải Metadata: {len(df_db)} dòng DB, {len(df_rel)} dòng Rel.")

    # --- Chạy đồng bộ và xuất file ---
    val_map = sync_data_from_dremio(df_db, cnx, base_dir)

    # Cả 3 hàm export dưới đây đều đã được áp dụng logic thêm `note` vào danh sách `relationships`
    export_knowledge_txt(df_db, df_rel, os.path.join(base_dir, "Dify_Knowledge_Full.txt"), value_map=None)
    export_knowledge_txt(df_db, df_rel, os.path.join(base_dir, "Dify_Knowledge_Fact_Only.txt"), fact_only=True, value_map=None)
    export_knowledge_json_full(df_db, df_rel, os.path.join(base_dir, "Dify_Knowledge_Full_json.txt"))

    print("\n=== HOÀN TẤT: ĐÃ XUẤT ĐỦ 5 FILE TẠI THƯ MỤC ===")

except Exception as e:
    print(f"❌ LỖI HỆ THỐNG: {e}")

finally:
    if cnx is not None:
        cnx.close()
        print("🔒 Đã đóng kết nối ODBC an toàn.")
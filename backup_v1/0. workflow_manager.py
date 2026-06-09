import subprocess
import sys
import time

# --- CẤU HÌNH ---
PYTHON_EXE = sys.executable

def run_script_with_logs(script_name):
    """
    Chạy file .py tuần tự và hiển thị toàn bộ log (print) trực tiếp ra màn hình.
    """
    print(f"\n{'='*20} 🚀 START: {script_name} {'='*20}")
    start_time = time.time()
    
    try:
        # Chạy tuần tự và để log đẩy thẳng ra terminal hiện tại
        result = subprocess.run(
            [PYTHON_EXE, "-u", script_name], # -u để unbuffered log hiện ngay lập tức
            check=True,
            text=True
        )
        
        duration = round(time.time() - start_time, 2)
        print(f"{'='*20} ✅ FINISH: {script_name} ({duration}s) {'='*20}")
        return True
    except subprocess.CalledProcessError:
        print(f"{'='*20} ❌ FAILED: {script_name} {'='*20}")
        return False

# --- CHƯƠNG TRÌNH CHÍNH (PIPELINE TUẦN TỰ) ---

def main():
    print("🏁 KHỞI ĐỘNG PIPELINE TUẦN TỰ TỪ 1 ĐẾN 5\n")

    # --- BƯỚC 1 ---
    if not run_script_with_logs("1. dify_knowledge_processing.py"):
        print("\n🛑 DỪNG PIPELINE: Bước 1 thất bại.")
        return

    # Nghỉ 2 giây để hệ thống ổn định file dữ liệu
    print("\n⏳ Đang đợi hệ thống ổn định file dữ liệu...")
    time.sleep(2)

    # --- BƯỚC 2 ---
    if not run_script_with_logs("2. dremio_update_db.py"):
        print("\n🛑 DỪNG PIPELINE: Bước 2 thất bại.")
        return

    # --- BƯỚC 4 (Lần chạy đầu tiên) ---
    print("\n🔑 Đang thử lấy token ngầm định tại Bước 4...")
    if not run_script_with_logs("4. get_token_silently.py"):
        
        # NẾU BƯỚC 4 THẤT BẠI: Tiến hành xử lý lỗi (Chạy Bước 3 -> Chạy lại Bước 4)
        print("\n⚠️ Token hết hạn hoặc có lỗi xảy ra. Tiến hành chạy Bước 3 để Setup Session...")
        
        # --- BƯỚC 3 ---
        if not run_script_with_logs("3. setup_session.py"):
            print("\n🛑 DỪNG PIPELINE: Bước 3 (Setup Session) thất bại.")
            return
            
        # --- BƯỚC 4 (Thử lại lần 2) ---
        print("\n🔄 Đang thử lại Bước 4 sau khi đã chạy xong Bước 3...")
        if not run_script_with_logs("4. get_token_silently.py"):
            print("\n🛑 DỪNG PIPELINE: Vẫn thất bại tại Bước 4 sau khi đã Setup Session.")
            return

    # --- BƯỚC 5 ---
    # Luồng chạy sẽ đến được đây nếu Bước 4 chạy thành công (ở lần 1 HOẶC lần 2)
    if not run_script_with_logs("5. push_to_dify.py"):
        print("\n🛑 PIPELINE KẾT THÚC SỚM: Bước 5 thất bại.")
        return

    print("\n" + "✨" * 20)
    print("✨ TOÀN BỘ QUY TRÌNH TUẦN TỰ ĐÃ HOÀN TẤT THÀNH CÔNG THÀNH CÔNG!")
    print("✨" * 20)

if __name__ == "__main__":
    main()
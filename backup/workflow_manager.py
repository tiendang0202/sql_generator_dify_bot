import subprocess
import threading
import sys
import os
import time

# --- Cấu hình ---
PYTHON_EXE = sys.executable  # Tự động lấy đường dẫn Python đang chạy

def run_script(script_name):
    """
    Hàm thực thi một file .py.
    Trả về True nếu exit code = 0 (Thành công).
    Trả về False nếu exit code != 0 (Thất bại).
    """
    print(f"\n--- 🚀 [BẮT ĐẦU] {script_name} ---")
    try:
        # Chạy script và đợi nó kết thúc
        result = subprocess.run([PYTHON_EXE, script_name], check=True)
        print(f"--- ✅ [HOÀN TẤT] {script_name} thành công. ---")
        return True
    except subprocess.CalledProcessError:
        print(f"--- ❌ [LỖI] {script_name} thất bại. ---")
        return False
    except FileNotFoundError:
        print(f"--- ❌ [LỖI] Không tìm thấy file: {script_name} ---")
        return False

# --- LUỒNG 1: DREMIO UPDATE (Nhánh số 5) ---
def branch_dremio_update():
    print("\n[Thread Dremio] Đang bắt đầu cập nhật Dremio cá nhân...")
    run_script("dremio_update_db.py")

# --- LUỒNG 2: DIFY UPDATE (Nhánh 3 -> 2 -> 4) ---
def branch_dify_update():
    print("\n[Thread Dify] Đang bắt đầu quy trình Dify...")
    
    # Bước 3: Thử lấy token âm thầm
    if not run_script("get_token_silently.py"):
        print("⚠️ [Dify] Token/Cookie hết hạn hoặc không tìm thấy. Cần chạy Setup...")
        
        # Bước 2: Setup lại session (Người dùng đăng nhập)
        run_script("setup_session.py")
        
        # Chạy lại Bước 3 sau khi đã setup
        if not run_script("get_token_silently.py"):
            print("🛑 [Dify] Lỗi: Vẫn không lấy được token sau khi setup. Dừng luồng Dify.")
            return

    # Bước 4: Nếu bước 3 thành công (lần đầu hoặc sau khi retry), đẩy dữ liệu lên Dify
    run_script("push_to_dify.py")

# --- CHƯƠNG TRÌNH CHÍNH ---
def main():
    start_time = time.time()
    print("====================================================")
    print("🏁 KHỞI ĐỘNG HỆ THỐNG CẬP NHẬT KIẾN THỨC TỰ ĐỘNG")
    print("====================================================")

    # BƯỚC 1: Xử lý dữ liệu gốc (Luôn chạy đầu tiên và tuần tự)
    if run_script("dify_knowledge_processing.py"):
        
        # BƯỚC TIẾP THEO: Chạy song song hai luồng
        print("\n" + "="*50)
        print("🔀 ĐANG CHẠY SONG SONG: LUỒNG DREMIO & LUỒNG DIFY")
        print("="*50)

        t_dremio = threading.Thread(target=branch_dremio_update, name="DremioThread")
        t_dify = threading.Thread(target=branch_dify_update, name="DifyThread")

        t_dremio.start()
        t_dify.start()

        # Đợi cả hai luồng kết thúc
        t_dremio.join()
        t_dify.join()

        end_time = time.time()
        duration = round(end_time - start_time, 2)
        print("\n" + "="*50)
        print(f"✨ [HOÀN TẤT TOÀN BỘ] Quy trình kết thúc sau {duration} giây.")
        print("====================================================")
    else:
        print("\n🛑 [DỪNG KHẨN CẤP] Bước 1 thất bại. Không thể tiến hành các bước sau.")

if __name__ == "__main__":
    main()
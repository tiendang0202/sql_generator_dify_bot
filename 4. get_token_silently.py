import asyncio
import sys
import os
import json
from playwright.async_api import async_playwright

SAVE_PATH = r"C:\Users\tien.dang_onemount\Desktop\Dify Chat bot - SQL Automation\the last one\final_new_method\final_1"
FILE_NAME = "_dify_credentials.txt"

async def get_token_silently():
    async with async_playwright() as p:
        try:
            context = await p.chromium.launch_persistent_context(
                './user_data', 
                headless=True 
            )
            page = await context.new_page()
            
            print("[-] Đang trích xuất Token và lọc Cookie tinh gọn...")
            await page.goto("https://dify.ops.onemount.com/datasets")
            await page.wait_for_selector("nav", timeout=20000) 
            
            # 1. Trích xuất Cookie và LỌC
            all_cookies = await context.cookies()
            
            # Danh sách các cookie quan trọng cần giữ lại
            # Thường là: phiên làm việc, token của Dify, và Cloudflare Access
            essential_keywords = ['session', 'console_token', 'CF_Authorization', 'GCP_IAP_UID']
            
            filtered_cookies = [
                f"{c['name']}={c['value']}" 
                for c in all_cookies 
                if any(key in c['name'] for key in essential_keywords)
            ]
            
            cookie_str = "; ".join(filtered_cookies)
            
            # 2. Trích xuất Token
            token = await page.evaluate("() => localStorage.getItem('console_token')")
            
            if token and cookie_str:
                data_to_save = {
                    "USER_COOKIE": cookie_str,
                    "CONSOLE_TOKEN": token
                }
                
                full_path = os.path.join(SAVE_PATH, FILE_NAME)
                with open(full_path, "w", encoding="utf-8") as f:
                    json.dump(data_to_save, f, indent=4, ensure_ascii=False)
                
                print(f"✅ Thành công! Cookie đã được lọc bỏ rác (Size: {len(cookie_str)} bytes)")
                print(f"📂 Đã lưu tại: {full_path}")
            else:
                print("❌ Lỗi: Không lấy được data.")
            
            await context.close()
        except Exception as e:
            print(f"⚠️ Lỗi: {e}")

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(get_token_silently())
import asyncio
import sys
from playwright.async_api import async_playwright

async def setup():
    # Đảm bảo dùng Proactor trên Windows để tránh lỗi NotImplementedError
    async with async_playwright() as p:
        # Tạo thư mục 'user_data' để lưu phiên đăng nhập
        context = await p.chromium.launch_persistent_context(
            './user_data', 
            headless=False, # Hiện trình duyệt để bạn thao tác
            viewport={'width': 1280, 'height': 800}
        )
        page = await context.new_page()
        print("[-] Đang mở Dify...")
        await page.goto("https://dify.ops.onemount.com/datasets")
        
        print("\n" + "!"*50)
        print("1. Hãy đăng nhập vào Dify.")
        print("2. Tích chọn 'Remember me' (Ghi nhớ tôi) nếu có.")
        print("3. Sau khi vào đến trang danh sách Knowledge/Datasets, hãy TẮT trình duyệt này.")
        print("!"*50 + "\n")
        
        # Chờ 1 tiếng hoặc cho đến khi bạn tự tay đóng trình duyệt
        try:
            await page.wait_for_timeout(3600000) 
        except:
            pass

if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    asyncio.run(setup())
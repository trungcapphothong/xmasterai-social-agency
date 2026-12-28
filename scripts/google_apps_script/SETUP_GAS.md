# HƯỚNG DẪN TRIỂN KHAI GOOGLE APPS SCRIPT BRIDGE (KHÔNG TỐN PHÍ GCP)

Dành cho tài khoản `trungcapphothong@gmail.com` kết nối trực tiếp tới thư mục Drive `1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g`.

## Các bước cài đặt (3 phút)
1. Đăng nhập `trungcapphothong@gmail.com` và mở [script.google.com](https://script.google.com) → **New Project**.
2. Đổi tên dự án thành `XMasterAI_Social_Agency_Bridge` và dán toàn bộ nội dung file `DriveAgencyBridge.gs` vào `Code.gs`.
3. Vào **Project Settings (Biểu tượng bánh răng)** → **Script Properties** → thêm:
   - Property: `AGENCY_SHARED_SECRET`
   - Value: chuỗi bí mật ngẫu nhiên (ví dụ 32 ký tự).
4. Chọn hàm `initializeAgencyWorkspace` trên thanh công cụ → bấm **Run** và cấp quyền truy cập Google Drive/Sheets (1 lần duy nhất).
5. Bấm **Deploy** → **New deployment** → chọn **Web app**:
   - Execute as: **Me (`trungcapphothong@gmail.com`)**
   - Who has access: **Anyone** (được bảo vệ bởi `AGENCY_SHARED_SECRET`)
6. Copy **Web app URL** dán vào `.env`:
   ```env
   DRIVE_BACKEND=gas_webapp
   GAS_WEBAPP_URL=https://script.google.com/macros/s/.../exec
   GAS_SHARED_SECRET=<chuỗi bí mật bạn vừa đặt>
   ```

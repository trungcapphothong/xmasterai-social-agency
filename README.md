# XMasterAI TMĐ — Social Media Agency Agent (Gradio + Google Colab + Vercel Free + Google Drive)

> **Hệ sinh thái:** XMasterAI TMĐ (*"Con đường làm chủ. Thực học - Thực hành AI mở rộng."*) — **Thầy Trương Minh Điệp**  
> **Tài khoản Google đích:** `trungcapphothong@gmail.com`  
> **Google Drive Root Folder ID:** `1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g` ([Mở thư mục Drive](https://drive.google.com/drive/folders/1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g?usp=sharing))  
> **Nguồn tri thức tham chiếu:** [Bí Quyết Xây Kênh và Kiếm Tiền Mạng Xã Hội](https://notebook.google.com/notebook/851cca29-3230-4907-8d6d-07ce9c57ea4b)

---

## 1. Kiến trúc Đa tác tử & Giao diện Đa chế độ (0đ Chi phí Hạ tầng)

Hệ thống gồm **5 Tác tử AI** (`Strategist` → `Scriptwriter` → `Production` → `Compliance` → `Archivist`) đi kèm **2 giao diện điều khiển trực quan**:

1. **Gradio Studio (`apps/gradio_app.py`) + Google Colab (`notebooks/XMasterAI_Social_Agency_Colab.ipynb`):**
   - Chạy trực tiếp trên Google Colab (có `share=True` tạo Public URL dùng ngay trên máy tính/điện thoại) hoặc máy chủ Ubuntu/Linux Mint nội bộ.
   - Đủ 4 tab: **Cấu hình** · **5 Agent & Lịch 30 ngày CSV** · **Đồng bộ Google Drive** (ưu tiên Drive API qua `credentials.json`/`token.json`/Colab Auth, hỗ trợ đính kèm `.mp4/.srt/.md`, fallback POST sang `Code.gs`) · **Lịch sử & Webhook `n8n` (`thaydiep.app.n8n.cloud`)**.
2. **Web App Tĩnh (`apps/web/` — chạy trên Vercel Hobby / GitHub Pages):**
   - Triển khai miễn phí không timeout serverless; ghi Drive qua `drive-bridge/Code.gs` và offload tác vụ render nặng (`FFmpeg`, `Faster-Whisper`, `Ollama`) sang `n8n` hoặc Ubuntu Home Server.

### 6 Thư mục Chuẩn trong `1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g`
- `00_Quan_Tri_He_Thong/` — Cấu hình, nhật ký xuất bản Google Sheet (`LOG_SHEET_ID`), Brand Guidelines.
- `01_Ke_Hoach_Va_SEO/` — Lịch đăng 30 ngày (`.csv`), bộ từ khóa SEO, hồ sơ JSON 5 Agent.
- `02_Kich_Ban_Va_Content/` — Kịch bản `.md`/`.docx` chia theo `YouTube/`, `TikTok/`, `Facebook_Reels/`, `Shopee_Video/`.
- `03_Media_Va_Video_Output/` — File `.mp4`, `.srt`, `.ass`, giọng đọc TTS và job JSON.
- `04_Affiliate_Va_Kiem_Tien/` — Danh sách link Affiliate, báo cáo Compliance & sổ theo dõi thuế TNCN 10%.
- `05_Thong_Ke_Va_Phan_Tich/` — Bảng KPI hiệu suất & đề xuất tối ưu AI.

---

## 2. Chạy nhanh trên Google Colab (Khuyến nghị)

1. Mở tệp `notebooks/XMasterAI_Social_Agency_Colab.ipynb` bằng **Google Colab** (tài khoản `trungcapphothong@gmail.com`).
2. Chạy lần lượt **6 ô lệnh**:
   - **Bước 1–2:** Mount `google.colab.drive`, xác thực Google Drive API và tự kiểm tra/tạo đủ 6 thư mục con trong `1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g`.
   - **Bước 3–4:** Clone repo `xmasterai-social-agency`, cài `gradio` + `requirements.txt`, nạp khóa tùy chọn từ Colab Secrets (`GEMINI_API_KEY`, `APPS_SCRIPT_WEBHOOK_URL`, `N8N_WEBHOOK_URL`).
   - **Bước 5–6:** Chạy smoke-test Schema và khởi chạy **Gradio (`share=True`)** → nhấn vào đường dẫn **Public URL (`https://*.gradio.live`)** để thao tác trực tiếp.

---

## 3. Chạy cục bộ (Linux Mint / Ubuntu Server / Windows)

```bash
pip install -r requirements.txt
python apps/gradio_app.py              # Mở http://localhost:7860
python apps/gradio_app.py --share      # Kèm Public URL Gradio
```

---

## 4. Deploy Google Apps Script (`drive-bridge/Code.gs`) & Vercel Hobby (`apps/web/`)

- **Apps Script (`drive-bridge/Code.gs`):** Dán vào https://script.google.com (`trungcapphothong@gmail.com`), đặt `AGENCY_API_TOKEN` trong *Project Settings → Script Properties*, chạy `setupAgencyWorkspace()` 1 lần, rồi **Deploy → Web app** (*Execute as: Me*, *Who has access: Anyone*).
- **Push GitHub an toàn:**
  ```bash
  chmod +x scripts/push_github.sh
  ./scripts/push_github.sh https://github.com/trungcapphothong/xmasterai-social-agency.git
  ```
- **Vercel Hobby:** Import repo `trungcapphothong/xmasterai-social-agency` → đặt **Root Directory:** `apps/web` → để trống Build Command → **Deploy**.

---

## 5. Bảo mật & Giới hạn Miễn Phí
- `.gitignore`, `scripts/push_github.sh` và GitHub Actions (`.github/workflows/validate-and-sync.yml`) tự động chặn commit `.env`, `credentials.json`, `token.json`, API key và file media nặng (`*.mp4`, `*.wav`, `*.srt`, `*.ass`).
- Không chạy `FFmpeg`/`Faster-Whisper`/`Ollama` trên Vercel Serverless; mọi job nặng được chuyển qua webhook sang `n8n` (`thaydiep.app.n8n.cloud`) hoặc chạy trên Google Colab / Ubuntu Home Server.

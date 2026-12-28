# XMasterAI TMĐ — Social Media Agency Agent (GitHub + Vercel Free + Google Drive)

> **Hệ sinh thái:** XMasterAI TMĐ (*"Con đường làm chủ. Thực học - Thực hành AI mở rộng."*) — **Thầy Trương Minh Điệp**  
> **Tài khoản Google đích:** `trungcapphothong@gmail.com`  
> **Google Drive Root Folder ID:** `1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g`  
> **Thư mục Drive:** https://drive.google.com/drive/folders/1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g

---

## 1. Kiến trúc Hybrid Miễn Phí (Zero-Cost Production Architecture)

Hệ thống kết hợp **Web App điều khiển 5 Agent chạy trên Vercel Hobby (hoặc GitHub Pages)** với **Google Apps Script Bridge** để ghi trực tiếp vào Google Drive, đồng thời **tách hoàn toàn tác vụ render video nặng (`FFmpeg`, `Faster-Whisper`, `Ollama`)** sang **n8n (`thaydiep.app.n8n.cloud`)** hoặc **Ubuntu Home Server** (192.168.1.168):

```text
[Trình duyệt / Vercel Hobby Web App (apps/web/)]
   ├── Điều khiển 5 Agent: Strategist -> Scriptwriter -> Production -> Compliance -> Archivist
   ├── Tùy chọn gọi Gemini API trực tiếp (BYOK lưu ở localStorage) hoặc chạy Offline Template 0đ
   ├── [POST JSON + Token] ──► Google Apps Script Web App (drive-bridge/Code.gs)
   │                             └── Tự tạo & ghi vào 6 thư mục trong 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g
   │                             └── Tự động ghi Nhật ký xuất bản vào Google Sheet (LOG_SHEET_ID)
   └── [POST Job JSON] ───────► n8n Webhook (thaydiep.app.n8n.cloud) / Ubuntu Home Server
                                 └── Chạy Edge-TTS + Faster-Whisper + FFmpeg (NVENC/VAAPI/libx264)
```

### 6 Thư mục Chuẩn trong `1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g`
1. `00_Quan_Tri_He_Thong/` — Cấu hình, nhật ký xuất bản (Google Sheet), manifest & Brand Guidelines.
2. `01_Ke_Hoach_Va_SEO/` — Lịch đăng 30 ngày, bộ từ khóa SEO, báo cáo đối thủ.
3. `02_Kich_Ban_Va_Content/` — Kịch bản `.md`/`.docx` chia theo `YouTube/`, `TikTok/`, `Facebook_Reels/`, `Shopee_Video/`.
4. `03_Media_Va_Video_Output/` — Giọng đọc TTS, phụ đề `.SRT`/`.ASS`, job JSON & video `.MP4` (từ Ubuntu Server/n8n).
5. `04_Affiliate_Va_Kiem_Tien/` — Danh sách link Affiliate, báo cáo kiểm duyệt Compliance & sổ theo dõi thuế TNCN 10%.
6. `05_Thong_Ke_Va_Phan_Tich/` — Bảng KPI hiệu suất & đề xuất tối ưu từ AI.

---

## 2. Cấu trúc Dự án

```text
xmasterai-social-agency/
├── README.md
├── .gitignore
├── .env.example
├── .github/
│   └── workflows/
│       └── validate-and-sync.yml        # CI kiểm tra file, validate JSON/Schema, test webhook
├── agents/
│   ├── prompts/agency_prompts.json      # System Prompt chuẩn R-C-D-S-O cho 5 Agent
│   └── schemas/output_schema.json       # JSON Schema 2020-12 kiểm định đầu ra
├── apps/
│   └── web/
│       ├── index.html                   # Giao diện Web App tiếng Việt điều khiển 5 Agent
│       ├── styles.css                   # Giao diện Responsive chuẩn XMasterAI TMĐ
│       ├── app.js                       # Engine 5 Agent (Gemini API + Offline), Compliance & Drive Sync
│       └── vercel.json                  # Cấu hình static/SPA & Security Headers cho Vercel Hobby
├── drive-bridge/
│   └── Code.gs                          # Google Apps Script Web App (doGet + doPost + Sheet Log)
├── scripts/
│   └── push_github.sh                   # Script Git an toàn có quét secret trước khi push
└── src/xmasterai_agency/                # (Tùy chọn) Python Faceless Worker cho Ubuntu Home Server
```

---

## 3. Hướng dẫn Triển khai (Deploy)

### Bước A — Triển khai Google Apps Script (`drive-bridge/Code.gs`)
1. Đăng nhập tài khoản **`trungcapphothong@gmail.com`** tại https://script.google.com → **Dự án mới** (đặt tên `XMasterAI_Drive_Bridge`).
2. Dán toàn bộ nội dung [drive-bridge/Code.gs](drive-bridge/Code.gs) vào `Code.gs` và lưu (`Ctrl + S`).
3. Vào **Cài đặt dự án (Project Settings)** → **Thuộc tính tập lệnh (Script Properties)** → thêm:
   - `AGENCY_API_TOKEN`: chuỗi bí mật ngẫu nhiên (tối thiểu 32 ký tự, ví dụ `xma_tmd_2026_...`).
   - `ROOT_FOLDER_ID`: `1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g`
4. Quay lại trình soạn thảo, chọn hàm **`setupAgencyWorkspace`** → bấm **Chạy (Run)** và cấp quyền Google Drive + Google Sheets. Hàm sẽ tự tạo đủ 6 thư mục con và 1 Google Sheet `XMasterAI_TMD_Nhat_Ky_Xuat_Ban` rồi tự lưu `LOG_SHEET_ID`.
5. Bấm **Triển khai (Deploy)** → **Triển khai mới (New deployment)** → chọn **Ứng dụng web (Web app)**:
   - *Thực thi với tư cách:* **Tôi (`trungcapphothong@gmail.com`)**
   - *Ai có quyền truy cập:* **Bất kỳ ai (Anyone)**
   - Sao chép **URL ứng dụng web** (`/exec`).

### Bước B — Đẩy mã nguồn lên GitHub (`xmasterai-social-agency`)
**Trên Linux / macOS / Git Bash:**
```bash
chmod +x scripts/push_github.sh
./scripts/push_github.sh https://github.com/trungcapphothong/xmasterai-social-agency.git
```

**Trên Windows PowerShell:**
```powershell
git init
git branch -M main
# Kiểm tra chắc chắn KHÔNG có .env hay credentials.json được theo dõi
git status --short
git add .
git commit -m "feat: khoi tao he thong XMasterAI Social Agency Agent (Vercel + Google Drive)"
git remote add origin https://github.com/trungcapphothong/xmasterai-social-agency.git
git push -u origin main
```

### Bước C — Deploy miễn phí lên Vercel Hobby (hoặc GitHub Pages)
1. Truy cập https://vercel.com → **Add New Project** → Import repo `trungcapphothong/xmasterai-social-agency`.
2. Cấu hình:
   - **Framework Preset:** `Other`
   - **Root Directory:** `apps/web`
   - **Build Command:** *(để trống — thuần tĩnh HTML/CSS/JS tải siêu nhanh)*
   - **Output Directory:** `.`
3. Bấm **Deploy** → nhận đường dẫn live `https://xmasterai-social-agency.vercel.app`.
4. Mở Web App → bấm **Cấu hình kết nối** → dán `APPS_SCRIPT_WEBHOOK_URL`, `AGENCY_API_TOKEN`, tùy chọn `GEMINI_API_KEY` và `N8N_WEBHOOK_URL` (lưu cục bộ trên `localStorage` của trình duyệt thầy, không bao giờ gửi về GitHub).

---

## 4. Bảo mật & Giới hạn Gói Miễn Phí (Cần nắm rõ)

### Nguyên tắc Bảo mật
- **Tuyệt đối không commit** `.env`, `credentials.json`, `token.json` hoặc bất kỳ API Key nào lên GitHub (đã chặn ở `.gitignore`, `scripts/push_github.sh` và GitHub Actions CI).
- Mọi request ghi Google Drive đều bắt buộc kiểm tra `AGENCY_API_TOKEN` lưu trong `PropertiesService` của Apps Script.
- `GEMINI_API_KEY` nếu nhập trên Web App chỉ lưu trong `localStorage` của trình duyệt cá nhân và gọi trực tiếp từ trình duyệt sang Google Generative Language API.

### Giới hạn Gói Miễn phí & Giải pháp Kiến trúc
| Nền tảng | Giới hạn gói Free | Cách hệ thống XMasterAI TMĐ xử lý |
| :--- | :--- | :--- |
| **Vercel Hobby** | Chỉ dùng cá nhân/phi thương mại; giới hạn 100 GB băng thông/tháng; Serverless Function tối đa 10s–60s và không có GPU/FFmpeg | Web App hoàn toàn tĩnh (`apps/web/`), **0 serverless timeout**. Mọi tác vụ render `FFmpeg`/`Faster-Whisper`/`Ollama` được chuyển (offload) qua webhook sang `n8n` hoặc Ubuntu Server nội bộ. |
| **GitHub Actions** | 2.000 phút/tháng cho private repo (không giới hạn cho public repo) | Workflow `validate-and-sync.yml` chỉ chạy kiểm tra cú pháp & JSON Schema mất ~15 giây/lần. |
| **Google Apps Script** | Thời gian chạy tối đa 6 phút/lần; giới hạn gọi UrlFetch/Drive theo hạn mức Google cá nhân | Mỗi lần lưu chỉ ghi 1–3 tệp văn bản nhẹ (`.md`, `.json`, `.csv`), thời gian thực thi < 2 giây. |

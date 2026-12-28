#!/usr/bin/env bash
# ==============================================================================
# XMasterAI TMĐ — Safe Git Initialization & Push Script
# Tự động kiểm tra bảo mật (chặn .env, credentials, token, API key, file media)
# trước khi commit và push lên GitHub.
#
# Cách dùng:
#   ./scripts/push_github.sh [REMOTE_URL] [COMMIT_MESSAGE]
# Ví dụ:
#   ./scripts/push_github.sh https://github.com/trungcapphothong/xmasterai-social-agency.git
# ==============================================================================

set -euo pipefail

REMOTE_URL="${1:-https://github.com/trungcapphothong/xmasterai-social-agency.git}"
COMMIT_MSG="${2:-feat: khoi tao he thong XMasterAI Social Agency Agent (Vercel Free + Google Drive)}"
BRANCH="main"

echo "=== [1/5] Kiểm tra thư mục dự án ==="
if [ ! -f "README.md" ] || [ ! -f "drive-bridge/Code.gs" ] || [ ! -f "apps/web/index.html" ]; then
  echo "[LỖI] Hãy chạy script từ thư mục gốc của dự án xmasterai-social-agency."
  exit 1
fi

echo "=== [2/5] Khởi tạo Git repository (nếu chưa có) ==="
if [ ! -d ".git" ]; then
  git init
  git branch -M "${BRANCH}"
fi

echo "=== [3/5] Quét bảo mật trước khi stage & commit ==="
git add -A

# 3a. Chặn tệp bí mật và tệp media nặng bị staged
FORBIDDEN_FILES=$(git diff --cached --name-only | grep -E '(^|/)\.env($|\.[^e])|credentials\.json$|token\.json$|client_secret.*\.json$|\.(mp4|wav|mp3|srt|ass)$' || true)
if [ -n "${FORBIDDEN_FILES}" ]; then
  echo "[CHẶN BẢO MẬT] Phát hiện tệp nhạy cảm hoặc media tạm đang được stage:"
  echo "${FORBIDDEN_FILES}"
  git reset HEAD -- >/dev/null 2>&1 || true
  echo "Đã hủy stage. Vui lòng kiểm tra lại .gitignore trước khi push."
  exit 1
fi

# 3b. Quét nội dung diff đã stage tìm chuỗi API Key thật
LEAKED_SECRETS=$(git diff --cached -- . ':(exclude)scripts/push_github.sh' ':(exclude).github/workflows/validate-and-sync.yml' \
  | grep -E '^\+.*(AIza[0-9A-Za-z_-]{35}|sk-[A-Za-z0-9]{20,}|BEGIN (RSA |EC )?PRIVATE KEY)' || true)
if [ -n "${LEAKED_SECRETS}" ]; then
  echo "[CHẶN BẢO MẬT] Phát hiện chuỗi nghi ngờ là API Key / Private Key trong thay đổi!"
  echo "${LEAKED_SECRETS}"
  git reset HEAD -- >/dev/null 2>&1 || true
  exit 1
fi
echo "[OK] Quét bảo mật sạch (0 tệp nhạy cảm, 0 API key bị lọt)."

echo "=== [4/5] Tạo commit ==="
if git diff --cached --quiet; then
  echo "[INFO] Không có thay đổi mới để commit."
else
  git commit -m "${COMMIT_MSG}"
fi

echo "=== [5/5] Cấu hình remote & đẩy lên GitHub ==="
if git remote get-url origin >/dev/null 2>&1; then
  git remote set-url origin "${REMOTE_URL}"
else
  git remote add origin "${REMOTE_URL}"
fi

git branch -M "${BRANCH}"
echo "Đang push nhánh '${BRANCH}' lên ${REMOTE_URL}..."
git push -u origin "${BRANCH}"
echo "[HOÀN TẤT] Đã đẩy mã nguồn an toàn lên GitHub!"

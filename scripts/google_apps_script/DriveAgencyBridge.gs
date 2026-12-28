/**
 * ==============================================================================
 * XMasterAI TMĐ — Google Apps Script Bridge cho Social Media Agency Agent
 * Tài khoản đích: trungcapphothong@gmail.com
 * Root Folder ID: 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g
 * ==============================================================================
 * Hướng dẫn nhanh:
 * 1. Vào https://script.google.com bằng tài khoản trungcapphothong@gmail.com
 * 2. Dán toàn bộ mã này vào Code.gs -> Lưu dự án "XMasterAI_Social_Agency_Bridge"
 * 3. Đặt khóa bí mật trong Project Settings -> Script Properties:
 *      AGENCY_SHARED_SECRET = <chuỗi bí mật dài >= 24 ký tự>
 * 4. Chạy hàm initializeAgencyWorkspace() 1 lần để kiểm tra cây 6 thư mục & tạo Google Sheet quản trị.
 * 5. Deploy -> New deployment -> Web app -> Execute as: Me -> Who has access: Anyone -> Copy URL vào .env (GAS_WEBAPP_URL).
 */

const ROOT_FOLDER_ID = '1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g';

const STANDARD_FOLDERS = [
  '00_Quan_Tri_He_Thong',
  '01_Ke_Hoach_Va_SEO',
  '02_Kich_Ban_Va_Content',
  '03_Media_Va_Video_Output',
  '04_Affiliate_Va_Kiem_Tien',
  '05_Thong_Ke_Va_Phan_Tich',
];

const PLATFORM_SUBFOLDERS = ['YouTube', 'TikTok', 'Facebook_Reels', 'Shopee_Video'];

/**
 * Khởi tạo thủ công cây 6 thư mục + 4 thư mục con nền tảng + Google Sheet theo dõi trung tâm.
 */
function initializeAgencyWorkspace() {
  const root = DriveApp.getFolderById(ROOT_FOLDER_ID);
  const folderMap = { root: ROOT_FOLDER_ID };

  STANDARD_FOLDERS.forEach(function (name) {
    folderMap[name] = ensureChildFolder_(root, name).getId();
  });

  const scriptsFolder = DriveApp.getFolderById(folderMap['02_Kich_Ban_Va_Content']);
  PLATFORM_SUBFOLDERS.forEach(function (subName) {
    folderMap['02_Kich_Ban_Va_Content/' + subName] = ensureChildFolder_(scriptsFolder, subName).getId();
  });

  // Tạo Google Sheet tổng hợp KPI & Affiliate trong 05_Thong_Ke_Va_Phan_Tich nếu chưa có
  const analyticsFolder = DriveApp.getFolderById(folderMap['05_Thong_Ke_Va_Phan_Tich']);
  const sheetName = 'XMasterAI_TMD_Master_Tracker';
  if (!findFileByName_(analyticsFolder, sheetName)) {
    const ss = SpreadsheetApp.create(sheetName);
    const s1 = ss.getActiveSheet();
    s1.setName('Lich_Dang_30_Ngay');
    s1.appendRow(['Ngày', 'Mã nội dung', 'Trụ cột', 'Nền tảng', 'Chủ đề', 'Từ khóa SEO', 'Trạng thái', 'Link Drive']);

    const s2 = ss.insertSheet('Affiliate_Va_Thue');
    s2.appendRow(['Tháng', 'Nguồn thu', 'Mã SP', 'Click', 'Đơn hàng', 'Doanh thu gộp', 'Thuế TNCN 10%', 'Thực nhận']);

    const s3 = ss.insertSheet('KPI_Hieu_Suat');
    s3.appendRow(['Mã nội dung', 'Nền tảng', 'Views', 'CTR (%)', 'Hook 3s (%)', 'Save/Share', 'Đề xuất AI']);

    const file = DriveApp.getFileById(ss.getId());
    file.moveTo(analyticsFolder);
    folderMap['master_tracker_sheet_id'] = ss.getId();
  }

  Logger.log(JSON.stringify(folderMap, null, 2));
  return folderMap;
}

/**
 * Web App Endpoint nhận lệnh từ Python DriveArchivistAgent (DRIVE_BACKEND=gas_webapp).
 */
function doPost(e) {
  try {
    const req = JSON.parse(e.postData.contents || '{}');
    const expectedSecret = PropertiesService.getScriptProperties().getProperty('AGENCY_SHARED_SECRET') || '';
    if (expectedSecret && req.secret !== expectedSecret) {
      return jsonResponse_({ ok: false, error: 'Unauthorized: invalid shared secret' });
    }

    const action = req.action;
    if (action === 'init_workspace') {
      return jsonResponse_({ ok: true, folders: initializeAgencyWorkspace() });
    }

    if (action === 'list_children') {
      const parent = DriveApp.getFolderById(req.parent_id || ROOT_FOLDER_ID);
      const items = [];
      const folders = parent.getFolders();
      while (folders.hasNext()) {
        const f = folders.next();
        items.push({ id: f.getId(), name: f.getName(), mimeType: 'application/vnd.google-apps.folder', url: f.getUrl() });
      }
      const files = parent.getFiles();
      while (files.hasNext()) {
        const fl = files.next();
        items.push({ id: fl.getId(), name: fl.getName(), mimeType: fl.getMimeType(), url: fl.getUrl() });
      }
      return jsonResponse_({ ok: true, items: items });
    }

    if (action === 'ensure_folder') {
      const parent = DriveApp.getFolderById(req.parent_id || ROOT_FOLDER_ID);
      const folder = ensureChildFolder_(parent, req.name);
      return jsonResponse_({ ok: true, folder_id: folder.getId(), url: folder.getUrl() });
    }

    if (action === 'upload_or_update') {
      const parent = DriveApp.getFolderById(req.parent_id || ROOT_FOLDER_ID);
      const bytes = Utilities.base64Decode(req.content_base64);
      const blob = Utilities.newBlob(bytes, req.mime_type || 'application/octet-stream', req.filename);

      const existing = findFileByName_(parent, req.filename);
      if (existing) {
        // Cập nhật nội dung bằng cách thay thế bản cũ cùng thư mục
        const newFile = parent.createFile(blob);
        existing.setTrashed(true);
        return jsonResponse_({ ok: true, file_id: newFile.getId(), url: newFile.getUrl(), mode: 'updated' });
      }
      const created = parent.createFile(blob);
      return jsonResponse_({ ok: true, file_id: created.getId(), url: created.getUrl(), mode: 'uploaded' });
    }

    return jsonResponse_({ ok: false, error: 'Unknown action: ' + action });
  } catch (err) {
    return jsonResponse_({ ok: false, error: String(err) });
  }
}

function ensureChildFolder_(parentFolder, name) {
  const it = parentFolder.getFoldersByName(name);
  if (it.hasNext()) return it.next();
  return parentFolder.createFolder(name);
}

function findFileByName_(parentFolder, filename) {
  const it = parentFolder.getFilesByName(filename);
  return it.hasNext() ? it.next() : null;
}

function jsonResponse_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

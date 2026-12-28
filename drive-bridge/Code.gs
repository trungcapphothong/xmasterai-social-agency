/**
 * ==============================================================================
 * XMasterAI TMĐ — Google Drive Bridge (Google Apps Script Web App)
 * Chủ sở hữu: Thầy Trương Minh Điệp (trungcapphothong@gmail.com)
 * Google Drive Root Folder ID: 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g
 * ==============================================================================
 *
 * HƯỚNG DẪN CÀI ĐẶT NHANH:
 * 1. Đăng nhập trungcapphothong@gmail.com -> https://script.google.com -> Dự án mới.
 * 2. Dán toàn bộ mã này vào Code.gs.
 * 3. Vào Cài đặt dự án (Project Settings) -> Thuộc tính tập lệnh (Script Properties):
 *      - AGENCY_API_TOKEN : <chuỗi bí mật >= 32 ký tự> (BẮT BUỘC để xác thực POST)
 *      - LOG_SHEET_ID     : <ID Google Sheet ghi log> (TÙY CHỌN; chạy setupAgencyWorkspace() để tự tạo)
 *      - ROOT_FOLDER_ID   : 1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g (tùy chọn ghi đè)
 * 4. Chạy hàm setupAgencyWorkspace() 1 lần để cấp quyền và khởi tạo 6 thư mục + Log Sheet.
 * 5. Triển khai (Deploy) -> Triển khai mới (New deployment) -> Ứng dụng web (Web app):
 *      - Thực thi với tư cách: Tôi (trungcapphothong@gmail.com)
 *      - Ai có quyền truy cập: Bất kỳ ai (Anyone) — đã bảo vệ bằng AGENCY_API_TOKEN.
 */

const DEFAULT_ROOT_FOLDER_ID = '1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g';
const OWNER_EMAIL = 'trungcapphothong@gmail.com';
const SERVICE_NAME = 'XMasterAI-TMD-Drive-Bridge';
const SERVICE_VERSION = '2.0.0';

const STANDARD_FOLDERS = [
  '00_Quan_Tri_He_Thong',
  '01_Ke_Hoach_Va_SEO',
  '02_Kich_Ban_Va_Content',
  '03_Media_Va_Video_Output',
  '04_Affiliate_Va_Kiem_Tien',
  '05_Thong_Ke_Va_Phan_Tich',
];

const PLATFORM_SUBFOLDERS = [
  'YouTube',
  'TikTok',
  'Facebook_Reels',
  'Shopee_Video',
];

const ALLOWED_EXTENSIONS = {
  md: 'text/markdown',
  json: 'application/json',
  csv: 'text/csv',
  txt: 'text/plain',
};

/**
 * Hàm chạy 1 lần trong Apps Script Editor để:
 * - Khởi tạo đủ 6 thư mục chuẩn + 4 thư mục con nền tảng trong Root Folder.
 * - Tự động tạo Google Sheet nhật ký xuất bản trong 00_Quan_Tri_He_Thong và lưu LOG_SHEET_ID.
 */
function setupAgencyWorkspace() {
  const props = PropertiesService.getScriptProperties();
  const rootId = props.getProperty('ROOT_FOLDER_ID') || DEFAULT_ROOT_FOLDER_ID;
  const folderMap = ensureAllStandardFolders_(rootId);

  let logSheetId = props.getProperty('LOG_SHEET_ID') || '';
  if (!logSheetId) {
    const adminFolder = DriveApp.getFolderById(folderMap['00_Quan_Tri_He_Thong']);
    const sheetTitle = 'XMasterAI_TMD_Nhat_Ky_Xuat_Ban';
    const existing = findFileByName_(adminFolder, sheetTitle);
    if (existing) {
      logSheetId = existing.getId();
    } else {
      const ss = SpreadsheetApp.create(sheetTitle);
      const sheet = ss.getActiveSheet();
      sheet.setName('Nhat_Ky_Luu_Drive');
      sheet.appendRow([
        'Thời gian (ISO)',
        'Mã nội dung',
        'Nền tảng',
        'Trụ cột',
        'Thư mục đích',
        'Tên tệp',
        'Hành động',
        'Trạng thái Kiểm duyệt',
        'Điểm rủi ro',
        'Có Affiliate minh bạch',
        'File ID',
        'Liên kết Drive',
      ]);
      sheet.setFrozenRows(1);
      const nbSheet = ss.insertSheet('Notebook_Sync_Log');
      nbSheet.appendRow([
        'Thời gian (ISO)',
        'Thư mục nguồn',
        'Tên Notebook (.ipynb)',
        'File ID',
        'webViewLink',
        'colabUrl',
        'Trạng thái',
      ]);
      nbSheet.setFrozenRows(1);
      const file = DriveApp.getFileById(ss.getId());
      file.moveTo(adminFolder);
      logSheetId = ss.getId();
    }
    props.setProperty('LOG_SHEET_ID', logSheetId);
  }

  const summary = {
    ok: true,
    service: SERVICE_NAME,
    rootFolderId: rootId,
    logSheetId: logSheetId,
    folders: folderMap,
    hasApiToken: Boolean(props.getProperty('AGENCY_API_TOKEN')),
    timestamp: new Date().toISOString(),
  };
  Logger.log(JSON.stringify(summary, null, 2));
  return summary;
}

/**
 * Tìm tệp .ipynb mới nhất trong thư mục 00_Quan_Tri_He_Thong và chuẩn hóa colabUrl.
 */
function findLatestNotebookInAdmin_(rootFolder) {
  const adminIt = rootFolder.getFoldersByName('00_Quan_Tri_He_Thong');
  if (!adminIt.hasNext()) return null;
  const adminFolder = adminIt.next();
  const files = adminFolder.getFiles();
  let latest = null;

  while (files.hasNext()) {
    const f = files.next();
    const name = f.getName();
    const mime = f.getMimeType();
    if (name.toLowerCase().endsWith('.ipynb') || mime === 'application/vnd.google.colaboratory') {
      if (!latest || f.getLastUpdated().getTime() > latest.getLastUpdated().getTime()) {
        latest = f;
      }
    }
  }
  if (!latest) return null;
  const fid = latest.getId();
  return {
    fileId: fid,
    fileName: latest.getName(),
    mimeType: latest.getMimeType(),
    webViewLink: latest.getUrl(),
    colabUrl: 'https://colab.research.google.com/drive/' + fid + '?usp=sharing',
    modifiedTime: latest.getLastUpdated().toISOString(),
    sourceFolder: '00_Quan_Tri_He_Thong',
    logSheetTab: 'Notebook_Sync_Log',
  };
}

/**
 * GET Endpoint: Kiểm tra trạng thái hoạt động (Healthcheck) và trả về latestNotebook trong 00_Quan_Tri_He_Thong.
 * Không tiết lộ token bí mật.
 */
function doGet(e) {
  try {
    const props = PropertiesService.getScriptProperties();
    const rootId = (e && e.parameter && e.parameter.folderId) || props.getProperty('ROOT_FOLDER_ID') || DEFAULT_ROOT_FOLDER_ID;
    const rootFolder = DriveApp.getFolderById(rootId);

    const existingFolders = [];
    const it = rootFolder.getFolders();
    while (it.hasNext()) {
      const f = it.next();
      existingFolders.push({ name: f.getName(), id: f.getId() });
    }

    const latestNotebook = findLatestNotebookInAdmin_(rootFolder);

    return buildJsonResponse_({
      ok: true,
      service: SERVICE_NAME,
      version: SERVICE_VERSION,
      account: OWNER_EMAIL,
      rootFolderId: rootId,
      rootFolderName: rootFolder.getName(),
      standardFoldersExpected: STANDARD_FOLDERS,
      foldersFound: existingFolders.length,
      latestNotebook: latestNotebook,
      logSheetConfigured: Boolean(props.getProperty('LOG_SHEET_ID')),
      tokenConfigured: Boolean(props.getProperty('AGENCY_API_TOKEN')),
      timestamp: new Date().toISOString(),
    });
  } catch (err) {
    return buildJsonResponse_({
      ok: false,
      error: 'Healthcheck thất bại: ' + String(err),
      timestamp: new Date().toISOString(),
    });
  }
}

/**
 * POST Endpoint: Nhận yêu cầu có xác thực token để tạo thư mục, lưu tệp (.md/.json/.csv) và ghi log Sheet.
 * Hỗ trợ cả Content-Type: application/json và text/plain;charset=utf-8 (tránh CORS preflight từ trình duyệt).
 */
function doPost(e) {
  try {
    if (!e || !e.postData || !e.postData.contents) {
      return buildJsonResponse_({ ok: false, error: 'Thiếu dữ liệu body trong yêu cầu POST.' });
    }

    const payload = JSON.parse(e.postData.contents);
    const props = PropertiesService.getScriptProperties();
    const expectedToken = (props.getProperty('AGENCY_API_TOKEN') || '').trim();

    if (!expectedToken) {
      return buildJsonResponse_({
        ok: false,
        error: 'Chưa cấu hình AGENCY_API_TOKEN trong Script Properties của Apps Script.',
      });
    }

    const providedToken = String(payload.token || '').trim();
    if (!providedToken || providedToken !== expectedToken) {
      return buildJsonResponse_({
        ok: false,
        error: 'Xác thực thất bại (401): Token không hợp lệ.',
      });
    }

    const rootId = String(payload.rootFolderId || props.getProperty('ROOT_FOLDER_ID') || DEFAULT_ROOT_FOLDER_ID).trim();
    const folderMap = ensureAllStandardFolders_(rootId);
    const action = String(payload.action || 'save_file').trim();

    if (action === 'init_folders') {
      return buildJsonResponse_({
        ok: true,
        action: 'init_folders',
        rootFolderId: rootId,
        folders: folderMap,
        timestamp: new Date().toISOString(),
      });
    }

    if (action === 'save_batch') {
      const files = Array.isArray(payload.files) ? payload.files : [];
      if (files.length === 0) {
        return buildJsonResponse_({ ok: false, error: 'Danh sách files rỗng.' });
      }
      const results = files.map(function (item) {
        return saveSingleFile_(item, folderMap, props);
      });
      return buildJsonResponse_({
        ok: true,
        action: 'save_batch',
        count: results.length,
        results: results,
        fileId: results[0].fileId,
        url: results[0].url,
        folder: results[0].folder,
        timestamp: new Date().toISOString(),
      });
    }

    const saved = saveSingleFile_(payload, folderMap, props);
    return buildJsonResponse_(saved);
  } catch (err) {
    return buildJsonResponse_({
      ok: false,
      error: 'Lỗi xử lý doPost: ' + String(err),
      timestamp: new Date().toISOString(),
    });
  }
}

/**
 * Lưu 1 tệp (.md / .json / .csv) vào đúng thư mục chuẩn và ghi nhật ký Google Sheet nếu có LOG_SHEET_ID.
 */
function saveSingleFile_(item, folderMap, props) {
  const folderName = String(item.folder || '02_Kich_Ban_Va_Content').trim();
  if (STANDARD_FOLDERS.indexOf(folderName) === -1) {
    throw new Error('Thư mục đích không hợp lệ: ' + folderName + '. Chỉ cho phép 6 thư mục chuẩn XMasterAI.');
  }

  let targetFolder = DriveApp.getFolderById(folderMap[folderName]);
  let resolvedFolderPath = folderName;

  if (item.subfolder) {
    const cleanSub = sanitizeName_(String(item.subfolder));
    if (cleanSub) {
      targetFolder = ensureChildFolder_(targetFolder, cleanSub);
      resolvedFolderPath = folderName + '/' + cleanSub;
    }
  }

  const fileName = sanitizeFileName_(String(item.fileName || 'xmasterai_output.md'));
  const ext = getExtension_(fileName);
  const mimeType = item.mimeType || ALLOWED_EXTENSIONS[ext];
  if (!mimeType) {
    throw new Error('Định dạng tệp không được phép (.' + ext + '). Chỉ hỗ trợ .md, .json, .csv, .txt.');
  }

  const content = typeof item.content === 'string' ? item.content : JSON.stringify(item.content || {}, null, 2);
  const overwrite = item.overwrite !== false;

  const existing = findFileByName_(targetFolder, fileName);
  let savedFile;
  let writeMode = 'created';

  if (existing && overwrite) {
    existing.setContent(content);
    savedFile = existing;
    writeMode = 'updated';
  } else {
    const blob = Utilities.newBlob(content, mimeType, fileName);
    savedFile = targetFolder.createFile(blob);
  }

  const meta = item.metadata || {};
  const logged = appendAuditLog_(props, {
    timestamp: new Date().toISOString(),
    contentId: meta.contentId || '',
    platform: meta.platform || '',
    pillar: meta.pillar || '',
    folder: resolvedFolderPath,
    fileName: savedFile.getName(),
    writeMode: writeMode,
    complianceStatus: meta.complianceStatus || '',
    riskScore: meta.riskScore !== undefined ? meta.riskScore : '',
    affiliateDisclosed: meta.affiliateDisclosed ? 'Có' : 'Không',
    fileId: savedFile.getId(),
    url: savedFile.getUrl(),
  });

  return {
    ok: true,
    fileId: savedFile.getId(),
    url: savedFile.getUrl(),
    folder: resolvedFolderPath,
    folderId: targetFolder.getId(),
    fileName: savedFile.getName(),
    writeMode: writeMode,
    loggedToSheet: logged,
    timestamp: new Date().toISOString(),
  };
}

/**
 * Đảm bảo đủ 6 thư mục gốc + 4 thư mục nền tảng bên trong 02_Kich_Ban_Va_Content.
 */
function ensureAllStandardFolders_(rootId) {
  const root = DriveApp.getFolderById(rootId);
  const map = { root: rootId };

  STANDARD_FOLDERS.forEach(function (name) {
    map[name] = ensureChildFolder_(root, name).getId();
  });

  const scriptsFolder = DriveApp.getFolderById(map['02_Kich_Ban_Va_Content']);
  PLATFORM_SUBFOLDERS.forEach(function (platformName) {
    ensureChildFolder_(scriptsFolder, platformName);
  });

  return map;
}

/**
 * Ghi log vào Google Sheet nếu đã cấu hình LOG_SHEET_ID trong Script Properties.
 */
function appendAuditLog_(props, entry) {
  const sheetId = (props.getProperty('LOG_SHEET_ID') || '').trim();
  if (!sheetId) return false;

  try {
    const ss = SpreadsheetApp.openById(sheetId);
    const sheet = ss.getSheetByName('Nhat_Ky_Luu_Drive') || ss.getSheets()[0];
    sheet.appendRow([
      entry.timestamp,
      entry.contentId,
      entry.platform,
      entry.pillar,
      entry.folder,
      entry.fileName,
      entry.writeMode,
      entry.complianceStatus,
      entry.riskScore,
      entry.affiliateDisclosed,
      entry.fileId,
      entry.url,
    ]);
    return true;
  } catch (err) {
    Logger.log('Không thể ghi LOG_SHEET_ID: ' + String(err));
    return false;
  }
}

function ensureChildFolder_(parentFolder, name) {
  const it = parentFolder.getFoldersByName(name);
  if (it.hasNext()) return it.next();
  return parentFolder.createFolder(name);
}

function findFileByName_(parentFolder, fileName) {
  const it = parentFolder.getFilesByName(fileName);
  return it.hasNext() ? it.next() : null;
}

function sanitizeName_(raw) {
  return raw.replace(/[\\/:*?"<>|]/g, '_').replace(/\.\./g, '_').trim();
}

function sanitizeFileName_(raw) {
  const cleaned = sanitizeName_(raw);
  return cleaned || 'xmasterai_output.md';
}

function getExtension_(fileName) {
  const parts = fileName.toLowerCase().split('.');
  return parts.length > 1 ? parts[parts.length - 1] : '';
}

function buildJsonResponse_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

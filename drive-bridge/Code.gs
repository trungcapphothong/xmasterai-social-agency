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
const SERVICE_VERSION = '2.1.0';
const NOTEBOOK_LOG_TAB = 'Notebook_Sync_Log';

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
 * Lấy token xác thực từ Script Properties (hỗ trợ cả API_TOKEN và AGENCY_API_TOKEN).
 */
function getConfiguredToken_(props) {
  return String(props.getProperty('API_TOKEN') || props.getProperty('AGENCY_API_TOKEN') || '').trim();
}

/**
 * Hàm chạy 1 lần trong Apps Script Editor để:
 * - Khởi tạo đủ 6 thư mục chuẩn + 4 thư mục con nền tảng trong Root Folder.
 * - Tự động tạo Google Sheet nhật ký xuất bản trong 00_Quan_Tri_He_Thong (gồm tab Notebook_Sync_Log) và lưu LOG_SHEET_ID.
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

      const nbSheet = ss.insertSheet(NOTEBOOK_LOG_TAB);
      nbSheet.appendRow([
        'timestamp',
        'accountEmail',
        'rootFolderId',
        'folder',
        'fileName',
        'mimeType',
        'fileId',
        'webViewLink',
        'status',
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
    version: SERVICE_VERSION,
    accountEmail: OWNER_EMAIL,
    rootFolderId: rootId,
    logSheetId: logSheetId,
    folders: folderMap,
    hasApiToken: Boolean(getConfiguredToken_(props)),
    timestamp: new Date().toISOString(),
  };
  Logger.log(JSON.stringify(summary, null, 2));
  return summary;
}

/**
 * Chuẩn hóa tên cột header hàng 1 để ánh xạ linh hoạt kể cả khi thay đổi thứ tự cột.
 */
function buildHeaderColumnMap_(headerRow) {
  const aliases = {
    timestamp: ['timestamp', 'time', 'syncedat', 'modifiedtime', 'thoigian', 'thoigianiso'],
    accountEmail: ['accountemail', 'account', 'email', 'taikhoan'],
    rootFolderId: ['rootfolderid', 'rootid', 'driverootfolderid'],
    folder: ['folder', 'sourcefolder', 'targetfolder', 'thumuc', 'thumucnguon', 'thumucdich'],
    fileName: ['filename', 'name', 'tenfile', 'tentep', 'tennotebook', 'tennotebookipynb'],
    mimeType: ['mimetype', 'mime', 'type'],
    fileId: ['fileid', 'id'],
    webViewLink: ['webviewlink', 'url', 'drivelink', 'link', 'lienketdrive'],
    status: ['status', 'trangthai', 'syncstatus'],
  };

  const map = {};
  for (let col = 0; col < headerRow.length; col++) {
    const raw = String(headerRow[col] || '').trim().toLowerCase();
    const norm = raw
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/đ/g, 'd')
      .replace(/[^a-z0-9]/g, '');
    Object.keys(aliases).forEach(function (canonical) {
      if (map[canonical] === undefined && aliases[canonical].indexOf(norm) !== -1) {
        map[canonical] = col;
      }
    });
  }
  return map;
}

function parseTimestampMs_(val) {
  if (val instanceof Date) return val.getTime();
  const s = String(val || '').trim();
  if (!s) return 0;
  const parsed = Date.parse(s);
  return isNaN(parsed) ? 0 : parsed;
}

/**
 * Đọc danh sách bản ghi .ipynb từ tab Notebook_Sync_Log trong LOG_SHEET_ID.
 * - Hỗ trợ lọc theo folder (mặc định 00_Quan_Tri_He_Thong, hoặc 'all' để lấy mọi thư mục).
 * - Ưu tiên bản ghi có status = SYNC_PASS, sắp xếp mới nhất lên đầu.
 * - Xử lý gọn khi thiếu LOG_SHEET_ID, thiếu tab hoặc không có bản ghi .ipynb.
 */
function readLatestNotebooksFromSheet_(props, folderFilter, limit) {
  const sheetId = String(props.getProperty('LOG_SHEET_ID') || '').trim();
  const safeLimit = Math.max(1, Math.min(100, parseInt(limit, 10) || 10));
  const targetFolder = String(folderFilter || '00_Quan_Tri_He_Thong').trim();
  const matchAllFolders = targetFolder.toLowerCase() === 'all' || targetFolder === '*';

  if (!sheetId) {
    return {
      source: NOTEBOOK_LOG_TAB,
      logSheetConfigured: false,
      folder: targetFolder,
      limit: safeLimit,
      totalMatched: 0,
      latest: null,
      items: [],
    };
  }

  let ss;
  try {
    ss = SpreadsheetApp.openById(sheetId);
  } catch (err) {
    return {
      source: NOTEBOOK_LOG_TAB,
      logSheetConfigured: false,
      folder: targetFolder,
      limit: safeLimit,
      totalMatched: 0,
      latest: null,
      items: [],
      note: 'Không mở được LOG_SHEET_ID: ' + String(err),
    };
  }

  const sheet = ss.getSheetByName(NOTEBOOK_LOG_TAB);
  if (!sheet) {
    return {
      source: NOTEBOOK_LOG_TAB,
      logSheetConfigured: true,
      folder: targetFolder,
      limit: safeLimit,
      totalMatched: 0,
      latest: null,
      items: [],
    };
  }

  const values = sheet.getDataRange().getValues();
  if (!values || values.length <= 1) {
    return {
      source: NOTEBOOK_LOG_TAB,
      logSheetConfigured: true,
      folder: targetFolder,
      limit: safeLimit,
      totalMatched: 0,
      latest: null,
      items: [],
    };
  }

  const colMap = buildHeaderColumnMap_(values[0]);
  const getCell = function (row, key) {
    const idx = colMap[key];
    return idx !== undefined && idx < row.length ? row[idx] : '';
  };

  const matched = [];
  for (let r = 1; r < values.length; r++) {
    const row = values[r];
    const fileName = String(getCell(row, 'fileName') || '').trim();
    const mimeType = String(getCell(row, 'mimeType') || '').trim();
    const fileId = String(getCell(row, 'fileId') || '').trim();
    const folder = String(getCell(row, 'folder') || '').trim();
    const status = String(getCell(row, 'status') || '').trim();

    const isIpynb =
      fileName.toLowerCase().endsWith('.ipynb') ||
      mimeType.toLowerCase().indexOf('ipynb') !== -1 ||
      mimeType.toLowerCase().indexOf('colaboratory') !== -1;

    if (!isIpynb || !fileId) continue;

    if (!matchAllFolders) {
      const folderNorm = folder.replace(/^\/+|\/+$/g, '');
      const filterNorm = targetFolder.replace(/^\/+|\/+$/g, '');
      if (folderNorm !== filterNorm && folderNorm.indexOf(filterNorm + '/') !== 0) {
        continue;
      }
    }

    const rawTs = getCell(row, 'timestamp');
    const tsIso = rawTs instanceof Date ? rawTs.toISOString() : String(rawTs || '').trim();
    const webViewLink =
      String(getCell(row, 'webViewLink') || '').trim() ||
      'https://drive.google.com/file/d/' + fileId + '/view';

    matched.push({
      _rowIndex: r,
      _tsMs: parseTimestampMs_(rawTs),
      _isSyncPass: status.toUpperCase() === 'SYNC_PASS',
      record: {
        timestamp: tsIso,
        accountEmail: String(getCell(row, 'accountEmail') || OWNER_EMAIL).trim(),
        rootFolderId: String(getCell(row, 'rootFolderId') || DEFAULT_ROOT_FOLDER_ID).trim(),
        folder: folder || '00_Quan_Tri_He_Thong',
        fileName: fileName,
        mimeType: mimeType || 'application/vnd.google.colaboratory',
        fileId: fileId,
        webViewLink: webViewLink,
        colabUrl: 'https://colab.research.google.com/drive/' + fileId + '?usp=sharing',
        status: status,
      },
    });
  }

  // Ưu tiên SYNC_PASS, sau đó mới nhất theo timestamp (và vị trí dòng lớn hơn khi trùng thời gian)
  matched.sort(function (a, b) {
    if (a._isSyncPass !== b._isSyncPass) return a._isSyncPass ? -1 : 1;
    if (b._tsMs !== a._tsMs) return b._tsMs - a._tsMs;
    return b._rowIndex - a._rowIndex;
  });

  const items = matched.slice(0, safeLimit).map(function (entry) {
    return entry.record;
  });

  return {
    source: NOTEBOOK_LOG_TAB,
    logSheetConfigured: true,
    folder: targetFolder,
    limit: safeLimit,
    totalMatched: matched.length,
    latest: items.length > 0 ? items[0] : null,
    items: items,
  };
}

/**
 * Tìm tệp .ipynb mới nhất trong thư mục 00_Quan_Tri_He_Thong (dùng tham khảo cho healthcheck).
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
    folder: '00_Quan_Tri_He_Thong',
    logSheetTab: NOTEBOOK_LOG_TAB,
  };
}

/**
 * GET Endpoint:
 * - Mặc định / action=health: trả về healthcheck chuẩn (ok, service, rootFolderId, accountEmail).
 * - action=latest_notebook hoặc type=ipynb: đọc bản ghi .ipynb mới nhất từ tab Notebook_Sync_Log.
 * Không bao giờ tiết lộ token bí mật.
 */
function doGet(e) {
  try {
    const props = PropertiesService.getScriptProperties();
    const params = (e && e.parameter) ? e.parameter : {};
    const action = String(params.action || '').trim().toLowerCase();
    const type = String(params.type || '').trim().toLowerCase();
    const rootId = String(params.folderId || props.getProperty('ROOT_FOLDER_ID') || DEFAULT_ROOT_FOLDER_ID).trim();
    const configuredToken = getConfiguredToken_(props);

    // Chế độ truy vấn bản ghi .ipynb mới nhất từ tab Notebook_Sync_Log
    if (action === 'latest_notebook' || type === 'ipynb') {
      const requireToken =
        String(params.require_token || '').trim() === '1' ||
        String(params.require_token || '').trim().toLowerCase() === 'true';
      const providedToken = String(params.token || '').trim();

      if (configuredToken && (requireToken || providedToken !== '')) {
        if (!providedToken || providedToken !== configuredToken) {
          return buildJsonResponse_({
            ok: false,
            error: 'Xác thực thất bại (401): Token không hợp lệ.',
            timestamp: new Date().toISOString(),
          });
        }
      }

      const rawFolder = String(params.folder || '00_Quan_Tri_He_Thong').trim();
      const folderFilter =
        rawFolder.toLowerCase() === 'all' || STANDARD_FOLDERS.indexOf(rawFolder) !== -1
          ? rawFolder
          : '00_Quan_Tri_He_Thong';

      const result = readLatestNotebooksFromSheet_(props, folderFilter, params.limit);
      return buildJsonResponse_({
        ok: true,
        service: SERVICE_NAME,
        version: SERVICE_VERSION,
        action: 'latest_notebook',
        accountEmail: OWNER_EMAIL,
        rootFolderId: rootId,
        source: result.source,
        folder: result.folder,
        limit: result.limit,
        totalMatched: result.totalMatched,
        latest: result.latest,
        items: result.items,
        timestamp: new Date().toISOString(),
      });
    }

    // Chế độ Healthcheck mặc định (không tham số hoặc action=health)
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
      accountEmail: OWNER_EMAIL,
      account: OWNER_EMAIL,
      rootFolderId: rootId,
      rootFolderName: rootFolder.getName(),
      standardFoldersExpected: STANDARD_FOLDERS,
      foldersFound: existingFolders.length,
      latestNotebook: latestNotebook,
      logSheetConfigured: Boolean(props.getProperty('LOG_SHEET_ID')),
      tokenConfigured: Boolean(configuredToken),
      timestamp: new Date().toISOString(),
    });
  } catch (err) {
    return buildJsonResponse_({
      ok: false,
      error: 'Lỗi xử lý doGet: ' + String(err),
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
    const expectedToken = getConfiguredToken_(props);

    if (!expectedToken) {
      return buildJsonResponse_({
        ok: false,
        error: 'Chưa cấu hình API_TOKEN / AGENCY_API_TOKEN trong Script Properties của Apps Script.',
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

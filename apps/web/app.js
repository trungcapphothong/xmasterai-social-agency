/* ============================================================================
 * XMasterAI TMĐ — Social Media Agency Agent Web App Logic
 * Điều phối 5 Agent (Gemini API / Offline 0đ) + Compliance Check + Google Drive Bridge
 * ============================================================================ */

(function () {
  'use strict';

  const DEFAULT_DRIVE_ROOT_ID = '1SajCK4H8xuqR4nNwoEdSXtvRzrRDuu0g';
  const STORAGE_KEYS = {
    config: 'xmasterai_agency_config_v2',
    history: 'xmasterai_agency_history_v2',
  };

  const DISCLOSURE_TEXT_VI =
    'Lưu ý minh bạch: Một số đường link bên dưới là liên kết tiếp thị (Affiliate). Khi bạn mua hàng qua link, kênh XMasterAI TMĐ có thể nhận hoa hồng nhỏ để duy trì sản xuất nội dung miễn phí mà bạn không tốn thêm chi phí nào.';

  const DISCLOSURE_HASHTAGS = ['#QuangCao', '#TiepThiLienKet', '#XMasterAITMD'];

  const TAX_NOTE_VI =
    'Nghĩa vụ thuế VN: Ghi nhận đầy đủ hoa hồng Affiliate/YPP/Stars; lưu chứng từ khấu trừ thuế TNCN 10% tại nguồn đối với khoản chi trả vãng lai >= 2.000.000 VNĐ/lần và quyết toán thuế cuối năm.';

  const MMO_SCAM_RED_FLAGS = [
    'cam kết thu nhập',
    'kiếm tiền thụ động 100%',
    'không cần làm gì vẫn có tiền',
    'làm giàu sau 1 đêm',
    'nhân đôi tài khoản',
    'chắc chắn 100% giàu',
    'bí mật nhà cái',
    'tool buff view',
    'hack follow',
    'bẻ khóa phần mềm',
    'crack bản quyền',
  ];

  const COPYRIGHT_RED_FLAGS = [
    'reup video',
    'tải video tiktok có logo',
    'nhạc trend có bản quyền',
    'windows crack',
    'office crack',
  ];

  const EDUCATIONAL_WARNING_CUES = [
    'cảnh báo',
    'bẫy',
    'tránh',
    'đừng',
    'không nên',
    'nói không',
    'lừa đảo',
  ];

  const AFFILIATE_CATALOG = {
    'AFF-MIC-01': {
      id: 'AFF-MIC-01',
      name: 'Micro thu âm cài áo không dây lọc ồn chủ động (Type-C / Lightning)',
      network: 'Shopee Affiliate',
      url: 'https://s.shopee.vn/xmasterai-micro-cai-ao',
    },
    'AFF-STEM-02': {
      id: 'AFF-STEM-02',
      name: 'Bộ Kit Học tập STEM IoT ESP32 / Arduino UNO R3 đầy đủ cảm biến',
      network: 'YouTube Shopping',
      url: 'https://s.shopee.vn/xmasterai-kit-stem-esp32',
    },
    'AFF-LIGHT-03': {
      id: 'AFF-LIGHT-03',
      name: 'Đèn LED kẹp bàn quay video CRI >90 bảo vệ mắt',
      network: 'Shopee Affiliate',
      url: 'https://s.shopee.vn/xmasterai-den-led-cri90',
    },
    'AFF-KB-05': {
      id: 'AFF-KB-05',
      name: 'Combo Bàn phím cơ Silent & Chuột công thái học chống mỏi cổ tay',
      network: 'Shopee Affiliate',
      url: 'https://s.shopee.vn/xmasterai-ban-phim-silent',
    },
    'DIG-COURSE-01': {
      id: 'DIG-COURSE-01',
      name: 'Kho tài nguyên Thực học - Thực hành AI & Khung Prompt R-C-D-S-O',
      network: 'XMasterAI Digital',
      url: 'https://thaydiep.pro/ai',
    },
  };

  const PLATFORM_SUBFOLDER_MAP = {
    YouTube: 'YouTube',
    TikTok: 'TikTok',
    'Facebook Reels': 'Facebook_Reels',
    'Shopee Video': 'Shopee_Video',
  };

  let currentOutput = null;
  let promptLibrary = null;

  // --- DOM Helpers ---
  const $ = (id) => document.getElementById(id);

  function loadConfig() {
    const defaults = {
      webhookUrl: '',
      apiToken: '',
      geminiKey: '',
      driveFolderId: DEFAULT_DRIVE_ROOT_ID,
      n8nWebhookUrl: '',
    };
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEYS.config) || '{}');
      return Object.assign(defaults, saved);
    } catch {
      return defaults;
    }
  }

  function saveConfig(cfg) {
    localStorage.setItem(STORAGE_KEYS.config, JSON.stringify(cfg));
    syncConfigUI(cfg);
  }

  function loadHistory() {
    try {
      const list = JSON.parse(localStorage.getItem(STORAGE_KEYS.history) || '[]');
      return Array.isArray(list) ? list : [];
    } catch {
      return [];
    }
  }

  function saveHistory(list) {
    localStorage.setItem(STORAGE_KEYS.history, JSON.stringify(list.slice(0, 50)));
    renderHistoryTable();
  }

  function slugifyVi(text, maxLen = 42) {
    const normalized = String(text || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/đ/g, 'd')
      .replace(/Đ/g, 'D')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_+|_+$/g, '');
    return (normalized || 'noi_dung').slice(0, maxLen).replace(/_+$/g, '');
  }

  function enforceTagsLimit(tagsArray, maxChars = 500) {
    const cleaned = [];
    const seen = new Set();
    let total = 0;

    for (const raw of tagsArray) {
      const tag = String(raw || '').trim();
      if (!tag) continue;
      const lower = tag.toLowerCase();
      if (seen.has(lower)) continue;
      const added = cleaned.length === 0 ? tag.length : tag.length + 2;
      if (total + added > maxChars) break;
      cleaned.push(tag);
      seen.add(lower);
      total += added;
    }
    return { tags: cleaned, charCount: total };
  }

  function showBanner(type, htmlMessage) {
    const el = $('actionFeedback');
    el.className = `feedback-banner ${type}`;
    el.innerHTML = htmlMessage;
  }

  function hideBanner() {
    $('actionFeedback').className = 'feedback-banner hidden';
  }

  function setStepperState(activeIndex, allDone = false) {
    const pills = document.querySelectorAll('.step-pill');
    pills.forEach((pill, idx) => {
      pill.classList.remove('running', 'done');
      if (allDone || idx < activeIndex) {
        pill.classList.add('done');
      } else if (idx === activeIndex) {
        pill.classList.add('running');
      }
    });
  }

  function syncConfigUI(cfg) {
    $('cfgWebhookUrl').value = cfg.webhookUrl || '';
    $('cfgApiToken').value = cfg.apiToken || '';
    $('cfgDriveFolderId').value = cfg.driveFolderId || DEFAULT_DRIVE_ROOT_ID;
    $('cfgGeminiKey').value = cfg.geminiKey || '';
    $('cfgN8nWebhookUrl').value = cfg.n8nWebhookUrl || '';

    const rootId = cfg.driveFolderId || DEFAULT_DRIVE_ROOT_ID;
    $('openDriveRootLink').href = `https://drive.google.com/drive/folders/${encodeURIComponent(rootId)}`;

    const chip = $('engineModeChip');
    if (cfg.geminiKey && cfg.geminiKey.trim().length > 10) {
      chip.textContent = 'Chế độ Gemini API Live';
      chip.className = 'status-chip status-pass';
    } else {
      chip.textContent = 'Chế độ Offline 0đ';
      chip.className = 'status-chip status-info';
    }
  }

  // --- Load prompts JSON if hosted together (optional enhancement for Gemini prompt) ---
  async function preloadPrompts() {
    try {
      const res = await fetch('../../agents/prompts/agency_prompts.json');
      if (res.ok) {
        promptLibrary = await res.json();
      }
    } catch {
      promptLibrary = null;
    }
  }

  // --- Compliance Engine (Real-time & Deterministic Guardrails) ---
  function runComplianceAudit(payload) {
    const title = payload.scriptwriter.seo.selected_title || '';
    const vo = payload.scriptwriter.full_voiceover || '';
    const desc = payload.scriptwriter.seo.description || '';
    const tags = payload.scriptwriter.seo.tags || [];
    const tagsJoined = tags.join(', ');
    const fullLower = `${title}\n${vo}\n${desc}`.toLowerCase();

    const issues = [];
    let riskScore = 0;

    // 1. Check MMO Scam Red Flags
    for (const phrase of MMO_SCAM_RED_FLAGS) {
      const idx = fullLower.indexOf(phrase);
      if (idx !== -1) {
        const ctxWindow = fullLower.slice(Math.max(0, idx - 60), idx + phrase.length + 40);
        const isEducationalWarning = EDUCATIONAL_WARNING_CUES.some((cue) => ctxWindow.includes(cue));
        if (isEducationalWarning) {
          issues.push({
            severity: 'LOW',
            category: 'Cảnh báo MMO (Ngữ cảnh giáo dục)',
            message: `Có cụm từ nhạy cảm "${phrase}" nhưng đang nằm trong ngữ cảnh cảnh báo người xem.`,
            recommendation: 'Giữ rõ giọng điệu cảnh báo, không cắt câu tách rời khi làm phụ đề ngắn.',
          });
          riskScore += 5;
        } else {
          issues.push({
            severity: 'CRITICAL',
            category: 'Vi phạm chính sách chống lừa đảo MMO',
            message: `Phát hiện cụm từ phóng đại/cấm quảng bá: "${phrase}".`,
            recommendation: 'Xóa ngay cam kết thu nhập ảo; thay bằng chia sẻ kỹ năng thực học - thực hành minh bạch.',
          });
          riskScore += 50;
        }
      }
    }

    // 2. Check Copyright & Reused Content Risks
    for (const phrase of COPYRIGHT_RED_FLAGS) {
      const idx = fullLower.indexOf(phrase);
      if (idx !== -1) {
        const ctxWindow = fullLower.slice(Math.max(0, idx - 50), idx + phrase.length + 35);
        const isWarning = EDUCATIONAL_WARNING_CUES.some((cue) => ctxWindow.includes(cue));
        if (!isWarning) {
          issues.push({
            severity: 'HIGH',
            category: 'Rủi ro Bản quyền & Reused Content',
            message: `Nội dung đề cập "${phrase}" có nguy cơ bị tắt kiếm tiền YPP/Facebook Reels.`,
            recommendation: 'Chỉ sử dụng nhạc CC0/YouTube Audio Library, phần mềm nguồn mở hợp pháp và quay dựng gốc.',
          });
          riskScore += 30;
        }
      }
    }

    // 3. Check Tags <= 500 chars
    if (tagsJoined.length > 500) {
      issues.push({
        severity: 'MEDIUM',
        category: 'Giới hạn nền tảng SEO (YouTube Tags)',
        message: `Tổng độ dài thẻ Tags hiện là ${tagsJoined.length} ký tự (vượt giới hạn 500 ký tự).`,
        recommendation: 'Rút gọn thẻ phụ để tổng độ dài <= 500 ký tự.',
      });
      riskScore += 15;
    }

    // 4. Check Affiliate Transparent Disclosure
    const hasAffProduct = Boolean(payload.compliance.affiliate_product);
    const hasLinkOrShopee =
      payload.meta.platform === 'Shopee Video' ||
      payload.strategist.pillar.includes('Chuyển đổi') ||
      /shopee\.vn|s\.shopee|affiliate|tiếp thị|giỏ hàng/i.test(desc);

    const affiliateRequired = hasAffProduct || hasLinkOrShopee;
    const hasDisclosureText = /lưu ý minh bạch|liên kết tiếp thị|hoa hồng|affiliate/i.test(desc);
    const hasDisclosureTag = /#quangcao|#tiepthilienket/i.test(desc) ||
      (payload.scriptwriter.seo.hashtags || []).some((h) => /#quangcao|#tiepthilienket/i.test(h));
    const affiliateDisclosed = hasDisclosureText && hasDisclosureTag;

    if (affiliateRequired && !affiliateDisclosed) {
      issues.push({
        severity: 'HIGH',
        category: 'Thiếu công khai minh bạch Affiliate / Quảng cáo',
        message: 'Nội dung có yếu tố tiếp thị liên kết/bán hàng nhưng thiếu câu tuyên bố minh bạch hoặc nhãn #QuangCao / #TiepThiLienKet.',
        recommendation: 'Bấm nút "Bổ sung nhãn công khai Affiliate" để tự động chèn tuyên bố chuẩn Luật Quảng cáo VN.',
      });
      riskScore += 25;
    }

    riskScore = Math.min(100, riskScore);
    const hasCritical = issues.some((i) => i.severity === 'CRITICAL');
    let status = 'PASS';
    let approved = true;

    if (hasCritical || riskScore >= 50) {
      status = 'BLOCKED';
      approved = false;
    } else if (issues.length > 0) {
      status = 'WARN';
      approved = true;
    }

    payload.compliance = {
      ...payload.compliance,
      status,
      approved,
      risk_score: riskScore,
      affiliate_required: affiliateRequired,
      affiliate_disclosed: affiliateDisclosed,
      disclosure_text: affiliateDisclosed ? DISCLOSURE_TEXT_VI : '',
      disclosure_hashtags: affiliateDisclosed ? DISCLOSURE_HASHTAGS : [],
      issues,
      tax_note: TAX_NOTE_VI,
    };

    return payload.compliance;
  }

  // --- Offline 5-Agent Structured Generator (Matches agents/schemas/output_schema.json) ---
  function generateOffline5Agents(input, cfg) {
    const now = new Date();
    const dateStamp = now.toISOString().slice(0, 10).replace(/-/g, '');
    const platformCode = input.platform.replace(/\s+/g, '').slice(0, 3).toUpperCase();
    const contentId = `XMA-${platformCode}-${dateStamp}-${String(now.getMinutes()).padStart(2, '0')}${String(now.getSeconds()).padStart(2, '0')}`;
    const slug = slugifyVi(input.topic);
    const isLong = input.videoFormat === '16:9';
    const affProduct = input.affiliateId !== 'NONE' ? AFFILIATE_CATALOG[input.affiliateId] || null : null;

    const primaryKeyword = input.topic.split(':')[0].trim().slice(0, 52);
    const secondaryKeywords = [
      `${primaryKeyword} thực chiến`,
      'XMasterAI TMD',
      'Thực học Thực hành AI',
      `${input.platform} giáo dục`,
    ];

    const hook3s = isLong
      ? `Bạn đang tốn hàng giờ cho "${primaryKeyword}"? Trong video này, thầy Trương Minh Điệp sẽ hướng dẫn quy trình 3 bước làm chủ thực tế ngay từ hôm nay!`
      : `Đừng làm "${primaryKeyword}" theo cách cũ tốn thời gian nữa — áp dụng ngay 3 bước chuẩn XMasterAI TMĐ sau đây!`;

    const sections = isLong
      ? [
          {
            name: '1. Hook 3s & Cam kết giá trị',
            time_range: '00:00 - 00:40',
            voiceover: hook3s,
            visual_cue: 'Hiển thị kết quả demo hoàn chỉnh 16:9 ngay 5 giây đầu, chữ nổi tương phản cao.',
            on_screen_text: primaryKeyword.toUpperCase(),
          },
          {
            name: '2. Tư duy nền tảng & Công cụ miễn phí hợp pháp',
            time_range: '00:40 - 03:00',
            voiceover: `Trước khi thao tác chi tiết về ${input.topic}, chúng ta cần nắm nguyên tắc Thực học - Thực hành và sử dụng 100% công cụ mã nguồn mở hợp pháp, không dùng phần mềm crack.`,
            visual_cue: 'Bản đồ lộ trình 4 phần cùng sơ đồ kết nối Local - Cloud của XMasterAI TMĐ.',
            on_screen_text: 'TƯ DUY THỰC HỌC - THỰC HÀNH · KHÔNG CRACK',
          },
          {
            name: '3. Demo thực hành từng bước theo chuẩn R-C-D-S-O',
            time_range: '03:00 - 08:30',
            voiceover: `Bước một xác định rõ Vai trò và Bối cảnh. Bước hai đưa Dữ liệu thực tế và Tiêu chuẩn đầu ra cụ thể. Bước ba kiểm chứng kết quả và đóng gói đồng bộ lên Google Drive để tái sử dụng cho nhiều nền tảng.`,
            visual_cue: 'Quay màn hình thao tác thật (Screen Recording) phóng to từng ô nhập liệu.',
            on_screen_text: 'KHUNG R-C-D-S-O: ROLE · CONTEXT · DATA · STANDARD · OUTPUT',
          },
          {
            name: '4. Sai lầm cần tránh & Call-to-Action',
            time_range: '08:30 - 10:30',
            voiceover: `Tránh chạy theo lời hứa làm giàu nhanh hay reup nội dung dính bản quyền. Hãy thực hành đều đặn mỗi ngày và truy cập thaydiep.pro để tải bộ tài liệu mẫu miễn phí.`,
            visual_cue: 'Thẻ tổng kết 3 điểm lưu ý + End-Screen nút Đăng ký kênh.',
            on_screen_text: 'TẢI TÀI LIỆU TẠI THAYDIEP.PRO · ĐĂNG KÝ KÊNH',
          },
        ]
      : [
          {
            name: '1. Hook 3 giây đầu',
            time_range: '00:00 - 00:03',
            voiceover: hook3s,
            visual_cue: 'Chữ lớn nổi bật trên nền tối chuyên nghiệp, đặt trong Safe Zone 9:16.',
            on_screen_text: hook3s.slice(0, 62),
          },
          {
            name: '2. Giá trị cốt lõi (3 bước thực hành)',
            time_range: '00:03 - 00:48',
            voiceover: `Để làm chủ chủ đề ${input.topic}: Bước một, xác định rõ mục tiêu và dữ liệu đầu vào thực tế. Bước hai, áp dụng khung chuẩn hóa R-C-D-S-O kết hợp công cụ miễn phí hợp pháp để tự động hóa khâu lặp lại. Bước ba, kiểm chứng chất lượng thực tế trước khi xuất bản để xây niềm tin bền vững.`,
            visual_cue: 'Hiển thị tuần tự 3 thẻ bước kèm biểu tượng minh họa trực quan.',
            on_screen_text: 'BƯỚC 1: MỤC TIÊU · BƯỚC 2: R-C-D-S-O · BƯỚC 3: KIỂM CHỨNG',
          },
          {
            name: '3. Call-to-Action (CTA)',
            time_range: '00:48 - 01:00',
            voiceover: affProduct
              ? `Lưu video này để áp dụng ngay và xem thông tin ${affProduct.name} thầy đã kiểm thử minh bạch ở phần mô tả/giỏ hàng bên dưới nhé!`
              : `Lưu lại video và theo dõi XMasterAI TMĐ tại thaydiep.pro để cùng thực học - thực hành AI mỗi ngày nhé!`,
            visual_cue: 'Thẻ thương hiệu XMasterAI TMĐ + mũi tên chỉ nút Lưu / Theo dõi.',
            on_screen_text: 'LƯU VIDEO · FOLLOW XMASTERAI TMĐ',
          },
        ];

    const fullVoiceover = sections.map((s) => s.voiceover).join('\n\n');
    const ctaText = sections[sections.length - 1].voiceover;

    const ctrTitles = [
      `${primaryKeyword} chuẩn thực chiến | XMasterAI TMĐ`,
      `3 bước làm chủ ${primaryKeyword} miễn phí & bền vững (2026)`,
      `Đừng bỏ lỡ cách ${primaryKeyword} hiệu quả cho giáo viên & học sinh`,
    ];

    const timestamps = sections.map((s) => `- ${s.time_range}: ${s.name}`).join('\n');
    let description =
      `${input.topic} — Chia sẻ thực chiến từ Thầy Trương Minh Điệp (XMasterAI TMĐ).\n` +
      `Khẩu hiệu: "Con đường làm chủ. Thực học - Thực hành AI mở rộng."\n\n` +
      `MỐC THỜI GIAN:\n${timestamps}\n\n` +
      `HỆ SINH THÁI HỌC LIỆU:\n- https://thaydiep.pro\n- https://montinhoc.vercel.app\n`;

    const hashtags = ['#XMasterAITMD', '#ThucHocThucHanhAI', `#${slug.replace(/_/g, '').slice(0, 20)}`];

    if (affProduct) {
      description += `\nSẢN PHẨM / HỌC LIỆU GỢI Ý (${affProduct.network}):\n- ${affProduct.name}: ${affProduct.url}\n`;
    }

    if (input.includeDisclosure && (affProduct || input.platform === 'Shopee Video' || input.pillar.includes('Chuyển đổi'))) {
      description += `\n${DISCLOSURE_TEXT_VI}\n${DISCLOSURE_HASHTAGS.join(' ')}\n`;
      for (const ht of DISCLOSURE_HASHTAGS) {
        if (!hashtags.includes(ht)) hashtags.push(ht);
      }
    }

    const rawTags = [
      primaryKeyword,
      ...secondaryKeywords,
      'Thay Truong Minh Diep',
      'xay kenh mang xa hoi',
      'huong dan AI tieng Viet',
      'tin hoc STEM',
      'tu dong hoa AI',
      input.platform,
    ];
    const { tags, charCount } = enforceTagsLimit(rawTags, 500);

    const searchIntent = input.pillar.includes('Chuyển đổi')
      ? 'Transactional'
      : input.pillar.includes('Truyền cảm hứng')
      ? 'Inspirational'
      : 'Informational';

    const platformSub = PLATFORM_SUBFOLDER_MAP[input.platform] || 'YouTube';
    const rootFolderId = cfg.driveFolderId || DEFAULT_DRIVE_ROOT_ID;

    const productionJob = {
      job_id: contentId,
      platform: input.platform,
      video_format: input.videoFormat,
      tts: {
        engine: 'edge-tts',
        voice: isLong ? 'vi-VN-HoaiMyNeural' : 'vi-VN-NamMinhNeural',
        rate: '+4%',
      },
      subtitles: {
        engine: 'faster-whisper',
        formats: ['.SRT', '.ASS'],
        safe_zone: true,
      },
      ffmpeg: {
        encoder_priority: ['h264_nvenc', 'h264_vaapi', 'libx264'],
        resolution: isLong ? '1920x1080' : '1080x1920',
        fps: 30,
        bgm_volume: 0.1,
        audio_filter: 'loudnorm=I=-16:TP=-1.5:LRA=11 + alimiter=limit=0.95',
      },
      drive_destination: {
        root_folder_id: rootFolderId,
        folder: '03_Media_Va_Video_Output',
        subfolder: contentId,
      },
      voiceover_text: fullVoiceover,
    };

    const output = {
      meta: {
        content_id: contentId,
        generated_at: now.toISOString(),
        platform: input.platform,
        topic: input.topic,
        engine_mode: 'offline_template',
        brand: 'XMasterAI TMĐ',
      },
      strategist: {
        pillar: input.pillar,
        search_intent: searchIntent,
        primary_keyword: primaryKeyword,
        secondary_keywords: secondaryKeywords,
        target_audience: 'Giáo viên, học sinh THPT/GDTX, sinh viên và người tự học công nghệ tại Việt Nam.',
        hook_angle: hook3s,
        monetization_path: affProduct
          ? `${affProduct.network} (${affProduct.id}) + Thương hiệu cá nhân XMasterAI TMĐ`
          : 'YouTube YPP / Facebook Reels + Phễu cộng đồng thaydiep.pro',
        content_calendar_slot: `${now.toISOString().slice(0, 10)} · ${input.platform} (${input.videoFormat})`,
      },
      scriptwriter: {
        video_format: input.videoFormat,
        duration_seconds: isLong ? 630 : 60,
        hook_3s: hook3s,
        sections,
        full_voiceover: fullVoiceover,
        cta: ctaText,
        seo: {
          ctr_titles: ctrTitles,
          selected_title: ctrTitles[0],
          description,
          tags,
          tags_char_count: charCount,
          hashtags,
          thumbnail_concept: `Nền tối sâu chuyên nghiệp, tiêu đề 4 từ khóa nổi bật "${primaryKeyword.toUpperCase().slice(0, 26)}", kèm khung minh họa trước/sau trực quan.`,
          pinned_comment: `Bạn đang gặp vướng mắc gì với "${primaryKeyword}"? Bình luận bên dưới để thầy Trương Minh Điệp giải đáp nhé!`,
        },
      },
      production: {
        offload_target: 'n8n_cloud_or_ubuntu_server',
        tts_voice: productionJob.tts.voice,
        tts_rate: '+4%',
        subtitle_formats: ['.SRT', '.ASS'],
        ffmpeg_profile: {
          encoder_priority: ['h264_nvenc', 'h264_vaapi', 'libx264'],
          resolution: productionJob.ffmpeg.resolution,
          fps: 30,
          audio_loudnorm: '-16 LUFS + alimiter (BGM 10%)',
        },
        bgm_volume_ratio: 0.1,
        scene_prompts: [
          `Modern Vietnamese tech classroom workspace illustrating ${primaryKeyword}, clean teal and warm amber lighting, editorial photography, no text`,
          `Minimalist step-by-step AI workflow diagram card on clean studio desk, high contrast, no watermark`,
        ],
        n8n_job_payload: productionJob,
      },
      compliance: {
        status: 'PASS',
        approved: true,
        risk_score: 0,
        affiliate_required: Boolean(affProduct),
        affiliate_disclosed: false,
        affiliate_product: affProduct,
        disclosure_text: '',
        disclosure_hashtags: [],
        issues: [],
        tax_note: TAX_NOTE_VI,
      },
      archivist: {
        root_folder_id: rootFolderId,
        content_id: contentId,
        file_slug: slug,
        files_to_sync: [
          {
            folder: '02_Kich_Ban_Va_Content',
            subfolder: platformSub,
            fileName: `${contentId}_${slug}.md`,
            mimeType: 'text/markdown',
          },
          {
            folder: '01_Ke_Hoach_Va_SEO',
            subfolder: '',
            fileName: `${contentId}_${slug}_agency_payload.json`,
            mimeType: 'application/json',
          },
          {
            folder: '04_Affiliate_Va_Kiem_Tien',
            subfolder: '',
            fileName: `${contentId}_compliance_affiliate.csv`,
            mimeType: 'text/csv',
          },
        ],
      },
    };

    runComplianceAudit(output);
    return output;
  }

  // --- Optional Live Gemini API Enhancement (BYOK from localStorage) ---
  async function generateWithGemini(input, cfg) {
    const baseTemplate = generateOffline5Agents(input, cfg);
    const systemText = promptLibrary
      ? Object.values(promptLibrary.agents)
          .map((a) => `[${a.display_name}]: ${a.system_prompt}`)
          .join('\n\n')
      : 'Bạn là hệ thống 5 tác tử AI của XMasterAI TMĐ (Thầy Trương Minh Điệp). Viết tiếng Việt thực chiến, chuẩn Hook 3s -> Giá trị -> CTA, Tags <= 500 ký tự, không phóng đại MMO, công khai Affiliate minh bạch.';

    const userPrompt =
      `Hãy tạo nội dung hoàn chỉnh cho nền tảng "${input.platform}", định dạng "${input.videoFormat}", ` +
      `trụ cột "${input.pillar}", chủ đề: "${input.topic}".\n` +
      `Trả về DUY NHẤT JSON hợp lệ gồm các khóa: primary_keyword, secondary_keywords (mảng 4 chuỗi), ` +
      `hook_3s, sections (mảng 3-4 phần gồm name, time_range, voiceover, visual_cue, on_screen_text), ` +
      `ctr_titles (mảng 3 tiêu đề <= 70 ký tự), description, tags (mảng từ khóa tổng <= 480 ký tự), ` +
      `thumbnail_concept, pinned_comment, scene_prompts (mảng 2 prompt tiếng Anh cho Pexels/ComfyUI).`;

    const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${encodeURIComponent(cfg.geminiKey.trim())}`;
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        systemInstruction: { parts: [{ text: systemText }] },
        contents: [{ role: 'user', parts: [{ text: userPrompt }] }],
        generationConfig: {
          temperature: 0.7,
          responseMimeType: 'application/json',
        },
      }),
    });

    if (!response.ok) {
      throw new Error(`Gemini API HTTP ${response.status}`);
    }

    const data = await response.json();
    const rawText = data?.candidates?.[0]?.content?.parts?.[0]?.text || '';
    const parsed = JSON.parse(rawText);

    baseTemplate.meta.engine_mode = 'gemini_api';
    if (parsed.primary_keyword) baseTemplate.strategist.primary_keyword = String(parsed.primary_keyword);
    if (Array.isArray(parsed.secondary_keywords) && parsed.secondary_keywords.length >= 2) {
      baseTemplate.strategist.secondary_keywords = parsed.secondary_keywords.map(String);
    }
    if (parsed.hook_3s) {
      baseTemplate.strategist.hook_angle = String(parsed.hook_3s);
      baseTemplate.scriptwriter.hook_3s = String(parsed.hook_3s);
    }
    if (Array.isArray(parsed.sections) && parsed.sections.length >= 3) {
      baseTemplate.scriptwriter.sections = parsed.sections.map((s) => ({
        name: String(s.name || 'Phân đoạn'),
        time_range: String(s.time_range || '00:00 - 00:15'),
        voiceover: String(s.voiceover || ''),
        visual_cue: String(s.visual_cue || 'Minh họa trực quan XMasterAI TMĐ'),
        on_screen_text: String(s.on_screen_text || ''),
      }));
      baseTemplate.scriptwriter.full_voiceover = baseTemplate.scriptwriter.sections.map((s) => s.voiceover).join('\n\n');
      baseTemplate.production.n8n_job_payload.voiceover_text = baseTemplate.scriptwriter.full_voiceover;
    }
    if (Array.isArray(parsed.ctr_titles) && parsed.ctr_titles.length > 0) {
      baseTemplate.scriptwriter.seo.ctr_titles = parsed.ctr_titles.map(String);
      baseTemplate.scriptwriter.seo.selected_title = String(parsed.ctr_titles[0]);
    }
    if (parsed.description) {
      let desc = String(parsed.description);
      if (baseTemplate.compliance.affiliate_product) {
        const p = baseTemplate.compliance.affiliate_product;
        if (!desc.includes(p.url)) {
          desc += `\n\nSẢN PHẨM / HỌC LIỆU GỢI Ý (${p.network}):\n- ${p.name}: ${p.url}\n`;
        }
      }
      if (input.includeDisclosure && (baseTemplate.compliance.affiliate_product || input.platform === 'Shopee Video')) {
        if (!/lưu ý minh bạch/i.test(desc)) {
          desc += `\n${DISCLOSURE_TEXT_VI}\n${DISCLOSURE_HASHTAGS.join(' ')}\n`;
        }
      }
      baseTemplate.scriptwriter.seo.description = desc;
    }
    if (Array.isArray(parsed.tags) && parsed.tags.length > 0) {
      const { tags, charCount } = enforceTagsLimit(parsed.tags, 500);
      baseTemplate.scriptwriter.seo.tags = tags;
      baseTemplate.scriptwriter.seo.tags_char_count = charCount;
    }
    if (parsed.thumbnail_concept) baseTemplate.scriptwriter.seo.thumbnail_concept = String(parsed.thumbnail_concept);
    if (parsed.pinned_comment) baseTemplate.scriptwriter.seo.pinned_comment = String(parsed.pinned_comment);
    if (Array.isArray(parsed.scene_prompts) && parsed.scene_prompts.length > 0) {
      baseTemplate.production.scene_prompts = parsed.scene_prompts.map(String);
    }

    runComplianceAudit(baseTemplate);
    return baseTemplate;
  }

  // --- Render Output Markdown & CSV for Drive Archivist ---
  function buildScriptMarkdown(data) {
    const sw = data.scriptwriter;
    const st = data.strategist;
    const cp = data.compliance;
    const rows = sw.sections
      .map(
        (s) =>
          `| \`${s.time_range}\` | **${s.name}** | ${s.voiceover.replace(/\|/g, '/')} | ${s.visual_cue.replace(/\|/g, '/')} | \`${s.on_screen_text.replace(/\|/g, '/')}\` |`
      )
      .join('\n');

    return [
      `# ${sw.seo.selected_title}`,
      '',
      `- **Mã nội dung:** \`${data.meta.content_id}\``,
      `- **Nền tảng:** ${data.meta.platform} (\`${sw.video_format}\` · ~${sw.duration_seconds}s)`,
      `- **Trụ cột:** ${st.pillar}`,
      `- **Từ khóa chính:** \`${st.primary_keyword}\``,
      `- **Trạng thái Kiểm duyệt:** \`${cp.status}\` (Risk Score: ${cp.risk_score}/100)`,
      `- **Thương hiệu:** XMasterAI TMĐ — *Con đường làm chủ. Thực học - Thực hành AI mở rộng.*`,
      '',
      '## 1. Bảng phân cảnh & Lời bình (Hook 3s → Giá trị → CTA)',
      '',
      '| Thời gian | Phân đoạn | Lời bình (Voiceover) | Hình ảnh (Visual Cue) | Chữ trên màn hình |',
      '| :---: | :--- | :--- | :--- | :--- |',
      rows,
      '',
      '## 2. Toàn văn lời đọc (Edge-TTS)',
      '',
      '```text',
      sw.full_voiceover,
      '```',
      '',
      '## 3. Bộ SEO & Đóng gói Xuất bản',
      '',
      '### Gợi ý Tiêu đề chuẩn CTR',
      ...sw.seo.ctr_titles.map((t, i) => `${i + 1}. ${t}`),
      '',
      '### Mô tả chuẩn SEO',
      '```text',
      sw.seo.description.trim(),
      '```',
      '',
      `### Thẻ Tags (${sw.seo.tags_char_count}/500 ký tự)`,
      '```text',
      sw.seo.tags.join(', '),
      '```',
      '',
      `### Hashtags`,
      sw.seo.hashtags.join(' '),
      '',
      `### Ý tưởng Thumbnail`,
      sw.seo.thumbnail_concept,
      '',
      `### Bình luận ghim`,
      sw.seo.pinned_comment,
      '',
      '## 4. Ghi chú Pháp lý & Thuế',
      cp.tax_note,
      '',
    ].join('\n');
  }

  function buildComplianceCsv(data) {
    const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const aff = data.compliance.affiliate_product;
    const headers = [
      'Thoi_Gian',
      'Ma_Noi_Dung',
      'Nen_Tang',
      'Tru_Cot',
      'Chu_De',
      'Trang_Thai_Kiem_Duyet',
      'Diem_Rui_Ro',
      'Cong_Khai_Affiliate',
      'Ma_SP_Affiliate',
      'Link_Affiliate',
      'Ghi_Chu_Thue',
    ];
    const row = [
      data.meta.generated_at,
      data.meta.content_id,
      data.meta.platform,
      data.strategist.pillar,
      data.meta.topic,
      data.compliance.status,
      data.compliance.risk_score,
      data.compliance.affiliate_disclosed ? 'Có' : 'Không',
      aff ? aff.id : '',
      aff ? aff.url : '',
      data.compliance.tax_note,
    ];
    return '\uFEFF' + headers.map(esc).join(',') + '\n' + row.map(esc).join(',') + '\n';
  }

  // --- UI Rendering ---
  function renderCurrentOutput() {
    if (!currentOutput) return;
    const d = currentOutput;

    $('activeContentMeta').textContent =
      `${d.meta.content_id} · ${d.meta.platform} (${d.scriptwriter.video_format}) · Nguồn: ${
        d.meta.engine_mode === 'gemini_api' ? 'Gemini API Live' : 'Offline Template 0đ'
      }`;

    $('editTitle').value = d.scriptwriter.seo.selected_title;
    $('editVoiceover').value = d.scriptwriter.full_voiceover;
    $('editDescription').value = d.scriptwriter.seo.description;
    $('editTags').value = d.scriptwriter.seo.tags.join(', ');
    updateTagsCounter();

    // Strategy tab
    $('strategyView').innerHTML = `
      <div class="kv-grid">
        <div class="kv-item"><span>Trụ cột nội dung</span>${escapeHtml(d.strategist.pillar)}</div>
        <div class="kv-item"><span>Ý định tìm kiếm</span>${escapeHtml(d.strategist.search_intent)}</div>
        <div class="kv-item"><span>Từ khóa chính (SEO)</span><code>${escapeHtml(d.strategist.primary_keyword)}</code></div>
        <div class="kv-item"><span>Từ khóa phụ (Long-tail)</span>${escapeHtml(d.strategist.secondary_keywords.join(', '))}</div>
        <div class="kv-item"><span>Khán giả mục tiêu</span>${escapeHtml(d.strategist.target_audience)}</div>
        <div class="kv-item"><span>Định hướng Kiếm tiền</span>${escapeHtml(d.strategist.monetization_path)}</div>
      </div>
      <div class="kv-item" style="margin-top:12px;">
        <span>Góc Hook 3 giây đầu</span>${escapeHtml(d.strategist.hook_angle)}
      </div>
    `;

    // Production tab
    $('productionView').textContent = JSON.stringify(d.production, null, 2);

    // Archivist tab
    const filesHtml = d.archivist.files_to_sync
      .map(
        (f) =>
          `<li><code>${escapeHtml(f.folder)}${f.subfolder ? '/' + escapeHtml(f.subfolder) : ''}/${escapeHtml(f.fileName)}</code> (${escapeHtml(f.mimeType)})</li>`
      )
      .join('');
    $('archivistPlanView').innerHTML = `
      <strong>Google Drive Root ID:</strong> <code>${escapeHtml(d.archivist.root_folder_id)}</code>
      <ul style="margin:8px 0 0 18px;padding:0;">${filesHtml}</ul>
    `;
    $('rawJsonView').textContent = JSON.stringify(d, null, 2);

    // Enable action buttons
    ['recheckComplianceBtn', 'applyDisclosureBtn', 'saveDriveBtn', 'sendN8nBtn', 'downloadMdBtn', 'downloadJsonBtn', 'copyScriptBtn'].forEach(
      (id) => {
        $(id).disabled = false;
      }
    );

    renderCompliancePanel();
  }

  function renderCompliancePanel() {
    if (!currentOutput) return;
    const cp = currentOutput.compliance;
    const badge = $('complianceBadge');

    if (cp.status === 'PASS') {
      badge.textContent = `ĐẠT CHUẨN · Risk ${cp.risk_score}/100`;
      badge.className = 'status-chip status-pass';
    } else if (cp.status === 'WARN') {
      badge.textContent = `CẢNH BÁO · Risk ${cp.risk_score}/100`;
      badge.className = 'status-chip status-warn';
    } else {
      badge.textContent = `BỊ CHẶN · Risk ${cp.risk_score}/100`;
      badge.className = 'status-chip status-blocked';
    }

    const affLabel = cp.affiliate_required
      ? cp.affiliate_disclosed
        ? 'Đã công khai minh bạch (#QuangCao / #TiepThiLienKet)'
        : 'THIẾU nhãn công khai Affiliate — Cần bổ sung!'
      : 'Không chứa link tiếp thị liên kết';

    const issuesHtml =
      cp.issues.length === 0
        ? `<div class="issue-item LOW"><strong>Không phát hiện vi phạm chính sách</strong>Nội dung sạch, an toàn cho YouTube YPP, TikTok, Facebook Reels và tuân thủ pháp lý VN.</div>`
        : cp.issues
            .map(
              (iss) =>
                `<div class="issue-item ${escapeHtml(iss.severity)}">
                  <strong>[${escapeHtml(iss.severity)}] ${escapeHtml(iss.category)}</strong>
                  <div>${escapeHtml(iss.message)}</div>
                  <div style="margin-top:4px;"><em>Gợi ý:</em> ${escapeHtml(iss.recommendation)}</div>
                </div>`
            )
            .join('');

    $('complianceSummary').innerHTML = `
      <div class="compliance-metric-row">
        <span><strong>Trạng thái công khai Affiliate:</strong></span>
        <span>${escapeHtml(affLabel)}</span>
      </div>
      ${issuesHtml}
      <div class="tax-note">${escapeHtml(cp.tax_note)}</div>
    `;
  }

  function updateTagsCounter() {
    const val = $('editTags').value || '';
    const len = val.length;
    const counter = $('tagsCounter');
    counter.textContent = `${len} / 500 ký tự`;
    counter.classList.toggle('over-limit', len > 500);
  }

  function syncEditsBackToModel() {
    if (!currentOutput) return;
    currentOutput.scriptwriter.seo.selected_title = $('editTitle').value.trim();
    currentOutput.scriptwriter.full_voiceover = $('editVoiceover').value.trim();
    currentOutput.scriptwriter.seo.description = $('editDescription').value.trim();
    const rawTags = $('editTags')
      .value.split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    currentOutput.scriptwriter.seo.tags = rawTags;
    currentOutput.scriptwriter.seo.tags_char_count = rawTags.join(', ').length;
    currentOutput.production.n8n_job_payload.voiceover_text = currentOutput.scriptwriter.full_voiceover;
    runComplianceAudit(currentOutput);
    renderCompliancePanel();
    $('rawJsonView').textContent = JSON.stringify(currentOutput, null, 2);
  }

  function renderHistoryTable() {
    const tbody = $('historyTableBody');
    const items = loadHistory();
    if (items.length === 0) {
      tbody.innerHTML =
        '<tr><td colspan="7" class="empty-cell">Chưa có bản ghi xuất bản nào. Hãy chạy 5 Agent và bấm Lưu lên Google Drive.</td></tr>';
      return;
    }

    tbody.innerHTML = items
      .map((item) => {
        const cls =
          item.complianceStatus === 'PASS'
            ? 'status-pass'
            : item.complianceStatus === 'WARN'
            ? 'status-warn'
            : 'status-blocked';
        const linkCell = item.driveUrl
          ? `<a class="drive-link" href="${escapeHtml(item.driveUrl)}" target="_blank" rel="noopener noreferrer">Mở trên Drive (${escapeHtml(item.saveMode || 'OK')})</a>`
          : `<span class="muted">${escapeHtml(item.saveMode || 'Chỉ tạo cục bộ')}</span>`;

        return `
          <tr>
            <td>${escapeHtml(new Date(item.timestamp).toLocaleString('vi-VN'))}</td>
            <td><code>${escapeHtml(item.contentId)}</code></td>
            <td>${escapeHtml(item.platform)}</td>
            <td>${escapeHtml(item.topic)}</td>
            <td><span class="status-chip ${cls}">${escapeHtml(item.complianceStatus)}</span></td>
            <td><code>${escapeHtml(item.folder || '02_Kich_Ban_Va_Content')}</code></td>
            <td>${linkCell}</td>
          </tr>
        `;
      })
      .join('');
  }

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function downloadFile(fileName, content, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = fileName;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  // --- Network Actions: Healthcheck, Save to Google Drive, Offload to n8n ---
  async function checkDriveHealth() {
    const cfg = loadConfig();
    const badge = $('connectionStatusBadge');
    if (!cfg.webhookUrl) {
      badge.textContent = 'Chưa nhập Webhook URL';
      badge.className = 'status-chip status-warn';
      showBanner('error', 'Vui lòng nhập <strong>Apps Script Webhook URL</strong> trong mục Cấu hình kết nối trước khi kiểm tra.');
      return;
    }

    badge.textContent = 'Đang kiểm tra Drive...';
    badge.className = 'status-chip status-info';
    try {
      const sep = cfg.webhookUrl.includes('?') ? '&' : '?';
      const url = `${cfg.webhookUrl}${sep}folderId=${encodeURIComponent(cfg.driveFolderId || DEFAULT_DRIVE_ROOT_ID)}`;
      const res = await fetch(url, { method: 'GET' });
      const data = await res.json();
      if (data.ok) {
        badge.textContent = `Drive Bridge OK (${data.foldersFound || 6} thư mục)`;
        badge.className = 'status-chip status-pass';
        showBanner(
          'success',
          `Kết nối Google Drive thành công tới thư mục <strong>${escapeHtml(data.rootFolderName || data.rootFolderId)}</strong> (${escapeHtml(data.account || 'trungcapphothong@gmail.com')}). Log Sheet: <strong>${data.logSheetConfigured ? 'Đã kích hoạt' : 'Chưa cấu hình'}</strong>.`
        );
      } else {
        throw new Error(data.error || 'Phản hồi không hợp lệ');
      }
    } catch (err) {
      badge.textContent = 'Lỗi kết nối Drive';
      badge.className = 'status-chip status-blocked';
      showBanner('error', `Healthcheck thất bại: ${escapeHtml(err.message)}. Kiểm tra lại quyền triển khai Web App (Anyone) trong Apps Script.`);
    }
  }

  async function saveCurrentToGoogleDrive() {
    if (!currentOutput) return;
    syncEditsBackToModel();

    if (!currentOutput.compliance.approved) {
      showBanner(
        'error',
        '<strong>Bị chặn bởi Compliance Agent:</strong> Nội dung có vi phạm mức CRITICAL hoặc rủi ro >= 50/100. Vui lòng sửa nội dung và bấm "Kiểm duyệt lại" trước khi lưu lên Google Drive.'
      );
      return;
    }

    const cfg = loadConfig();
    if (!cfg.webhookUrl || !cfg.apiToken) {
      $('configPanel').classList.remove('collapsed');
      showBanner(
        'error',
        'Thiếu <strong>Apps Script Webhook URL</strong> hoặc <strong>API Token</strong>. Hãy điền thông tin ở khung Cấu hình kết nối phía trên.'
      );
      return;
    }

    const btn = $('saveDriveBtn');
    btn.disabled = true;
    btn.textContent = 'Đang lưu vào Google Drive...';
    showBanner('info', 'Đang gửi gói tệp (.md, .json, .csv) qua Apps Script Bridge tới 6 thư mục chuẩn...');

    const meta = {
      contentId: currentOutput.meta.content_id,
      platform: currentOutput.meta.platform,
      pillar: currentOutput.strategist.pillar,
      complianceStatus: currentOutput.compliance.status,
      riskScore: currentOutput.compliance.risk_score,
      affiliateDisclosed: currentOutput.compliance.affiliate_disclosed,
    };

    const [scriptSpec, planSpec, compSpec] = currentOutput.archivist.files_to_sync;
    const filesPayload = [
      {
        folder: scriptSpec.folder,
        subfolder: scriptSpec.subfolder,
        fileName: scriptSpec.fileName,
        mimeType: 'text/markdown',
        content: buildScriptMarkdown(currentOutput),
        overwrite: true,
        metadata: meta,
      },
      {
        folder: planSpec.folder,
        subfolder: planSpec.subfolder,
        fileName: planSpec.fileName,
        mimeType: 'application/json',
        content: JSON.stringify(currentOutput, null, 2),
        overwrite: true,
        metadata: meta,
      },
      {
        folder: compSpec.folder,
        subfolder: compSpec.subfolder,
        fileName: compSpec.fileName,
        mimeType: 'text/csv',
        content: buildComplianceCsv(currentOutput),
        overwrite: true,
        metadata: meta,
      },
    ];

    try {
      // Dùng text/plain;charset=utf-8 để tránh CORS preflight OPTIONS với Google Apps Script
      const res = await fetch(cfg.webhookUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'text/plain;charset=utf-8' },
        body: JSON.stringify({
          token: cfg.apiToken,
          rootFolderId: cfg.driveFolderId || DEFAULT_DRIVE_ROOT_ID,
          action: 'save_batch',
          files: filesPayload,
        }),
      });
      const data = await res.json();
      if (!data.ok) {
        throw new Error(data.error || 'Apps Script trả về lỗi.');
      }

      const linksHtml = (data.results || [{ fileName: scriptSpec.fileName, url: data.url, folder: data.folder }])
        .map(
          (r) =>
            `<li><code>${escapeHtml(r.folder)}/${escapeHtml(r.fileName || '')}</code> — <a class="drive-link" href="${escapeHtml(r.url)}" target="_blank" rel="noopener noreferrer">Mở tệp trên Drive</a></li>`
        )
        .join('');

      showBanner('success', `<strong>Lưu thành công ${data.count || 1} tệp lên Google Drive!</strong><ul style="margin:6px 0 0 18px;padding:0;">${linksHtml}</ul>`);

      const history = loadHistory();
      history.unshift({
        timestamp: new Date().toISOString(),
        contentId: currentOutput.meta.content_id,
        platform: currentOutput.meta.platform,
        topic: currentOutput.meta.topic,
        complianceStatus: currentOutput.compliance.status,
        folder: data.folder || `${scriptSpec.folder}/${scriptSpec.subfolder}`,
        driveUrl: data.url || '',
        saveMode: `Đã lưu ${data.count || 1} tệp`,
      });
      saveHistory(history);
    } catch (err) {
      showBanner('error', `Không thể lưu lên Google Drive: ${escapeHtml(err.message)}`);
    } finally {
      btn.disabled = false;
      btn.textContent = 'Lưu lên Google Drive';
    }
  }

  async function sendProductionJobToN8n() {
    if (!currentOutput) return;
    syncEditsBackToModel();
    const cfg = loadConfig();

    if (!cfg.n8nWebhookUrl) {
      $('configPanel').classList.remove('collapsed');
      showBanner(
        'info',
        'Chưa cấu hình <strong>n8n / Ubuntu Server Webhook URL</strong>. Thầy có thể dán URL webhook của <code>thaydiep.app.n8n.cloud</code> vào Cấu hình, hoặc tải tệp JSON để chạy trên Ubuntu Server.'
      );
      return;
    }

    const btn = $('sendN8nBtn');
    btn.disabled = true;
    btn.textContent = 'Đang gửi Job...';
    try {
      const res = await fetch(cfg.n8nWebhookUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(currentOutput.production.n8n_job_payload),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      showBanner(
        'success',
        `Đã chuyển Job render <code>${escapeHtml(currentOutput.meta.content_id)}</code> sang n8n / Ubuntu Home Server thành công (FFmpeg + Edge-TTS + Faster-Whisper sẽ xử lý ngoài Vercel).`
      );
    } catch (err) {
      showBanner('error', `Gửi Job sang n8n thất bại: ${escapeHtml(err.message)}. Kiểm tra CORS/Webhook trên n8n.`);
    } finally {
      btn.disabled = false;
      btn.textContent = 'Gửi Job Render (n8n)';
    }
  }

  // --- Wire Events ---
  function bindEvents() {
    $('toggleConfigBtn').addEventListener('click', () => {
      $('configPanel').classList.toggle('collapsed');
    });

    $('configForm').addEventListener('submit', (e) => {
      e.preventDefault();
      const cfg = {
        webhookUrl: $('cfgWebhookUrl').value.trim(),
        apiToken: $('cfgApiToken').value.trim(),
        driveFolderId: $('cfgDriveFolderId').value.trim() || DEFAULT_DRIVE_ROOT_ID,
        geminiKey: $('cfgGeminiKey').value.trim(),
        n8nWebhookUrl: $('cfgN8nWebhookUrl').value.trim(),
      };
      saveConfig(cfg);
      $('configSaveHint').textContent = 'Đã lưu cấu hình vào localStorage.';
      setTimeout(() => {
        $('configSaveHint').textContent = '';
      }, 3000);
    });

    $('clearSecretsBtn').addEventListener('click', () => {
      const cfg = loadConfig();
      cfg.apiToken = '';
      cfg.geminiKey = '';
      saveConfig(cfg);
      $('configSaveHint').textContent = 'Đã xóa API Token và Gemini Key khỏi trình duyệt.';
    });

    $('testBridgeBtn').addEventListener('click', checkDriveHealth);

    $('fillSampleBtn').addEventListener('click', () => {
      $('inputPlatform').value = 'Shopee Video';
      $('inputFormat').value = '9:16';
      $('inputPillar').value = 'Chuyển đổi (Affiliate / Sản phẩm số)';
      $('inputTopic').value = 'Review thực tế Micro thu âm cài áo lọc ồn dưới 500k cho giáo viên dạy online & người mới xây kênh';
      $('inputAffiliatePreset').value = 'AFF-MIC-01';
      $('inputIncludeDisclosure').checked = true;
    });

    $('generatorForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      hideBanner();
      const topic = $('inputTopic').value.trim();
      if (!topic) return;

      const input = {
        platform: $('inputPlatform').value,
        videoFormat: $('inputFormat').value,
        pillar: $('inputPillar').value,
        topic,
        affiliateId: $('inputAffiliatePreset').value,
        includeDisclosure: $('inputIncludeDisclosure').checked,
      };
      const cfg = loadConfig();

      const btn = $('runAgentsBtn');
      btn.disabled = true;
      btn.textContent = 'Đang chạy 5 Agent...';
      setStepperState(0, false);

      try {
        for (let step = 0; step < 5; step++) {
          setStepperState(step, false);
          await new Promise((r) => setTimeout(r, 90));
        }

        if (cfg.geminiKey && cfg.geminiKey.trim().length > 10) {
          try {
            currentOutput = await generateWithGemini(input, cfg);
          } catch (geminiErr) {
            currentOutput = generateOffline5Agents(input, cfg);
            showBanner(
              'info',
              `Không gọi được Gemini API (${escapeHtml(geminiErr.message)}); hệ thống đã tự động chuyển sang bộ sinh mẫu có cấu trúc Offline 0đ.`
            );
          }
        } else {
          currentOutput = generateOffline5Agents(input, cfg);
        }

        setStepperState(5, true);
        renderCurrentOutput();

        // Add draft run to local history
        const history = loadHistory();
        history.unshift({
          timestamp: currentOutput.meta.generated_at,
          contentId: currentOutput.meta.content_id,
          platform: currentOutput.meta.platform,
          topic: currentOutput.meta.topic,
          complianceStatus: currentOutput.compliance.status,
          folder: `${currentOutput.archivist.files_to_sync[0].folder}/${currentOutput.archivist.files_to_sync[0].subfolder}`,
          driveUrl: '',
          saveMode: 'Đã tạo (chưa lưu Drive)',
        });
        saveHistory(history);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Chạy 5 Agent ngay';
      }
    });

    // Live edit sync
    $('editTags').addEventListener('input', updateTagsCounter);
    $('recheckComplianceBtn').addEventListener('click', () => {
      syncEditsBackToModel();
      showBanner('info', `Đã kiểm duyệt lại: trạng thái <strong>${currentOutput.compliance.status}</strong> (Risk ${currentOutput.compliance.risk_score}/100).`);
    });

    $('applyDisclosureBtn').addEventListener('click', () => {
      if (!currentOutput) return;
      let desc = $('editDescription').value.trim();
      if (!/lưu ý minh bạch/i.test(desc)) {
        desc += `\n\n${DISCLOSURE_TEXT_VI}`;
      }
      if (!/#quangcao/i.test(desc)) {
        desc += `\n${DISCLOSURE_HASHTAGS.join(' ')}`;
      }
      $('editDescription').value = desc;
      for (const ht of DISCLOSURE_HASHTAGS) {
        if (!currentOutput.scriptwriter.seo.hashtags.includes(ht)) {
          currentOutput.scriptwriter.seo.hashtags.push(ht);
        }
      }
      syncEditsBackToModel();
      showBanner('success', 'Đã tự động bổ sung câu tuyên bố minh bạch Affiliate và nhãn #QuangCao / #TiepThiLienKet.');
    });

    $('saveDriveBtn').addEventListener('click', saveCurrentToGoogleDrive);
    $('sendN8nBtn').addEventListener('click', sendProductionJobToN8n);

    $('downloadMdBtn').addEventListener('click', () => {
      if (!currentOutput) return;
      syncEditsBackToModel();
      const spec = currentOutput.archivist.files_to_sync[0];
      downloadFile(spec.fileName, buildScriptMarkdown(currentOutput), 'text/markdown;charset=utf-8');
    });

    $('downloadJsonBtn').addEventListener('click', () => {
      if (!currentOutput) return;
      syncEditsBackToModel();
      const spec = currentOutput.archivist.files_to_sync[1];
      downloadFile(spec.fileName, JSON.stringify(currentOutput, null, 2), 'application/json;charset=utf-8');
    });

    $('copyScriptBtn').addEventListener('click', async () => {
      if (!currentOutput) return;
      syncEditsBackToModel();
      try {
        await navigator.clipboard.writeText(buildScriptMarkdown(currentOutput));
        showBanner('success', 'Đã sao chép toàn bộ kịch bản & SEO chuẩn Markdown vào clipboard.');
      } catch {
        showBanner('error', 'Trình duyệt không cho phép truy cập clipboard tự động.');
      }
    });

    $('exportHistoryCsvBtn').addEventListener('click', () => {
      const items = loadHistory();
      const esc = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
      const header = ['Thoi_Gian', 'Ma_Noi_Dung', 'Nen_Tang', 'Chu_De', 'Compliance', 'Thu_Muc_Drive', 'Link_Drive', 'Trang_Thai'];
      const rows = items.map((i) =>
        [i.timestamp, i.contentId, i.platform, i.topic, i.complianceStatus, i.folder, i.driveUrl, i.saveMode].map(esc).join(',')
      );
      downloadFile('lich_su_xuat_ban_xmasterai.csv', '\uFEFF' + [header.join(','), ...rows].join('\n'), 'text/csv;charset=utf-8');
    });

    $('clearHistoryBtn').addEventListener('click', () => {
      saveHistory([]);
    });

    // Tabs switching
    document.querySelectorAll('.tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        const target = btn.dataset.tab;
        document.querySelectorAll('.tab-btn').forEach((b) => {
          b.classList.toggle('active', b === btn);
          b.setAttribute('aria-selected', String(b === btn));
        });
        document.querySelectorAll('.tab-pane').forEach((pane) => {
          pane.classList.toggle('active', pane.id === `tab-${target}`);
        });
      });
    });
  }

  // --- Bootstrap ---
  document.addEventListener('DOMContentLoaded', () => {
    const cfg = loadConfig();
    syncConfigUI(cfg);
    if (cfg.webhookUrl && cfg.apiToken) {
      $('configPanel').classList.add('collapsed');
    }
    bindEvents();
    renderHistoryTable();
    preloadPrompts();
  });
})();

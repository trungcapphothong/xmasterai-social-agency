"""Agent 4: Compliance & Monetization Agent — Policy Guardrails, Anti-Scam Audit, Affiliate & Tax Ledger."""

from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional

from xmasterai_agency.agents.base import BaseAgent
from xmasterai_agency.models import (
    AffiliateProduct,
    ComplianceIssue,
    ComplianceOutput,
    ContentPillar,
    ScriptOutput,
)


DEFAULT_AFFILIATE_CATALOG: Dict[str, AffiliateProduct] = {
    "AFF-MIC-01": AffiliateProduct(
        product_id="AFF-MIC-01",
        name="Micro thu âm cài áo không dây lọc ồn chủ động (Type-C / Lightning)",
        network="Shopee Affiliate",
        url="https://s.shopee.vn/xmasterai-micro-cai-ao-demo",
        commission_rate_pct=6.5,
        category="Thiết bị thu âm & Giảng dạy",
        notes="Đã kiểm thử chống ồn tốt cho quay video 9:16 và dạy học trực tuyến.",
    ),
    "AFF-STEM-02": AffiliateProduct(
        product_id="AFF-STEM-02",
        name="Bộ Kit Học tập STEM IoT ESP32 / Arduino UNO R3 đầy đủ cảm biến",
        network="YouTube Shopping",
        url="https://s.shopee.vn/xmasterai-kit-stem-esp32-demo",
        commission_rate_pct=5.0,
        category="Học cụ STEM / STEAM",
        notes="Phù hợp dự án STEM lớp 10-12 theo Thông tư 86/2026/TT-BGDĐT.",
    ),
    "AFF-LIGHT-03": AffiliateProduct(
        product_id="AFF-LIGHT-03",
        name="Đèn LED kẹp bàn quay video CRI >90 bảo vệ mắt",
        network="Shopee Affiliate",
        url="https://s.shopee.vn/xmasterai-den-led-quay-video-demo",
        commission_rate_pct=7.0,
        category="Ánh sáng & Setup bàn làm việc",
        notes="Tối ưu góc quay trong phòng học/nhà riêng, không chói màn hình.",
    ),
    "AFF-STAND-04": AffiliateProduct(
        product_id="AFF-STAND-04",
        name="Combo Chân máy Tripod hợp kim + Kẹp điện thoại xoay 360 độ",
        network="YouTube Shopping",
        url="https://s.shopee.vn/xmasterai-tripod-quay-video-demo",
        commission_rate_pct=8.0,
        category="Phụ kiện quay phim",
        notes="Chuyển đổi nhanh giữa khung hình dọc 9:16 và ngang 16:9.",
    ),
    "AFF-KB-05": AffiliateProduct(
        product_id="AFF-KB-05",
        name="Combo Bàn phím cơ Silent & Chuột công thái học chống mỏi cổ tay",
        network="Shopee Affiliate",
        url="https://s.shopee.vn/xmasterai-ban-phim-cong-thai-hoc-demo",
        commission_rate_pct=5.5,
        category="Phụ kiện Tin học & Lập trình",
        notes="Phù hợp giáo viên soạn giáo án và lập trình viên.",
    ),
    "AFF-BOOK-06": AffiliateProduct(
        product_id="AFF-BOOK-06",
        name="Bộ Sách Tư duy Lập trình Python & Ứng dụng AI Thực chiến (Bản quyền)",
        network="CPA/CPS",
        url="https://s.shopee.vn/xmasterai-sach-python-ai-demo",
        commission_rate_pct=10.0,
        category="Sách & Học liệu bản quyền",
        notes="100% sách bản quyền nhà xuất bản uy tín.",
    ),
    "DIG-COURSE-01": AffiliateProduct(
        product_id="DIG-COURSE-01",
        name="Hệ thống Tài nguyên & Khóa thực hành AI Giáo dục XMasterAI TMĐ",
        network="XMasterAI Digital",
        url="https://thaydiep.pro/ai",
        commission_rate_pct=100.0,
        category="Sản phẩm số chính chủ",
        notes="Khung R-C-D-S-O, mẫu giáo án CV 5512, công cụ chấm điểm và điểm danh QR.",
    ),
    "DIG-TEMPLATE-02": AffiliateProduct(
        product_id="DIG-TEMPLATE-02",
        name="Bộ Mẫu Quản trị Kênh & Sổ Theo dõi Doanh thu - Thuế Affiliate (Google Sheets)",
        network="XMasterAI Digital",
        url="https://thaydiep.pro",
        commission_rate_pct=100.0,
        category="Sản phẩm số chính chủ",
        notes="Tặng kèm cộng đồng Thực học - Thực hành.",
    ),
}

_COPYRIGHT_RISK_KEYWORDS = [
    "tải nhạc trend tiktok",
    "dùng nhạc có bản quyền",
    "reup video",
    "tải video tiktok có logo",
    "bẻ khóa phần mềm",
    "windows crack",
    "office crack",
]

_MEDICAL_FINANCE_ABSOLUTE_CLAIMS = [
    "chữa khỏi 100%",
    "cam kết lãi suất",
    "đầu tư không bao giờ lỗ",
    "x10 tài khoản",
]


class ComplianceMonetizationAgent(BaseAgent):
    name = "ComplianceMonetizationAgent"
    role_description = (
        "Kiểm duyệt bản quyền, chính sách cộng đồng, chống bẫy MMO lừa đảo; "
        "gắn link Affiliate minh bạch & khởi tạo sổ theo dõi doanh thu/thuế."
    )

    def __init__(self, config, llm=None, affiliate_catalog: Optional[Dict[str, AffiliateProduct]] = None) -> None:
        super().__init__(config, llm)
        self.affiliate_catalog = affiliate_catalog or DEFAULT_AFFILIATE_CATALOG

    def run(
        self,
        script: ScriptOutput,
        output_dir: Optional[Path] = None,
    ) -> ComplianceOutput:
        out_dir = (output_dir or self.config.output_dir) / self.config.google_drive.folders.affiliate_monetization
        out_dir.mkdir(parents=True, exist_ok=True)

        full_text = f"{script.seo.selected_title}\n{script.full_voiceover_text}\n{script.seo.description}".lower()
        issues: List[ComplianceIssue] = []
        risk_score = 0

        # 1. Check MMO Scam / Policy Violation Red Flags
        # Ignore phrases explicitly framed as warnings ("cảnh báo", "tránh", "không", "đừng", "bẫy")
        for flag in self.config.compliance.mmo_scam_red_flags:
            fl = flag.lower()
            if fl in full_text:
                idx = full_text.find(fl)
                window = full_text[max(0, idx - 60) : idx + len(fl) + 40]
                is_educational_warning = any(
                    w in window for w in ["cảnh báo", "bẫy", "tránh", "đừng", "không nên", "nói không", "lừa đảo"]
                )
                if is_educational_warning:
                    issues.append(
                        ComplianceIssue(
                            severity="LOW",
                            category="MMO Anti-Scam Context Check",
                            message=f"Phát hiện cụm từ nhạy cảm '{flag}' nhưng nằm trong ngữ cảnh cảnh báo giáo dục.",
                            matched_term=flag,
                            recommendation="Giữ rõ giọng điệu cảnh báo, không để câu trích xuất tách rời gây hiểu lầm.",
                        )
                    )
                    risk_score += 5
                else:
                    issues.append(
                        ComplianceIssue(
                            severity="CRITICAL",
                            category="MMO Scam / Misleading Income Policy",
                            message=f"Phát hiện cụm từ vi phạm chính sách chống lừa đảo/thổi phồng thu nhập: '{flag}'.",
                            matched_term=flag,
                            recommendation="Xóa hoặc viết lại theo hướng chia sẻ kỹ năng thực tế, minh bạch rủi ro.",
                        )
                    )
                    risk_score += 45

        # 2. Check Copyright & Reused Content risks
        for kw in _COPYRIGHT_RISK_KEYWORDS:
            if kw in full_text:
                idx = full_text.find(kw)
                window = full_text[max(0, idx - 50) : idx + len(kw) + 40]
                if not any(w in window for w in ["không", "tránh", "đừng", "cảnh báo", "nói không"]):
                    issues.append(
                        ComplianceIssue(
                            severity="HIGH",
                            category="Copyright & Reused Content Risk",
                            message=f"Nguy cơ vi phạm bản quyền / Reused Content với cụm từ: '{kw}'.",
                            matched_term=kw,
                            recommendation="Chỉ dùng nhạc CC0/YouTube Audio Library, phần mềm nguồn mở hợp pháp và quay dựng gốc.",
                        )
                    )
                    risk_score += 30

        # 3. Check Absolute Financial/Medical Claims
        for claim in _MEDICAL_FINANCE_ABSOLUTE_CLAIMS:
            if claim in full_text:
                issues.append(
                    ComplianceIssue(
                        severity="CRITICAL",
                        category="Prohibited Absolute Claims",
                        message=f"Cụm từ khẳng định tuyệt đối bị cấm trên YouTube/TikTok/Facebook: '{claim}'.",
                        matched_term=claim,
                        recommendation="Loại bỏ khẳng định 100%, thay bằng trải nghiệm cá nhân và khuyến nghị kiểm chứng.",
                    )
                )
                risk_score += 45

        # 4. Validate YouTube Tags <= 500 chars
        if script.seo.tags_char_count > self.config.seo.max_tags_chars:
            issues.append(
                ComplianceIssue(
                    severity="MEDIUM",
                    category="SEO Platform Limit",
                    message=f"Tổng ký tự thẻ Tags ({script.seo.tags_char_count}) vượt giới hạn {self.config.seo.max_tags_chars}.",
                    recommendation="Cắt bớt thẻ phụ để tổng độ dài <= 500 ký tự.",
                )
            )
            risk_score += 15

        # 5. Attach Affiliate product & mandatory Vietnamese transparent disclosure
        attached: Optional[AffiliateProduct] = None
        if script.affiliate_product_id and script.affiliate_product_id in self.affiliate_catalog:
            attached = self.affiliate_catalog[script.affiliate_product_id]
        elif script.pillar == ContentPillar.CHUYEN_DOI:
            attached = self.affiliate_catalog["AFF-MIC-01"]

        updated_desc = script.seo.description.rstrip()
        updated_hashtags = list(script.seo.hashtags)
        disclosure_applied = False

        if attached:
            updated_desc += (
                f"\n\n🛒 LIÊN KẾT SẢN PHẨM / HỌC LIỆU GỢI Ý ({attached.network}):\n"
                f"- {attached.name}: {attached.url}\n"
            )
            if self.config.compliance.require_affiliate_disclosure:
                updated_desc += f"\n⚖️ {self.config.compliance.disclosure_text_vi}\n"
                for tag in self.config.compliance.disclosure_hashtags:
                    if tag not in updated_hashtags:
                        updated_hashtags.append(tag)
                disclosure_applied = True

        risk_score = min(100, risk_score)
        has_critical = any(i.severity == "CRITICAL" for i in issues)
        if has_critical or risk_score >= 50:
            status = "BLOCKED"
            approved = False
        elif issues:
            status = "PASS_WITH_WARNINGS"
            approved = True
        else:
            status = "PASS"
            approved = True

        tax_note = (
            f"Lưu ý thuế VN: Ghi nhận doanh thu Affiliate/YPP vào sổ kế toán cá nhân; "
            f"khấu trừ tại nguồn {int(self.config.compliance.tax_withholding_rate_personal * 100)}% "
            f"đối với khoản chi trả vãng lai từ 2.000.000 VNĐ/lần trở lên và kê khai quyết toán thuế TNCN theo quy định."
        )

        # Export per-content audit JSON + ensure Master Affiliate Registry & Tax Ledger CSV exist
        audit_json_path = out_dir / f"kiem_duyet_{script.content_id}.json"
        registry_csv_path = self.export_affiliate_registry_csv(out_dir)
        tax_ledger_path = self.export_tax_tracker_csv(out_dir)

        result = ComplianceOutput(
            content_id=script.content_id,
            approved=approved,
            status=status,
            risk_score=risk_score,
            issues=issues,
            attached_affiliate=attached,
            updated_description=updated_desc,
            updated_hashtags=updated_hashtags,
            disclosure_applied=disclosure_applied,
            tax_compliance_note=tax_note,
            artifact_paths={
                "compliance_audit_json": str(audit_json_path),
                "affiliate_registry_csv": str(registry_csv_path),
                "revenue_tax_ledger_csv": str(tax_ledger_path),
            },
        )
        audit_json_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
        return result

    def export_affiliate_registry_csv(self, out_dir: Path) -> Path:
        path = out_dir / "danh_sach_link_affiliate_xmasterai.csv"
        with path.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow([
                "Mã SP",
                "Tên sản phẩm / Học liệu",
                "Mạng lưới (Network)",
                "Đường link Affiliate (Thay link thật)",
                "Hoa hồng dự kiến (%)",
                "Danh mục",
                "Ghi chú minh bạch",
            ])
            for prod in self.affiliate_catalog.values():
                writer.writerow([
                    prod.product_id,
                    prod.name,
                    prod.network,
                    prod.url,
                    prod.commission_rate_pct,
                    prod.category,
                    prod.notes,
                ])
        return path

    def export_tax_tracker_csv(self, out_dir: Path) -> Path:
        path = out_dir / "so_theo_doi_doanh_thu_va_thue_affiliate.csv"
        if not path.exists():
            with path.open("w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow([
                    "Tháng/Năm",
                    "Ngày ghi nhận",
                    "Nguồn thu (YPP / Shopee / YT Shopping / FB Stars / Digital)",
                    "Mã nội dung",
                    "Số lượt Click",
                    "Số đơn chuyển đổi",
                    "Doanh thu gộp (VNĐ)",
                    "Thuế TNCN tạm khấu trừ 10% (VNĐ)",
                    "Thực nhận (VNĐ)",
                    "Chứng từ khấu trừ thuế",
                    "Ghi chú",
                ])
                writer.writerow([
                    date.today().strftime("%Y-%m"),
                    date.today().isoformat(),
                    "Shopee Affiliate (Mẫu khởi tạo)",
                    "XMA-D04-SHO",
                    0,
                    0,
                    0,
                    0,
                    0,
                    "Chưa phát sinh",
                    "Cập nhật định kỳ cuối tuần; lưu chứng từ khấu trừ thuế 10% khi thanh toán >= 2.000.000đ",
                ])
        return path

    def summarize_result(self, result: ComplianceOutput) -> str:
        aff = result.attached_affiliate.product_id if result.attached_affiliate else "None"
        return f"Audit {result.content_id}: {result.status} (risk={result.risk_score}/100, affiliate={aff})."

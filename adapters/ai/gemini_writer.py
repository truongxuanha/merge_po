# -*- coding: utf-8 -*-
"""Adapter: dùng Google Gemini (SDK `google.genai`) soạn nội dung sản phẩm theo style Sapo OKS."""
import json
import logging
import re
from typing import Dict, List

from domain.entities import ProductDraft, ScrapedPage
from ports.ai_writer import IAIWriter

log = logging.getLogger(__name__)

# Cắt mỗi nguồn còn từng đó chars để gói prompt không vượt token limit.
_PER_PAGE_CHARS = 4500
# Tổng số ảnh tối đa lấy từ các pages.
_MAX_IMAGES = 8

# JSON schema cho response — Gemini sẽ tuân theo cấu trúc này.
_RESPONSE_SCHEMA: Dict = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "alias": {"type": "string"},
        "brand": {"type": "string"},
        "product_type": {"type": "string"},
        "tags": {"type": "string"},
        "sku": {"type": "string"},
        "seo_title": {"type": "string"},
        "seo_description": {"type": "string"},
        "short_desc_html": {"type": "string"},
        "description_html": {"type": "string"},
        "image_captions": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "title",
        "short_desc_html",
        "description_html",
        "seo_title",
        "seo_description",
    ],
}


# Style guide rút ra từ file export OKS (mô tả style để Gemini bắt chước).
_STYLE_GUIDE = """
PHONG CÁCH VIẾT (bám sát mẫu shop OKS - chuyên thiết bị/phụ tùng cơ khí công nghiệp B2B):

1. Tiêu đề sản phẩm (title):
   - Format: "<Loại SP> <Thương hiệu> <Mã series> (<MNR/mã đầy đủ>)"
   - Ví dụ: "Động Cơ Servo Bosch Rexroth MSK060C-0300-NN-M1-UG0-NNNN (MNR: R911306052)"
   - Mỗi chữ chính được Viết Hoa Chữ Cái Đầu, mã giữ nguyên format.

2. Mô tả ngắn (short_desc_html) - 2-4 đoạn <p>:
   - Đoạn 1: tên SP in đậm + xuất xứ + 1-2 thông số nổi bật + CTA "Liên hệ OKS để có giá tốt nhất!"
   - Hoặc liệt kê quick info: Thương hiệu / Loại / Tình trạng / Mã SP / Liên hệ 0912.xxx
   - Tổng độ dài ~150-300 ký tự, dùng <strong> bôi đậm điểm chính.

3. Mô tả sản phẩm (description_html) - HTML có cấu trúc rõ:
   - <h4>1. Tổng quan về ...</h4>
   - <p>Đoạn giới thiệu chung 2-4 câu, nhấn vào ứng dụng + thương hiệu.</p>
   - <h4>2. Thông số kỹ thuật chi tiết</h4>
   - <table border="1" cellpadding="1" cellspacing="1" style="width:500px;">
       <tbody>
         <tr><td><b>Thương hiệu</b></td><td>Bosch Rexroth (Germany)</td></tr>
         <tr><td><b>Mã sản phẩm</b></td><td>MSK060C-0300-...</td></tr>
         ... (mỗi spec là 1 <tr>)
       </tbody>
     </table>
   - <h4>3. Ưu điểm / Đặc điểm nổi bật</h4>
   - <ul><li><strong>Tên đặc điểm:</strong>&nbsp;Mô tả ngắn.</li>...</ul>
   - <h4>4. Ứng dụng</h4>
   - <p>Liệt kê các ngành/máy móc thường dùng SP này.</p>

4. SEO:
   - seo_title: 50-70 ký tự, chứa tên SP + thương hiệu + "chính hãng" hoặc "giá tốt".
   - seo_description: ~150-160 ký tự, có CTA.

5. Tags: 3-6 tag cách nhau bởi dấu phẩy (không có hashtag).
   Ví dụ: "động cơ servo, bosch rexroth, msk060c, r911306052"

6. Alias: URL slug không dấu, không khoảng trắng. VD: "dong-co-servo-bosch-rexroth-msk060c-0300-r911306052"

7. Brand: TÊN thương hiệu thuần (vd: "Bosch Rexroth", "NSK", "SKF", "Threebond").

8. Product_type: loại sản phẩm tổng quát (vd: "Động cơ Servo", "Vòng bi", "Keo công nghiệp").

9. SKU: nếu nguồn có mã sản phẩm thì dùng, không thì để trống (writer sẽ tự fallback alias).

10. image_captions: mảng chú thích cho từng ảnh theo thứ tự trong nguồn,
    ví dụ ["Hình tổng thể động cơ Servo Bosch Rexroth MSK060C",
           "Cận cảnh trục và mặt bích", "Tem nhãn thông số kỹ thuật"].

QUY TẮC:
- BÁM SÁT dữ liệu nguồn, KHÔNG bịa thông số kỹ thuật.
- Nếu nguồn thiếu thông số, ghi "Liên hệ" thay vì bịa số.
- Văn phong chuyên nghiệp, hướng khách B2B (nhà máy, xưởng cơ khí), KHÔNG dùng emoji.
- HTML phải hợp lệ, KHÔNG dùng markdown (`**bold**` hay `# heading`).
""".strip()


class GeminiWriter(IAIWriter):
    """Soạn ProductDraft từ các trang đã crawl, dùng Gemini (mặc định 2.5 Pro)."""

    def __init__(self, api_key: str, model: str = "gemini-2.5-pro"):
        if not api_key:
            raise ValueError("GeminiWriter: api_key is required")
        from google import genai  # import lazy
        self._client = genai.Client(api_key=api_key)
        self._model = model
        # Lưu key để scrub khỏi error message; KHÔNG log, KHÔNG expose.
        self._api_key = api_key

    def _scrub(self, msg: str) -> str:
        """Loại key/khoá nhạy cảm khỏi error message trước khi log/raise."""
        if not msg:
            return msg
        s = str(msg)
        if self._api_key and self._api_key in s:
            s = s.replace(self._api_key, "***REDACTED***")
        # Generic Gemini key pattern (AIza + 35 ký tự)
        s = re.sub(r"AIza[\w\-]{30,45}", "***REDACTED***", s)
        return s

    def compose(self, name: str, pages: List[ScrapedPage]) -> ProductDraft:
        valid_pages = [p for p in pages if not p.is_empty]
        if not valid_pages:
            log.warning("GeminiWriter.compose: no valid pages for %r", name)
            return ProductDraft(name=name)

        prompt = self._build_prompt(name, valid_pages)
        raw_text = self._call_gemini(prompt)
        data = self._parse_json(raw_text)

        if not data:
            log.warning("GeminiWriter: JSON parse failed for %r, retry with 1 page", name)
            short_prompt = self._build_prompt(name, valid_pages[:1])
            raw_text = self._call_gemini(short_prompt)
            data = self._parse_json(raw_text)

        if not data:
            raise RuntimeError("Gemini không trả được JSON hợp lệ sau 2 lần thử")

        return ProductDraft(
            name=name,
            title=str(data.get("title", "")).strip() or name,
            alias=str(data.get("alias", "")).strip(),
            brand=str(data.get("brand", "")).strip(),
            product_type=str(data.get("product_type", "")).strip(),
            tags=str(data.get("tags", "")).strip(),
            sku=str(data.get("sku", "")).strip(),
            seo_title=str(data.get("seo_title", "")).strip(),
            seo_description=str(data.get("seo_description", "")).strip(),
            short_desc_html=str(data.get("short_desc_html", "")).strip(),
            description_html=str(data.get("description_html", "")).strip(),
            image_urls=self._collect_images(valid_pages),
            image_captions=[
                str(x).strip() for x in (data.get("image_captions") or []) if x
            ],
            source_urls=[p.url for p in valid_pages],
        )

    # ------------------- internals -------------------

    def _call_gemini(self, prompt: str) -> str:
        try:
            resp = self._client.models.generate_content(
                model=self._model,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": _RESPONSE_SCHEMA,
                    "temperature": 0.5,
                },
            )
            return (resp.text or "").strip()
        except Exception as e:
            safe_msg = self._scrub(str(e))
            log.error("Gemini call FAIL: %s", safe_msg)
            raise RuntimeError(safe_msg) from None

    @staticmethod
    def _build_prompt(name: str, pages: List[ScrapedPage]) -> str:
        sources_block = []
        for i, p in enumerate(pages, 1):
            content = (p.text or "")[:_PER_PAGE_CHARS]
            sources_block.append(
                f"--- NGUỒN {i} ---\n"
                f"URL: {p.url}\n"
                f"Tiêu đề trang: {p.title}\n"
                f"Số ảnh thu được: {len(p.image_urls)}\n"
                f"Nội dung trích:\n{content}\n"
            )
        sources_text = "\n".join(sources_block)

        return (
            "Bạn là copywriter chuyên nghiệp viết nội dung sản phẩm cho website "
            "bán thiết bị cơ khí công nghiệp (B2B). Bạn sẽ tổng hợp dữ liệu từ "
            "các nguồn web và viết bài chuẩn theo phong cách của shop OKS.\n\n"
            f"--- TÊN SẢN PHẨM USER YÊU CẦU ---\n{name}\n\n"
            f"--- STYLE BẮT BUỘC BÁM THEO ---\n{_STYLE_GUIDE}\n\n"
            f"--- DỮ LIỆU THU THẬP ({len(pages)} nguồn) ---\n{sources_text}\n"
            "--- YÊU CẦU ---\n"
            "Trả về JSON hợp lệ theo schema đã quy định. Mọi mô tả viết bằng tiếng Việt.\n"
        )

    @staticmethod
    def _parse_json(raw: str) -> Dict:
        if not raw:
            return {}
        text = raw.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```\s*$", "", text)
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            log.warning("JSON parse error: %s ; head=%r", e, text[:200])
            return {}

    @staticmethod
    def _collect_images(pages: List[ScrapedPage]) -> List[str]:
        seen = set()
        out: List[str] = []
        for p in pages:
            for url in p.image_urls:
                if url in seen:
                    continue
                seen.add(url)
                out.append(url)
                if len(out) >= _MAX_IMAGES:
                    return out
        return out

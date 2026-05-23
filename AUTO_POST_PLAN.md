# Kế hoạch: Auto Research SP & Sinh file Sapo Import (.xlsx)

> Module: đọc Excel `Tên SP | URL nguồn` → crawl + search bổ sung → Gemini soạn nội dung
> theo phong cách shop OKS → xuất file Excel chuẩn template import của **Sapo**.
> User chỉ cần **tải file rồi Import** trong admin Sapo (Sapo lo phần tạo SP + tải ảnh).

---

## 🎯 Mục tiêu cuối

| | |
|---|---|
| **Input** | 1 file `.xlsx` (cột A = Tên SP, cột B = URL nguồn) + Gemini API Key paste trên UI |
| **Output** | 1 file `.xlsx` đúng format `Mẫu file nhập` của Sapo (36 cột, sheet `Mẫu file nhập`) |
| **Hành động cuối của user** | Admin Sapo → Sản phẩm → Nhập file → upload file vừa tải |
| **Triển khai** | Chạy local **HOẶC** deploy lên server bất kỳ (không cần Playwright, không cần browser) |
| **Bảo mật** | Gemini API Key chỉ ở RAM 1 request, KHÔNG ghi disk, KHÔNG log |

### Vì sao chọn approach này
- ✅ Đơn giản: chỉ thuần Python + openpyxl + Gemini API.
- ✅ Không bị giới hạn gói Sapo (gói nào cũng có chức năng "Nhập file Excel").
- ✅ Không cần tài khoản/credential Sapo trong code.
- ✅ User KIỂM SOÁT cuối: review file trước khi import.
- ✅ Deploy được serverless (Vercel) nếu cần.

---

## 1. Kiến trúc (Clean Architecture, giữ nguyên pattern cũ)

```
domain/entities.py
  ProductDraft          # Bản thảo SP do AI sinh
  ScrapedPage           # Nội dung 1 URL đã crawl
  SearchHit             # 1 kết quả search web
  AutoPostItemResult    # Kết quả xử lý 1 dòng
  AutoPostBatchResult   # Tổng kết cả file

ports/
  web_scraper.py            IWebScraper
  web_searcher.py           IWebSearcher
  ai_writer.py              IAIWriter
  auto_post_input.py        IAutoPostInputReader
  import_template_writer.py IImportTemplateWriter   ← thay cho ICMSPublisher

adapters/
  excel/auto_post_input_reader.py  ExcelAutoPostInputReader   (đọc Tên SP + URL)
  excel/sapo_import_writer.py      SapoImportWriter           (ghi 36 cột Sapo)
  scraping/requests_scraper.py     RequestsScraper            (requests + readability)
  search/duckduckgo_searcher.py    DuckDuckGoSearcher         (ddgs, miễn phí)
  ai/gemini_writer.py              GeminiWriter               (google-genai)

use_cases/auto_post_use_case.py
  AutoPostUseCase
    execute(xlsx_in, xlsx_out, gemini_api_key, do_search, max_extra_sources)
      → đọc input
      → for each row: crawl + search + AI compose → ProductDraft
      → ghi tất cả Draft thành 1 file Excel
      → trả AutoPostBatchResult

web/
  routes/auto_post.py       POST /auto_post/run, GET /download_auto_post
  templates/auto_post.html  UI: nhập key + upload file + nút download
```

**Điểm khác biệt với cũ**:
- Bỏ `cms_publisher.py` & `adapters/cms/` (Playwright Sapo browser).
- Bỏ phụ thuộc `playwright`.
- AI factory: nhận api_key per-request thay vì khởi tạo ở app startup.

---

## 2. Schema file output (36 cột — bắt buộc theo Sapo)

| # | Cột | Default / Source |
|---|---|---|
| 1 | Đường dẫn/Alias | AI sinh (slug không dấu) |
| 2 | Tên sản phẩm* | AI sinh title |
| 3 | Mô tả sản phẩm | AI sinh HTML (h4 + table thông số + ul ưu điểm) |
| 4 | Nhãn hiệu | AI sinh brand |
| 5 | Loại sản phẩm | AI sinh product_type |
| 6 | Nhóm ngành thuế | (trống) |
| 7 | Tags | AI sinh tags |
| 8 | Yêu cầu vận chuyển | `Có` |
| 9 | Hiển thị* | `Có` |
| 10-15 | Thuộc tính 1/2/3 + giá trị | (trống — SP đơn) |
| 16 | Áp dụng thuế | `Có` |
| 17 | Mã SKU | AI sinh / fallback alias |
| 18 | Barcode | (trống) |
| 19 | Đơn vị tính | `Cái` |
| 20 | Ảnh đại diện | URL ảnh thứ 1 từ nguồn |
| 21 | Chú thích ảnh | AI sinh caption[0] |
| 22 | Thẻ tiêu đề SEO | AI sinh |
| 23 | Thẻ mô tả SEO | AI sinh |
| 24 | Mô tả ngắn | AI sinh HTML 2-4 đoạn |
| 25 | Quản lý kho | `Không` |
| 26-27 | Lô / HSD | (trống) |
| 28-29 | Khối lượng / đơn vị | (trống) / `kg` |
| 30 | Ảnh phiên bản | (trống) |
| 31 | Cho phép tiếp tục mua khi hết hàng | `Có` |
| 32-34 | Giá / Giá so sánh / Giá vốn | `0` (user tự điền sau) |
| 35 | Tồn kho | (trống) |
| 36 | Id phiên bản | (trống) |

**Multi-row per product**: nếu có >1 ảnh → tạo dòng phụ chỉ có `Alias + Ảnh đại diện + Chú thích`.

---

## 3. Style content (Gemini bắt chước file export OKS)

Đã encode hard-coded trong `_STYLE_GUIDE` của `adapters/ai/gemini_writer.py`:

- **Title**: `<Loại SP> <Brand> <Series> (<MNR>)`, viết hoa từng chữ.
- **Short desc**: 2-4 `<p>`, tên SP in đậm, có CTA "Liên hệ OKS".
- **Long desc HTML**:
  - `<h4>1. Tổng quan ...</h4>` + paragraph
  - `<h4>2. Thông số kỹ thuật chi tiết</h4>` + `<table border="1">` 2 cột (label/value)
  - `<h4>3. Ưu điểm</h4>` + `<ul><li><strong>Tên:</strong> mô tả</li></ul>`
  - `<h4>4. Ứng dụng</h4>` + paragraph
- **SEO**: title 50-70 ký tự, desc ~160 ký tự.
- **Quy tắc**: không bịa thông số, thiếu thì ghi "Liên hệ", không emoji, không markdown.

---

## 4. Phase đã hoàn thành

- [x] **Phase 0**: env + requirements (bỏ `playwright`).
- [x] **Phase 1**: Domain entities + Ports (đã refactor: `ICMSPublisher` → `IImportTemplateWriter`).
- [x] **Phase 2**: `ExcelAutoPostInputReader` — đọc cột A/B.
- [x] **Phase 3**: `RequestsScraper` — requests + readability.
- [x] **Phase 4**: `DuckDuckGoSearcher` — gói `ddgs`.
- [x] **Phase 5**: `GeminiWriter` — google-genai 2.5 Pro + style guide OKS.
- [x] **Phase 6**: **`SapoImportWriter`** — ghi 36 cột Sapo template (THAY cho SapoBrowserPublisher cũ).
- [x] **Phase 7**: `AutoPostUseCase` — orchestration + ai_factory(api_key).
- [x] **Phase 8**: Wire vào Flask — không cần env cho Auto Post.
- [x] **Phase 9**: UI `tab_autopost` — input API key + upload + download.

## 5. Phase còn lại

- [ ] **Phase 10 — Test end-to-end thực tế**:
  1. Chạy `python app_web.py`, mở `http://127.0.0.1:5000/tab_autopost`.
  2. Paste Gemini API Key (lấy ở https://aistudio.google.com/apikey).
  3. Tạo file Excel test 2-3 dòng:
     | Tên sản phẩm | URL nguồn |
     |---|---|
     | Vòng bi 6205 NSK | https://nsk-shop.com/... |
     | Động cơ Servo MSK060C | https://oks.com.vn/... |
  4. Bấm Chạy, đợi ~30-60s/SP.
  5. Tải file `Sapo_import_products.xlsx`, mở kiểm tra:
     - 36 cột header đúng tên
     - Mô tả HTML hợp lệ, có table thông số
     - Ảnh URL absolute, mở được
  6. Vào admin Sapo: Sản phẩm → Nhập file → upload file → verify SP được tạo.
  7. Kiểm tra giá đang `0` → vào từng SP set giá.

- [ ] **Phase 11 — Hardening (optional)**:
  - Retry Gemini khi rate limit (HTTP 429) với exponential backoff.
  - Streaming progress qua SSE thay vì block tới khi xong cả file.
  - Cho user upload file template Sapo riêng (nếu Sapo đổi schema).
  - Cache search results để tránh trùng query khi chạy lại.

---

## 6. Cấu hình (chỉ optional)

File `.env`:
```env
# Optional - đổi model Gemini
GEMINI_MODEL=gemini-2.5-pro
```

Tất cả các biến `SAPO_*`, `GEMINI_API_KEY`, `GOOGLE_CSE_*` cũ đã bị xóa.

---

## 7. Cách dùng (end-user)

1. `pip install -r requirements.txt`
2. `python app_web.py` → mở `http://127.0.0.1:5000/tab_autopost`
3. Paste Gemini API Key (lưu tạm trong sessionStorage của tab trình duyệt).
4. Tạo file Excel input:
   - Hàng 1: tiêu đề (vd `Tên sản phẩm | URL`)
   - Hàng 2+: dữ liệu
5. Upload → bấm Chạy → đợi → Tải file kết quả.
6. Mở file, **review nội dung** (đặc biệt cột Giá đang là 0).
7. Vào admin Sapo → **Sản phẩm → Danh sách → Nhập file** → chọn loại "Excel mẫu của Sapo" → upload.

---

## 8. Rủi ro & xử lý

| Rủi ro | Giảm thiểu |
|---|---|
| Gemini rate limit | Use case có `time.sleep(1)` giữa các SP. Có thể tăng nếu 429. |
| URL nguồn chặn bot | `RequestsScraper` có User-Agent giả Chrome. Nếu vẫn chặn → bỏ qua dòng đó. |
| AI bịa thông số | `_STYLE_GUIDE` cấm bịa; thiếu thì ghi "Liên hệ". Người dùng review file trước import. |
| URL ảnh không truy cập được khi Sapo crawl | Đã collect ảnh từ tag `<img>` của nguồn — thường là CDN public. Nếu fail, Sapo bỏ qua ảnh đó (SP vẫn tạo). |
| User paste sai API key | `GeminiWriter` raise lỗi → use case trả `status=failed` cho từng SP, UI hiện đỏ. |
| File output quá lớn | `MAX_CONTENT_LENGTH = 80 MB`, ~vài trăm SP vẫn OK. |

---

## 9. Smoke test checklist

- [x] `python -c "from web import create_app; create_app()"` không lỗi import.
- [x] `SapoImportWriter` test: 36 cột header, multi-row ảnh đúng vị trí.
- [x] `slugify_vn` test: bỏ dấu Việt, dấu gạch.
- [ ] End-to-end: chạy thật với 1 SP, mở file output trong Excel.
- [ ] Import file output vào admin Sapo sandbox.

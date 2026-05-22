# Clean Architecture

Cấu trúc thư mục theo Clean Architecture (dependency rule: phụ thuộc vào trong).

```
script/
├── domain/                 # Entity – không phụ thuộc gì
│   ├── __init__.py
│   └── entities.py        # MergeItem, MergeResult
│
├── ports/                  # Interface (input/output)
│   ├── __init__.py
│   ├── po_reader.py       # IPOReader
│   └── bang_ke_repository.py  # IBangKeRepository
│
├── use_cases/              # Application business rules
│   ├── __init__.py
│   └── merge_po_use_case.py   # MergePoUseCase(po_reader, bang_ke_repo)
│
├── adapters/               # Implementation của ports
│   ├── __init__.py
│   └── excel/
│       ├── __init__.py
│       ├── utils.py           # cell_str, to_num, parse_thuong_hieu
│       ├── po_reader.py       # ExcelPOReader
│       └── bang_ke_repository.py  # ExcelBangKeRepository
│
├── web/                    # Framework & UI (Flask)
│   ├── __init__.py         # create_app(), wire use case + blueprints
│   ├── config.py
│   ├── routes/
│   └── templates/
│
├── merge_po_to_bang_ke.py  # CLI + facade (gọi use case, trả dict cũ)
├── merge_po_gui.py         # Desktop GUI (gọi merge_into_bang_ke)
└── app_web.py              # Entry web
```

**Luồng:**
- **Web:** Request → Blueprint merge_po → `current_app.merge_po_use_case.execute(...)` → MergeResult → JSON.
- **CLI/GUI:** `merge_into_bang_ke(...)` → tạo UseCase + Adapters → `execute()` → in/trả dict.

**Thêm chức năng mới:** Thêm port trong `ports/`, implement trong `adapters/`, use case gọi port; web/CLI gọi use case.

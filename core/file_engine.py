"""Safe text extraction for ULTRON File Analyst. Uploaded code is never executed."""

from io import BytesIO, StringIO
from pathlib import Path
import csv
import json

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_EXTRACTED_CHARS = 10000
TEXT_EXTENSIONS = {
    ".txt", ".md", ".py", ".html", ".htm", ".css", ".js", ".ts",
    ".jsx", ".tsx", ".json", ".xml", ".yaml", ".yml", ".toml",
    ".ini", ".sql", ".sh", ".bat", ".ps1", ".c", ".cpp", ".h",
    ".java", ".cs", ".go", ".rs"
}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | {".pdf", ".docx", ".xlsx", ".csv"}


def _decode_text(data: bytes) -> str:
    """Decode common Windows and Unicode text encodings safely."""
    for encoding in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _extract_pdf(data: bytes):
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError(
            "PDF support is not installed. Run: .venv\\Scripts\\python.exe -m pip install pypdf"
        ) from exc
    reader = PdfReader(BytesIO(data))
    chunks = []
    for number, page in enumerate(reader.pages, 1):
        page_text = (page.extract_text() or "").strip()
        chunks.append(f"[Page {number}]\n{page_text or '[No selectable text on this page]'}")
    return "\n\n".join(chunks), {"pages": len(reader.pages)}


def _extract_docx(data: bytes):
    try:
        from docx import Document
    except ImportError as exc:
        raise ValueError(
            "DOCX support is not installed. Run: .venv\\Scripts\\python.exe -m pip install python-docx"
        ) from exc
    document = Document(BytesIO(data))
    chunks = []
    for paragraph in document.paragraphs:
        value = paragraph.text.strip()
        if value:
            style = getattr(paragraph.style, "name", "")
            if style and "heading" in style.lower():
                chunks.append(f"\n[{style}] {value}")
            else:
                chunks.append(value)
    for table_no, table in enumerate(document.tables, 1):
        chunks.append(f"[Table {table_no}: {len(table.rows)} rows, {len(table.columns)} columns]")
        for row in table.rows:
            chunks.append(" | ".join(cell.text.replace("\n", " / ").strip() for cell in row.cells))
    return "\n".join(chunks), {"paragraphs": len(document.paragraphs), "tables": len(document.tables)}


def _extract_xlsx(data: bytes):
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise ValueError(
            "XLSX support is not installed. Run: .venv\\Scripts\\python.exe -m pip install openpyxl"
        ) from exc

    # Read cached results and formulas separately so the analyst can inspect
    # both displayed values and the calculations behind them.
    values_book = load_workbook(BytesIO(data), read_only=True, data_only=True)
    formulas_book = load_workbook(BytesIO(data), read_only=True, data_only=False)
    chunks = []
    sheet_details = []
    try:
        for value_sheet in values_book.worksheets:
            formula_sheet = formulas_book[value_sheet.title]
            chunks.append(f"[Worksheet: {value_sheet.title}]")
            row_count = 0
            value_rows = value_sheet.iter_rows(values_only=True)
            formula_rows = formula_sheet.iter_rows(values_only=True)
            for value_row, formula_row in zip(value_rows, formula_rows):
                values = []
                for value, formula in zip(value_row, formula_row):
                    if value is None and formula is None:
                        values.append("")
                    elif isinstance(formula, str) and formula.startswith("="):
                        if value is None:
                            values.append(f"{formula} [formula; cached result unavailable]")
                        else:
                            values.append(f"{value} [formula: {formula}]")
                    else:
                        values.append(str(value if value is not None else formula))
                if any(value.strip() for value in values):
                    chunks.append(" | ".join(values))
                    row_count += 1
            sheet_details.append({"name": value_sheet.title, "non_empty_rows": row_count})
    finally:
        values_book.close()
        formulas_book.close()
    return "\n".join(chunks), {"sheets": sheet_details}


def _extract_csv(data: bytes):
    decoded = _decode_text(data)
    try:
        dialect = csv.Sniffer().sniff(decoded[:4096], delimiters=",;\\t|")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(StringIO(decoded), dialect))
    content = "\n".join(" | ".join(cell.strip() for cell in row) for row in rows)
    return content, {"rows": len(rows), "columns": max((len(row) for row in rows), default=0)}


def extract_uploaded_file(filename: str, data: bytes) -> dict:
    safe_name = Path(filename or "uploaded_file").name
    suffix = Path(safe_name).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type: {suffix or 'no extension'}. Supported: PDF, DOCX, XLSX, CSV, TXT, MD, JSON and common code/text files."
        )
    if not data:
        raise ValueError("The uploaded file is empty.")
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("File is larger than the 5 MB upload limit.")

    details = {}
    if suffix == ".pdf":
        content, details = _extract_pdf(data)
    elif suffix == ".docx":
        content, details = _extract_docx(data)
    elif suffix == ".xlsx":
        content, details = _extract_xlsx(data)
    elif suffix == ".csv":
        content, details = _extract_csv(data)
    else:
        content = _decode_text(data)
        if suffix == ".json":
            try:
                content = json.dumps(json.loads(content), ensure_ascii=False, indent=2)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON file: {exc}") from exc
        details = {"lines": len(content.splitlines())}

    if not content.strip():
        raise ValueError(
            "No extractable text was found. This file may contain only images or scanned pages. OCR is not enabled in this version."
        )

    original_characters = len(content)
    truncated = original_characters > MAX_EXTRACTED_CHARS
    if truncated:
        content = content[:MAX_EXTRACTED_CHARS]
        content += "\n\n[The extracted content was shortened to fit the local AI context window. Ask about a specific section or upload a smaller file for deeper analysis.]"

    return {
        "filename": safe_name,
        "extension": suffix,
        "file_type": suffix.lstrip(".").upper(),
        "characters": len(content),
        "original_characters": original_characters,
        "content": content,
        "truncated": truncated,
        "details": details,
    }

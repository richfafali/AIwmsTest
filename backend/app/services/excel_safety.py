"""Limits for the case workbook path; edge proxy must also limit request bodies."""
import io
from zipfile import ZipFile, BadZipFile
from fastapi import HTTPException

MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_EXPANDED_BYTES = 50 * 1024 * 1024
MAX_ROWS = 10000
MAX_COLUMNS = 50


def validate_archive(content):
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(413)
    try:
        with ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()
            if len(entries) > 1000 or sum(entry.file_size for entry in entries) > MAX_EXPANDED_BYTES:
                raise HTTPException(413)
            if "[Content_Types].xml" not in archive.namelist():
                raise HTTPException(422)
            if any(entry.flag_bits & 1 for entry in entries):
                raise HTTPException(422)
    except BadZipFile:
        raise HTTPException(422) from None


def escape_formulas(workbook):
    for worksheet in workbook.worksheets:
        for row in worksheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.lstrip().startswith(("=", "+", "-", "@")):
                    cell.value = "'" + cell.value

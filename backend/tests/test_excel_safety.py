import io
import unittest
from zipfile import ZipFile
from fastapi import HTTPException
from openpyxl import Workbook, load_workbook
from app.services.excel_safety import validate_archive, escape_formulas, MAX_FILE_BYTES


class ExcelSafetyTests(unittest.TestCase):
    def test_invalid_oversized_and_wrong_archive_rejected(self):
        for content, status in ((b"invalid", 422), (b"a" * (MAX_FILE_BYTES + 1), 413)):
            with self.subTest(status=status), self.assertRaises(HTTPException) as caught:
                validate_archive(content)
            self.assertEqual(caught.exception.status_code, status)
        buffer = io.BytesIO()
        with ZipFile(buffer, "w") as archive:
            archive.writestr("not-a-workbook.txt", "synthetic")
        with self.assertRaises(HTTPException):
            validate_archive(buffer.getvalue())

    def test_formula_prefixes_are_literal_and_numbers_preserved(self):
        workbook = Workbook()
        values = ["=1+1", "+1", "-1", "@SUM(A1)", " \t=1+1", 42, -42, "ordinary"]
        workbook.active.append(values)
        escape_formulas(workbook)
        buffer = io.BytesIO()
        workbook.save(buffer)
        restored = load_workbook(io.BytesIO(buffer.getvalue()), data_only=False)
        cells = list(restored.active[1])
        self.assertTrue(all(cell.data_type == "s" and cell.value.startswith("'") for cell in cells[:5]))
        self.assertEqual([cell.value for cell in cells[5:]], [42, -42, "ordinary"])
        restored.close()

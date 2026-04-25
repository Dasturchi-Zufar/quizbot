"""
Excel parser — standart formatni o'qiydi
Ustunlar: # | Bo'lim | Savol | A | B | C | D | To'g'ri(A/B/C/D) | Tushuntirish
Bir nechta sheet qo'llab-quvvatlanadi
"""

import openpyxl
from typing import Optional


def parse_excel(filepath: str) -> list[dict]:
    """
    Returns list of:
    {
        "topic": str,
        "q": str,
        "opts": [A, B, C, D],
        "ans": int (0-3),
        "exp": str
    }
    """
    wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
    all_questions = []

    for sheet in wb.worksheets:
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            continue

        # Find header row (first non-empty row)
        start_row = 0
        for i, row in enumerate(rows):
            non_empty = [c for c in row if c is not None]
            if len(non_empty) >= 4:
                # Check if this looks like a header
                first = str(row[0] or "").strip().lower()
                if first in ("#", "№", "n", "num", "raqam", "1") or first.isdigit():
                    if first.isdigit():
                        start_row = i  # data starts here
                    else:
                        start_row = i + 1  # skip header
                    break
                start_row = i + 1
                break

        for row in rows[start_row:]:
            q = _parse_row(row)
            if q:
                all_questions.append(q)

    wb.close()
    return all_questions


def _parse_row(row) -> Optional[dict]:
    """Parse single row into question dict"""
    # Pad row to at least 9 columns
    cells = list(row) + [None] * 10
    cells = [str(c).strip() if c is not None else "" for c in cells[:9]]

    # Try to detect format
    # Format 1: # | topic | question | A | B | C | D | correct | explanation
    # Format 2: topic | question | A | B | C | D | correct | explanation

    # Find correct answer column (contains A/B/C/D single letter)
    correct_col = None
    for i in [7, 6, 8]:
        val = cells[i].upper().strip()
        if val in ("A", "B", "C", "D"):
            correct_col = i
            break

    if correct_col is None:
        return None

    # Based on correct_col, infer layout
    if correct_col == 7:
        # Standard: # | topic | q | A | B | C | D | correct | exp
        topic = cells[1] or "Mavzusiz"
        q_text = cells[2]
        opts = [cells[3], cells[4], cells[5], cells[6]]
        correct_letter = cells[7].upper()
        exp = cells[8]
    elif correct_col == 6:
        # No # col: topic | q | A | B | C | D | correct | exp
        topic = cells[0] or "Mavzusiz"
        q_text = cells[1]
        opts = [cells[2], cells[3], cells[4], cells[5]]
        correct_letter = cells[6].upper()
        exp = cells[7]
    else:
        return None

    # Validate
    if not q_text or len(q_text) < 3:
        return None
    if not all(opts[:4]):
        # At least 4 options needed
        filled = [o for o in opts if o]
        if len(filled) < 2:
            return None
        # Pad missing options
        while len(filled) < 4:
            filled.append("—")
        opts = filled

    ans_map = {"A": 0, "B": 1, "C": 2, "D": 3}
    ans_idx = ans_map.get(correct_letter)
    if ans_idx is None:
        return None

    return {
        "topic": topic.strip(),
        "q": q_text.strip(),
        "opts": [o.strip() for o in opts[:4]],
        "ans": ans_idx,
        "exp": exp.strip() if exp else ""
    }

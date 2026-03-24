# IMM5645 PDF Autofill (Python)

This project autofills `imm5645e_unlocked.pdf` from a JSON config file.

## Project Files

- `autofill_pdf.py`: maps config data to all 139 PDF fields and writes the filled PDF.
- `config.json`: editable input data for each run.
- `requirements.txt`: Python dependencies.
- `pdf_struct.txt`: extracted field structure reference.
- `system_prompt.txt`: original mapping/business rules reference.

## Run in a Virtual Environment (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python autofill_pdf.py --config config.json
```

Output:

- Filled PDF: `output/imm5645e_filled_test.pdf`

## Config Rules

- `form.application_type` must be one of: `Visitor`, `Worker`, `Student`, `Other`.
- `section_b_children` must contain exactly 4 items.
- `section_c_children` must contain exactly 7 items.
- Rows with **"Will accompany you to Canada? YES/NO"** must use:
  - `will_accompany_to_canada`: `true` or `false`
  - Applies to `spouse`, `mother`, `father`, and all children.
- Marital status is validated:
  - Applicant/Spouse: 8 allowed options.
  - Mother/Father/Child: 7 allowed options.

## Notes

- Checkbox on-state is read from the PDF field metadata (`/_States_`) to match the actual form values (e.g. `/1` vs `/Off`).
- If the output PDF is open in another app, writing may fail with `PermissionError`. Close the file and run again.

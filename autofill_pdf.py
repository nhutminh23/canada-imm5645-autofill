import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from pypdf import PdfReader, PdfWriter
from pypdf.generic import BooleanObject, NameObject


APPLICANT_SPOUSE_MSTATUS = {
    "Annulled marriage",
    "Common-law",
    "Divorced",
    "Legally separated",
    "Married-physically present",
    "Married-not physically present",
    "Single",
    "Widowed",
}

PARENT_CHILD_MSTATUS = {
    "Annulled marriage",
    "Common-law",
    "Divorced",
    "Legally separated",
    "Married",
    "Single",
    "Widowed",
}


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _validate_mstatus(value: str, allowed: Set[str], label: str) -> None:
    if value not in allowed:
        options = ", ".join(sorted(allowed))
        raise ValueError(f"{label} không hợp lệ: '{value}'. Allowed: {options}")


def _validate_children(children: List[Dict[str, Any]], expected_len: int, section_name: str) -> None:
    if len(children) != expected_len:
        raise ValueError(f"{section_name} cần đúng {expected_len} child, hiện tại: {len(children)}")


def _get_will_accompany_value(data: Dict[str, Any], label: str) -> bool:
    if "will_accompany_to_canada" in data:
        value = data["will_accompany_to_canada"]
    elif "answer_yes" in data:
        value = data["answer_yes"]
    else:
        raise ValueError(
            f"{label} thiếu field 'will_accompany_to_canada' (hoặc legacy 'answer_yes')."
        )

    if not isinstance(value, bool):
        raise ValueError(f"{label} phải là boolean true/false.")
    return value


def _build_fields_from_config(config: Dict[str, Any]) -> Tuple[Dict[str, Any], Set[str]]:
    form = config["form"]
    section_a = form["section_a"]
    section_b_children = form["section_b_children"]
    section_c_children = form["section_c_children"]
    signatures = form["signatures"]

    _validate_children(section_b_children, 4, "section_b_children")
    _validate_children(section_c_children, 7, "section_c_children")

    applicant = section_a["applicant"]
    spouse = section_a["spouse"]
    mother = section_a["mother"]
    father = section_a["father"]

    _validate_mstatus(applicant["marital_status"], APPLICANT_SPOUSE_MSTATUS, "Applicant marital_status")
    _validate_mstatus(spouse["marital_status"], APPLICANT_SPOUSE_MSTATUS, "Spouse marital_status")
    _validate_mstatus(mother["marital_status"], PARENT_CHILD_MSTATUS, "Mother marital_status")
    _validate_mstatus(father["marital_status"], PARENT_CHILD_MSTATUS, "Father marital_status")

    for idx, child in enumerate(section_b_children):
        _validate_mstatus(child["marital_status"], PARENT_CHILD_MSTATUS, f"Section B child {idx + 1} marital_status")
    for idx, child in enumerate(section_c_children):
        _validate_mstatus(child["marital_status"], PARENT_CHILD_MSTATUS, f"Section C child {idx + 1} marital_status")

    checkbox_fields: Set[str] = set()
    values: Dict[str, Any] = {}

    # Application type (Visitor / Worker / Student / Other)
    app_type = str(form["application_type"]).strip().lower()
    app_type_map = {
        "visitor": "IMM_5645[0].page1[0].Subform1[0].Visitor[0]",
        "worker": "IMM_5645[0].page1[0].Subform1[0].Worker[0]",
        "student": "IMM_5645[0].page1[0].Subform1[0].Student[0]",
        "other": "IMM_5645[0].page1[0].Subform1[0].Other[0]",
    }
    if app_type not in app_type_map:
        raise ValueError("form.application_type phải là một trong: Visitor, Worker, Student, Other")

    for _, key in app_type_map.items():
        values[key] = False
        checkbox_fields.add(key)
    values[app_type_map[app_type]] = True

    # Section A - Applicant
    values["IMM_5645[0].page1[0].SectionA[0].Applicant[0].AppName[0]"] = applicant["name"]
    values["IMM_5645[0].page1[0].SectionA[0].Applicant[0].AppDOB[0]"] = applicant["dob"]
    values["IMM_5645[0].page1[0].SectionA[0].Applicant[0].AppCOB[0]"] = applicant["cob"]
    values["IMM_5645[0].page1[0].SectionA[0].Applicant[0].AppAddress[0]"] = applicant["address"]
    values["IMM_5645[0].page1[0].SectionA[0].Applicant[0].AppOccupation[0]"] = applicant["occupation"]
    values["IMM_5645[0].page1[0].SectionA[0].Applicant[0].ChildMStatus[0]"] = applicant["marital_status"]

    # Section A - Spouse
    values["IMM_5645[0].page1[0].SectionA[0].Spouse[0].SpouseName[0]"] = spouse["name"]
    values["IMM_5645[0].page1[0].SectionA[0].Spouse[0].SpouseDOB[0]"] = spouse["dob"]
    values["IMM_5645[0].page1[0].SectionA[0].Spouse[0].SpouseCOB[0]"] = spouse["cob"]
    values["IMM_5645[0].page1[0].SectionA[0].Spouse[0].SpouseAddress[0]"] = spouse["address"]
    values["IMM_5645[0].page1[0].SectionA[0].Spouse[0].SpouseOccupation[0]"] = spouse["occupation"]
    values["IMM_5645[0].page1[0].SectionA[0].Spouse[0].ChildMStatus[0]"] = spouse["marital_status"]
    spouse_accompany = _get_will_accompany_value(spouse, "section_a.spouse")
    values["IMM_5645[0].page1[0].SectionA[0].Spouse[0].SpouseYes[0]"] = spouse_accompany
    values["IMM_5645[0].page1[0].SectionA[0].Spouse[0].SpouseNo[0]"] = not spouse_accompany
    checkbox_fields.update(
        {
            "IMM_5645[0].page1[0].SectionA[0].Spouse[0].SpouseYes[0]",
            "IMM_5645[0].page1[0].SectionA[0].Spouse[0].SpouseNo[0]",
        }
    )

    # Section A - Mother
    values["IMM_5645[0].page1[0].SectionA[0].Mother[0].MotherName[0]"] = mother["name"]
    values["IMM_5645[0].page1[0].SectionA[0].Mother[0].MotherDOB[0]"] = mother["dob"]
    values["IMM_5645[0].page1[0].SectionA[0].Mother[0].MotherCOB[0]"] = mother["cob"]
    values["IMM_5645[0].page1[0].SectionA[0].Mother[0].MotherAddress[0]"] = mother["address"]
    values["IMM_5645[0].page1[0].SectionA[0].Mother[0].MotherOccupation[0]"] = mother["occupation"]
    values["IMM_5645[0].page1[0].SectionA[0].Mother[0].ChildMStatus[0]"] = mother["marital_status"]
    mother_accompany = _get_will_accompany_value(mother, "section_a.mother")
    values["IMM_5645[0].page1[0].SectionA[0].Mother[0].MotherYes[0]"] = mother_accompany
    values["IMM_5645[0].page1[0].SectionA[0].Mother[0].MotherNo[0]"] = not mother_accompany
    checkbox_fields.update(
        {
            "IMM_5645[0].page1[0].SectionA[0].Mother[0].MotherYes[0]",
            "IMM_5645[0].page1[0].SectionA[0].Mother[0].MotherNo[0]",
        }
    )

    # Section A - Father
    values["IMM_5645[0].page1[0].SectionA[0].Father[0].FatherName[0]"] = father["name"]
    values["IMM_5645[0].page1[0].SectionA[0].Father[0].FatherDOB[0]"] = father["dob"]
    values["IMM_5645[0].page1[0].SectionA[0].Father[0].FatherCOB[0]"] = father["cob"]
    values["IMM_5645[0].page1[0].SectionA[0].Father[0].FatherAddress[0]"] = father["address"]
    values["IMM_5645[0].page1[0].SectionA[0].Father[0].FatherOccupation[0]"] = father["occupation"]
    values["IMM_5645[0].page1[0].SectionA[0].Father[0].ChildMStatus[0]"] = father["marital_status"]
    father_accompany = _get_will_accompany_value(father, "section_a.father")
    values["IMM_5645[0].page1[0].SectionA[0].Father[0].FatherYes[0]"] = father_accompany
    values["IMM_5645[0].page1[0].SectionA[0].Father[0].FatherNo[0]"] = not father_accompany
    checkbox_fields.update(
        {
            "IMM_5645[0].page1[0].SectionA[0].Father[0].FatherYes[0]",
            "IMM_5645[0].page1[0].SectionA[0].Father[0].FatherNo[0]",
        }
    )

    values["IMM_5645[0].page1[0].SectionA[0].#subform[5].SectionAsignature[0]"] = signatures["section_a_signature"]
    values["IMM_5645[0].page1[0].SectionA[0].#subform[5].SectionAdate[0]"] = signatures["section_a_date"]

    # Section B - exactly 4 children
    for i, child in enumerate(section_b_children):
        base = f"IMM_5645[0].page1[0].SectionB[0].Child[{i}]"
        values[f"{base}.ChildName[0]"] = child["name"]
        values[f"{base}.ChildMStatus[0]"] = child["marital_status"]
        values[f"{base}.ChildRelationship[0]"] = child["relationship"]
        values[f"{base}.ChildDOB[0]"] = child["dob"]
        values[f"{base}.ChildCOB[0]"] = child["cob"]
        values[f"{base}.ChildAddress[0]"] = child["address"]
        values[f"{base}.ChildOccupation[0]"] = child["occupation"]
        child_accompany = _get_will_accompany_value(child, f"section_b_children[{i}]")
        values[f"{base}.ChildYes[0]"] = child_accompany
        values[f"{base}.ChildNo[0]"] = not child_accompany
        checkbox_fields.update({f"{base}.ChildYes[0]", f"{base}.ChildNo[0]"})

    values["IMM_5645[0].page1[0].SectionB[0].#subform[5].#subform[6].SectionBsignature[0]"] = signatures[
        "section_b_signature"
    ]
    values["IMM_5645[0].page1[0].SectionB[0].#subform[5].#subform[6].SectionBdate[0]"] = signatures["section_b_date"]

    # Section C - exactly 7 children
    for i, child in enumerate(section_c_children):
        base = f"IMM_5645[0].page1[0].SectionC[0].Child[{i}]"
        values[f"{base}.ChildName[0]"] = child["name"]
        values[f"{base}.ChildMStatus[0]"] = child["marital_status"]
        values[f"{base}.ChildRelationship[0]"] = child["relationship"]
        values[f"{base}.ChildDOB[0]"] = child["dob"]
        values[f"{base}.ChildCOB[0]"] = child["cob"]
        values[f"{base}.ChildAddress[0]"] = child["address"]
        values[f"{base}.ChildOccupation[0]"] = child["occupation"]
        child_accompany = _get_will_accompany_value(child, f"section_c_children[{i}]")
        values[f"{base}.ChildYes[0]"] = child_accompany
        values[f"{base}.ChildNo[0]"] = not child_accompany
        checkbox_fields.update({f"{base}.ChildYes[0]", f"{base}.ChildNo[0]"})

    values["IMM_5645[0].page1[0].SectionC[0].#subform[8].SectionCsignature[0]"] = signatures["section_c_signature"]
    values["IMM_5645[0].page1[0].SectionC[0].#subform[8].SectionCdate[0]"] = signatures["section_c_date"]

    return values, checkbox_fields


def _extract_checkbox_on_values(reader: PdfReader) -> Dict[str, NameObject]:
    on_values: Dict[str, NameObject] = {}
    fields = reader.get_fields() or {}
    for full_name, meta in fields.items():
        if meta.get("/FT") != "/Btn":
            continue
        states = meta.get("/_States_", [])
        on_state = next((state for state in states if str(state) != "/Off"), None)
        if on_state is not None:
            on_values[full_name] = NameObject(str(on_state))
    return on_values


def _prepare_pdf_values(
    flat_values: Dict[str, Any],
    checkbox_fields: Set[str],
    checkbox_on_values: Dict[str, NameObject],
) -> Dict[str, Any]:
    prepared: Dict[str, Any] = {}
    for key, value in flat_values.items():
        if key in checkbox_fields:
            if bool(value):
                prepared[key] = checkbox_on_values.get(key, NameObject("/1"))
            else:
                prepared[key] = NameObject("/Off")
        else:
            prepared[key] = "" if value is None else str(value)
    return prepared


def run(config_path: Path) -> None:
    config = _read_json(config_path)
    input_pdf = Path(config["input_pdf"])
    output_pdf = Path(config["output_pdf"])

    if not input_pdf.exists():
        raise FileNotFoundError(f"Không tìm thấy input_pdf: {input_pdf}")

    flat_values, checkbox_fields = _build_fields_from_config(config)

    reader = PdfReader(str(input_pdf))
    writer = PdfWriter()
    writer.clone_document_from_reader(reader)

    checkbox_on_values = _extract_checkbox_on_values(reader)
    prepared_values = _prepare_pdf_values(flat_values, checkbox_fields, checkbox_on_values)

    for page in writer.pages:
        writer.update_page_form_field_values(page, prepared_values, auto_regenerate=False)

    if "/AcroForm" in writer._root_object:
        writer._root_object["/AcroForm"][NameObject("/NeedAppearances")] = BooleanObject(True)

    _ensure_parent(output_pdf)
    with output_pdf.open("wb") as f:
        writer.write(f)

    print(f"Done. PDF output: {output_pdf}")
    print(f"Total mapped fields: {len(flat_values)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Autofill IMM5645 PDF từ file config JSON")
    parser.add_argument(
        "--config",
        default="config.json",
        help="Đường dẫn file config JSON (mặc định: config.json)",
    )
    args = parser.parse_args()

    run(Path(args.config))


if __name__ == "__main__":
    main()

"""Create synthetic preservation fixtures and run the actual native editor."""
import argparse
import json
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from resumeforge.pdf_native import native_edit
from resumeforge.provenance import bind_source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    before, after = args.output / "synthetic-before.pdf", args.output / "synthetic-after.pdf"
    writer = PdfWriter()
    for heading, statement in (
        ("Academic project", "Used CFD."), ("Education", "Synthetic coursework record.")
    ):
        page = writer.add_blank_page(400, 300)
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({
                NameObject("/F1"): DictionaryObject({
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Courier"),
                })
            })
        })
        stream = DecodedStreamObject()
        stream.set_data((
            f"BT /F1 12 Tf 1 0 0 1 30 240 Tm ({heading}) Tj ET\n"
            f"BT /F1 12 Tf 1 0 0 1 30 200 Tm ({statement}) Tj ET"
        ).encode())
        page.replace_contents(stream)
    writer.write(before)
    fact = {"id": "synthetic-fea", "scope": "Academic project", "claim": "Used FEA.",
            "status": "DOCUMENT_SUPPORTED", "source": "Synthetic demonstration record",
            "citation": bind_source("Academic project", "Used FEA.")}
    report = native_edit(before, after, "Used CFD.", fact)
    report["synthetic"] = True
    (args.output / "synthetic-pdf-report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

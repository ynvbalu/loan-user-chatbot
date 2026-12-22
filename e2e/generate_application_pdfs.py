"""Create fictional training PDFs for the W3.2.1 and W3.2.2 walkthroughs."""

import argparse
import shutil
import subprocess
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from pypdf import PdfReader, PdfWriter
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas


def write_application(path: Path, *, conflict: bool = False) -> None:
    pdf = Canvas(str(path), pagesize=letter, invariant=True)
    pdf.setTitle("Juniper Workshop | Synthetic application")
    pdf.setAuthor("Loan User Chatbot training")
    ink, grey, teal, pale = "#13324A", "#526579", "#006959", "#EAF5F1"

    def text(x, top, value, size=11, color=ink, bold=False):
        pdf.setFillColor(HexColor(color))
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.drawString(x, letter[1] - top, value)

    def box(x, top, width, height, color):
        pdf.setFillColor(HexColor(color))
        pdf.roundRect(x, letter[1] - top - height, width, height, 6, fill=1, stroke=0)

    def section(top, title, rows):
        text(44, top, title, 15, teal, True)
        for index, (label, value) in enumerate(rows):
            y = top + 17 + index * 36
            if index % 2 == 0:
                box(44, y, 524, 34, "#F1F5F8")
            text(55, y + 22, label, 11, grey)
            text(238, y + 22, value, 11, ink, True)

    def start_page(number, heading, intro):
        box(44, 35, 524, 33, pale)
        text(56, 56, "TRAINING ONLY    /    FICTIONAL DATA", 10, teal, True)
        text(470, 56, "FILE   JW-021", 10, teal, True)
        text(44, 117, heading, 25, ink, True)
        text(44, 144, "Juniper Workshop   /   Small business loan", 13, teal, True)
        text(44, 178, intro, 11, grey)
        box(44, 714, 524, 2, pale)
        text(44, 740, "Synthetic loan file for local validation. No real applicant or lending decision.", 10, grey)
        text(534, 740, f"{number} / 2", 10, ink, True)

    start_page(1, "Business loan application",
               "The fictional business requests financing for a new set of woodworking equipment.")
    section(224, "Request details", [
        ("Product", "Equipment loan"), ("Requested amount", "USD 48,000"),
        ("Proposed term", "36 months"), ("Illustrative annual rate", "6.5% fixed"),
        ("Application received", "7 December 2026"),
    ])
    section(471, "Documents received", [
        ("Application form", "7 December 2026"), ("Income summary", "7 December 2026"),
        ("Business profile", "7 December 2026"), ("Cash-flow summary", "9 December 2026"),
    ])
    text(44, 672, "The cash-flow summary appears on page 2.", 11, grey)
    pdf.showPage()

    start_page(2, "Cash-flow summary",
               "Figures below cover one month of fictional workshop activity. All amounts are in USD.")
    section(224, "Operating cash flow", [
        ("Reporting period", "November 2026"), ("Cash received", "18,400"),
        ("Cash paid", "13,250"), ("Net operating cash flow", "5,150"),
    ])
    record = [
        ("Business", "Juniper Workshop"), ("File reference", "JW-021"),
        ("Document received", "9 December 2026"),
    ]
    if conflict:
        record.append(("Requested amount", "USD 49,000"))
    section(426, "Document record", record)
    note = 615 if conflict else 598
    box(44, note, 524, 66, pale)
    text(58, note + 23, "Training note", 11, teal, True)
    text(58, note + 47, "Compare the requested amounts on both pages. This is a fictional discrepancy."
         if conflict else "This record is for testing file readability. It has no connection to a real loan.")
    pdf.showPage()
    pdf.save()


def write_request(path: Path, *, table: bool) -> None:
    """Give the specialist unfamiliar prose and table layouts without changing the extractor."""
    pdf = Canvas(str(path), pagesize=letter, invariant=True)
    pdf.setTitle("Fictional application | " + ("Term sheet" if table else "Request letter"))
    navy, accent = "#1C304F", "#136252" if table else "#924121"

    def line(top, value, font="Helvetica", size=12, x=50, color=navy):
        pdf.setFont(font, size)
        pdf.setFillColor(HexColor(color))
        pdf.drawString(x, letter[1] - top, value)

    def bar(top):
        pdf.setStrokeColor(HexColor(accent))
        pdf.line(50, letter[1] - top, 562, letter[1] - top)

    line(55, "FICTIONAL TRAINING FILE    /    " + ("TERM SHEET" if table else "CORRESPONDENCE"),
         "Helvetica-Bold", 10, color=accent)
    bar(72)
    if table:
        line(128, "Harbor Lane Couriers", "Helvetica-Bold", 26)
        line(163, "Fleet replacement proposal", "Helvetica", 15, color=accent)
        rows = [
            ("Intake register code", "HC-803"),
            ("Logged by lending desk", "18 December 2026"),
            ("Facility sought", "Vehicle loan"),
            ("Use of proceeds", "Replace delivery vans"),
            ("Fleet invoice total", "CAD 92,000"),
            ("Portion to be borrowed", "CAD 64,000"),
            ("Time allowed to repay", "48 months"),
            ("Interest per annum", "7.25% fixed"),
        ]
        for i, (caption, value) in enumerate(rows):
            top = 220 + 49 * i
            if not i % 2:
                pdf.setFillColor(HexColor("#EDF5F3"))
                pdf.rect(50, letter[1] - top - 22, 512, 48, stroke=0, fill=1)
            line(top + 2, caption, x=66)
            line(top + 2, value, "Helvetica-Bold", x=334)
    else:
        line(132, "Cedar Mill Studio", "Times-Bold", 30)
        line(173, "Our financing request", "Times-Italic", 19, color=accent)
        paragraphs = [
            "Dear lending team,",
            "We would like an equipment loan to buy a new milling machine.",
            "The machine costs USD 75,000. We are seeking USD 50,000 from the bank.",
            "We plan to repay the borrowing over five years.",
            "We have not yet agreed on an interest rate.",
            "Your office received our application on 16 December 2026.",
            "Please keep this correspondence with file CM-204.",
            "Sincerely,",
            "Cedar Mill Studio",
        ]
        for top, paragraph in zip((235, 290, 316, 342, 368, 422, 448, 518, 544), paragraphs, strict=True):
            line(top, paragraph, "Times-Roman", 15)
    bar(710)
    line(735, "Training only. No real applicant or lending decision.", size=10, color=accent)
    line(735, "1 / 1", size=10, x=541)
    pdf.showPage()
    pdf.save()


def replace_second_page(original: Path, scanned: Path) -> None:
    # Render page 2 alone and rebuild it without the original text layer.
    with TemporaryDirectory() as tmp:
        image = Path(tmp) / "page"
        subprocess.run([
            "pdftoppm", "-f", "2", "-l", "2", "-singlefile", "-r", "135",
            "-png", str(original.resolve()), str(image),
        ], check=True)
        page = BytesIO()
        canvas = Canvas(page, pagesize=letter, invariant=True)
        canvas.drawImage(str(image.with_suffix(".png")), 0, 0, *letter)
        canvas.showPage()
        canvas.save()

    writer = PdfWriter()
    writer.add_page(PdfReader(original).pages[0])
    writer.add_page(PdfReader(page).pages[0])
    writer.add_metadata({"/Title": "Juniper Workshop | Image-only second page"})
    writer.write(scanned)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conflict", action="store_true", help="Also create an amount disagreement for W3.2.2")
    parser.add_argument("--formats", action="store_true", help="Also create a letter and a term sheet for W3.2.2")
    parser.add_argument("directory", type=Path, help="New output directory outside the checkout")
    args = parser.parse_args()
    if not shutil.which("pdftoppm"):
        parser.error("Poppler's pdftoppm must be on PATH.")
    if args.directory.exists():
        parser.error("Choose a new directory to avoid replacing existing files.")
    args.directory.mkdir(mode=0o700, parents=True)
    original = args.directory / "Training-Application.pdf"
    scanned = args.directory / "Training-Application-Scanned-Page.pdf"
    write_application(original)
    replace_second_page(original, scanned)

    first, second = (p.extract_text() for p in PdfReader(original).pages)
    copy, image = PdfReader(scanned).pages
    if ("Juniper Workshop" not in first or "5,150" not in second or copy.extract_text() != first
            or image.extract_text().strip() or not image.images):
        raise RuntimeError("Expected matching first pages and only the second copy to have an image-only page 2.")
    print(f"{scanned.name}  ->  expect replacement on page 2")
    print(f"{original.name}  ->  expect both pages to pass")
    if args.conflict:
        disputed = args.directory / "Training-Application-Conflicting-Amounts.pdf"
        write_application(disputed, conflict=True)
        pages = PdfReader(disputed).pages
        if pages[0].extract_text() != first or "USD 49,000" not in pages[1].extract_text():
            raise RuntimeError("Expected two different supported amounts.")
        print(f"{disputed.name}  ->  validate, then expect a conflict on pages 1 and 2")
    if args.formats:
        for title, table, expected in (("Request-Letter", False, ("75,000", "50,000", "five years")),
                                       ("Term-Sheet", True, ("92,000", "64,000", "48 months"))):
            path = args.directory / f"Training-{title}.pdf"
            write_request(path, table=table)
            text = PdfReader(path).pages[0].extract_text()
            if not all(token in text for token in expected):
                raise RuntimeError("Missing application text")
            print(f"{path.name}  ->  compare purchase price and loan amount")


if __name__ == "__main__":
    main()

"""Generate fictional business applications or a home loan pair for dated policy checks."""
import argparse
from pathlib import Path

from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas


def write_application(path: Path, complete: bool, *, home_date: str | None = None,
                      reference: str = "BN-1207", amount: str = "48,000") -> None:
    pdf = Canvas(str(path), pagesize=letter, invariant=True)
    product = "Home loan" if home_date else "Business loan"
    pdf.setTitle(f"{product} application | Training only")
    pdf.setAuthor("Loan User Chatbot training")
    navy, teal, muted = "#15314B", "#00685D", "#496075"

    def text(x, top, label, size=12, color=navy, bold=False):
        pdf.setFillColor(HexColor(color))
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        pdf.drawString(x, letter[1] - top, label)

    def band(top, height, color):
        pdf.setFillColor(HexColor(color))
        pdf.roundRect(44, letter[1] - top - height, 524, height, 6, fill=1, stroke=0)

    band(38, 32, "#E4F4EE")
    text(56, 59, "FICTIONAL TRAINING ONLY", 10, teal, True)
    text(44, 116, "Loan application", 26, navy, True)
    text(44, 145, "File reference HL-1201" if home_date else "File reference " + reference, 13, muted)
    text(44, 194, "Application details", 16, teal, True)
    terms = (("Product", product), ("Requested amount", "USD " + amount),
             ("Term", "36 months"), ("Annual rate", "6.5% fixed"),
             ("Application received", home_date or "7 December 2026"))
    for i, (label, value) in enumerate(terms):
        top = 212 + i * 39
        if not i % 2:
            band(top, 36, "#F2F6F9")
        text(56, top + 23, label, color=muted)
        text(277, top + 23, value, bold=True)
    text(44, 460, "Receipt log", 16, teal, True)
    entries = ["Application form received 7 December 2026", "Income summary received 7 December 2026",
               "Business profile received 7 December 2026"]
    if home_date:
        entries[2:] = ["Property summary received 7 December 2026", "Valuation received 9 December 2026"]
    elif complete:
        entries.append("Cash-flow summary received 9 December 2026")
    for i, entry in enumerate(entries):
        top = 478 + i * 39
        if not i % 2:
            band(top, 36, "#F2F6F9")
        text(56, top + 23, entry)
    pdf.setStrokeColor(HexColor("#D3DFE7"))
    pdf.line(44, 77, 568, 77)
    text(44, 740, "Training exercise   /   No customer data", 10, muted)
    text(509, 740, "Page 1 of 1", 10, muted)
    pdf.save()
    page, = PdfReader(path).pages
    content = " ".join(page.extract_text().split())
    if (not all(entry in content for entry in entries) or ("Cash-flow" in content) != (complete and not home_date)
            or not all(f"{label} {value}" in content for label, value in terms)):
        raise RuntimeError("Missing or unexpected application text")


def write_register(path: Path, *, corrected: bool) -> None:
    """Each page repeats the exact case reference and its page count."""
    pages = [["H-101 | 2026-12-11 | Approved | Half day | Correction"]] if corrected else [
        ["H-101 | 2026-12-11 | Approved | Full day | Correction"],
        ["H-102 | 2026-12-11 | Approved | Full day | Correction",
         "H-103 | 2026-12-12 | Approved | Full day | Document check"],
    ]
    write_record(path, pages, "hold register", "BN-1207")


def write_record(path: Path, pages: list[list[str]], kind: str, reference: str) -> None:
    pdf = Canvas(str(path), pagesize=letter, invariant=True)
    pdf.setTitle(f"Fictional training {kind}")
    pdf.setAuthor("Loan User Chatbot training")
    expected = []
    for page, entries in enumerate(pages, 1):
        heading = f"Training {kind} | {reference} | {page}/{len(pages)}"
        expected.append([heading, *entries])
        pdf.setFillColor(HexColor("#123848"))
        pdf.roundRect(36, 660, 540, 70, 8, fill=1, stroke=0)
        pdf.setFillColor(HexColor("#FFFFFF"))
        pdf.setFont("Helvetica-Bold", 16 if kind == "flag report" else 18)
        pdf.drawString(54, 689, heading)
        for i, entry in enumerate(entries):
            y = 590 - 65 * i
            pdf.setFillColor(HexColor("#E4F4EE"))
            pdf.roundRect(36, y, 540, 50, 6, fill=1, stroke=0)
            pdf.setFillColor(HexColor("#123848"))
            pdf.setFont("Helvetica", 13)
            pdf.drawString(54, y + 20, entry)
        pdf.showPage()
    pdf.save()
    if [page.extract_text().splitlines() for page in PdfReader(path).pages] != expected:
        raise RuntimeError("Missing or unexpected training evidence")


def write_referrals(output: Path) -> None:
    """Generate the three applications and five flag reports used for P01-P05."""
    elevated = [["Critical | No", "Open count | 1", "F-101 | Open"], ["F-101 | Open"]]
    cases = [
        ("BN-100", "100,000", {"Missing": [["Open count | 0"]],
                               "Standard": [["Critical | No", "Open count | 0"]], "Elevated": elevated}),
        ("BN-350", "350,001", {"Elevated": elevated}),
        ("BN-040", "40,000", {"Critical": [["Critical | Yes", "Open count | 0"]]}),
    ]
    for reference, amount, reports in cases:
        file = output / f"Training-{reference}-Application.pdf"
        write_application(file, True, reference=reference, amount=amount)
        print(file.name)
        for suffix, entries in reports.items():
            file = output / f"Training-{reference}-{suffix}.pdf"
            write_record(file, entries, "flag report", reference + " | 2026-12-13")
            print(file.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New directory outside the checkout")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--home", action="store_true", help="Vary the application date across the December boundary")
    options.add_argument("--holds", action="store_true", help="Include business hold and correction registers")
    options.add_argument("--flags", action="store_true", help="Include dated business flag reports")
    options.add_argument("--referrals", action="store_true", help="Generate P01-P05 applications and flag reports")
    args = parser.parse_args()
    output = args.directory
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    if args.referrals:
        write_referrals(output)
        raise SystemExit(0)
    dates = {"Dec01": "1 December 2026", "Nov30": "30 November 2026"}
    for suffix in (dates if args.home else ("Partial", "Complete")):
        kind = "Home" if args.home else "Business"
        file = output / f"Training-{kind}-{suffix}.pdf"
        write_application(file, suffix == "Complete" or args.home, home_date=dates.get(suffix))
        print(file.name)
    if args.flags:
        reports = {
            "Duplicate": [["Critical | No", "Open count | 1", "F-101 | Open"],
                          ["F-101 | Open", "F-102 | Closed | 2026-12-10"]],
            "Conflict": [["Critical | No", "Open count | 1", "F-101 | Open"],
                         ["F-101 | Closed | 2026-12-10"]],
            "Missing": [["Open count | 0"]],
            "Urgent": [["Critical | Yes"]],
            "Critical": [["Critical | Yes", "Open count | 0"]],
        }
        for suffix, pages in reports.items():
            file = output / f"Training-Flags-{suffix}.pdf"
            write_record(file, pages, "flag report", "BN-1207 | 2026-12-13")
            print(file.name)
    if args.holds:
        for suffix in ("Full", "Half"):
            file = output / f"Training-Holds-{suffix}.pdf"
            write_register(file, corrected=suffix == "Half")
            print(file.name)

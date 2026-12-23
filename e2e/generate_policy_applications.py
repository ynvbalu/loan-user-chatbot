"""Generate fictional business applications or a home loan pair for dated policy checks."""
import argparse
from pathlib import Path

from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas


def write_application(path: Path, complete: bool, *, home_date: str | None = None) -> None:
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
    text(44, 145, "File reference HL-1201" if home_date else "File reference BN-1207", 13, muted)
    text(44, 194, "Application details", 16, teal, True)
    terms = (("Product", product), ("Requested amount", "USD 48,000"),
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New directory outside the checkout")
    parser.add_argument("--home", action="store_true", help="Vary the application date across the December boundary")
    args = parser.parse_args()
    output = args.directory
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    dates = {"Dec01": "1 December 2026", "Nov30": "30 November 2026"}
    for suffix in (dates if args.home else ("Partial", "Complete")):
        kind = "Home" if args.home else "Business"
        file = output / f"Training-{kind}-{suffix}.pdf"
        write_application(file, suffix == "Complete" or args.home, home_date=dates.get(suffix))
        print(file.name)

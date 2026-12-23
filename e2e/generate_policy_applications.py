"""Generate two fictional, text-based business applications for W3.3.1."""
import argparse
from pathlib import Path

from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen.canvas import Canvas


def write_application(path: Path, complete: bool) -> None:
    pdf = Canvas(str(path), pagesize=letter, invariant=True)
    pdf.setTitle("Business loan application | Training only")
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
    text(44, 145, "File reference BN-1207", 13, muted)
    text(44, 194, "Application details", 16, teal, True)
    terms = (("Product", "Business loan"), ("Requested amount", "USD 48,000"),
             ("Term", "36 months"), ("Annual rate", "6.5% fixed"),
             ("Application received", "7 December 2026"))
    for i, (label, value) in enumerate(terms):
        top = 212 + i * 39
        if not i % 2:
            band(top, 36, "#F2F6F9")
        text(56, top + 23, label, color=muted)
        text(277, top + 23, value, bold=True)
    text(44, 460, "Receipt log", 16, teal, True)
    entries = ["Application form received 7 December 2026", "Income summary received 7 December 2026",
               "Business profile received 7 December 2026"]
    if complete:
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
    if (not all(entry in content for entry in entries) or ("Cash-flow" in content) != complete
            or not all(f"{label} {value}" in content for label, value in terms)):
        raise RuntimeError("Missing or unexpected application text")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New directory outside the checkout")
    output = parser.parse_args().directory
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    for suffix in ("Partial", "Complete"):
        file = output / f"Training-Business-{suffix}.pdf"
        write_application(file, suffix == "Complete")
        print(file.name)

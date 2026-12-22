"""Read one training PDF on stdin. Return bounded text only on explicit extraction."""

import json
import logging
import sys
from io import BytesIO

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 20
MAX_TEXT = 64 * 1024


def inspect_pdf(data: bytes, *, extract: bool = False) -> dict:
    from pypdf import PdfReader

    if (not data.startswith(b"%PDF-") or len(data) > MAX_BYTES
            or not data.rstrip().endswith(b"%%EOF")):
        return {"outcome": "invalid_pdf"}
    try:
        reader = PdfReader(BytesIO(data), strict=True)
        if reader.is_encrypted:
            return {"outcome": "encrypted"}
        pages = len(reader.pages)
        if not pages:
            return {"outcome": "invalid_pdf"}
        if pages > MAX_PAGES:
            return {"outcome": "too_many_pages"}
        unreadable = []
        texts = []
        length = 0
        for number, page in enumerate(reader.pages, 1):
            # A page number or punctuation alone is not usable application text.
            text = page.extract_text()
            if sum(char.isalpha() for char in text) < 3:
                unreadable.append(number)
            if extract:
                length += len(text.encode())
                if length > MAX_TEXT:
                    return {"outcome": "text_limit"}
                texts.append(text)
        if extract and not unreadable:
            return {"texts": texts}
        return {"outcome": "no_text" if unreadable else "valid",
                "pages": pages, "unreadable_pages": unreadable}
    except Exception:
        # Parsing errors may contain file bytes or metadata.
        return {"outcome": "invalid_pdf"}


if __name__ == "__main__":
    from pypdf import overwrite_configuration

    logging.disable(logging.CRITICAL)
    # Bound compressed content independently of the HTTP body limit.
    overwrite_configuration(
        stream_decoding_work_maximum_length=32 * 1024 * 1024,
        zlib_maximum_output_length=8 * 1024 * 1024,
        page_tree_maximum_entries=256,
    )
    print(json.dumps(inspect_pdf(sys.stdin.buffer.read(MAX_BYTES + 1), extract=sys.argv[1:] == ["--extract"])))

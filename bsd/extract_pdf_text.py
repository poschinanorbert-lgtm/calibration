"""Extract text from a source PDF, one page per form-feed-separated block, using pdfminer.six (MIT; not vendored: run it
with any Python that has pdfminer.six installed). Thin glue only. Usage: python extract_pdf_text.py in.pdf out.txt
Writes UTF-8, LF newlines, pages joined with \\f. Prints sha256 of the PDF and of the text."""
import sys, hashlib, importlib.metadata as md
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer


def pdf_to_pages(path):
    pages = []
    for layout in extract_pages(path):
        parts = [el.get_text() for el in layout if isinstance(el, LTTextContainer)]
        pages.append("".join(parts))
    return pages


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    pages = pdf_to_pages(src)
    text = "\f".join(pages)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    h = lambda b: hashlib.sha256(b).hexdigest()
    print("pdfminer.six", md.version("pdfminer.six"), "pages", len(pages))
    print("pdf_sha256", h(open(src, "rb").read()))
    print("txt_sha256", h(open(dst, "rb").read()))

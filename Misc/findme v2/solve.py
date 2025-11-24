#!/usr/bin/env python3
"""
Glacier CTF – Misc: findme v2

Simple helper script to extract images from a PDF.
It looks at each page's XObject resources, finds /Image
objects, and saves them to the 'extracted_images' folder.

Requirements:
    pip install PyPDF2
"""

from __future__ import annotations

import sys
from pathlib import Path

import PyPDF2


def extract_images(pdf_path: Path, output_dir: Path) -> None:
    """Extract image XObjects from a PDF into output_dir."""
    reader = PyPDF2.PdfReader(str(pdf_path))
    output_dir.mkdir(parents=True, exist_ok=True)

    image_count = 0

    for page_index, page in enumerate(reader.pages, start=1):
        resources = page.get("/Resources")
        if not resources:
            continue

        xobject = resources.get("/XObject")
        if not xobject:
            continue

        xobject = xobject.get_object()

        for name, obj in xobject.items():
            if obj.get("/Subtype") != "/Image":
                continue

            data = obj.get_data()

            if data.startswith(b"\x89PNG\r\n\x1a\n"):
                extension = "png"
            elif data.startswith(b"\xff\xd8"):
                extension = "jpg"
            else:
                extension = "bin"

            image_count += 1
            output_path = output_dir / f"page{page_index}_{image_count}.{extension}"

            with open(output_path, "wb") as output_file:
                output_file.write(data)

            print(f"[+] Saved {output_path}")

    if image_count == 0:
        print("[-] No images found in XObject resources.")
    else:
        print(f"[+] Done, extracted {image_count} image(s).")


def main() -> None:
    if len(sys.argv) < 2:
        pdf_path = Path("chall.pdf")
    else:
        pdf_path = Path(sys.argv[1])

    if not pdf_path.is_file():
        print(f"PDF not found: {pdf_path}")
        sys.exit(1)

    output_dir = Path("extracted_images")
    extract_images(pdf_path, output_dir)
    print("Check the 'extracted_images' directory for the flag image.")


if __name__ == "__main__":
    main()


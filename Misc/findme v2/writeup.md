# Write-up_GlacierCTF 2025 Misc findme v2

## Challenge overview

- Category: Misc
- Given file: `chall.pdf`
- Flag format: `gctf{...}`

We only get a 3‑page PDF full of lorem ipsum text. The task is to figure out where the flag is hidden inside this PDF.

---

## Step 1 – Basic checks on the PDF

Always start with the simple stuff:

```bash
file chall.pdf
```

This confirms it is a normal PDF file, nothing obviously weird like “PE executable” or similar.

At this point there are no visible hints or strange metadata, so we assume the interesting part is hidden deeper in the PDF structure.

---

## Step 2 – Understanding what might be hidden

PDFs are great for CTFs because they can contain a lot of things:

- Visible text and images
- Embedded fonts
- Embedded files or images that are not directly shown
- Compressed binary streams

So our main ideas are:

1. Check for hidden/embedded content (images or files).
2. Look at raw PDF text/streams to see if there is any secret message.

---

## Step 3 – A red herring in the font

When you inspect the PDF streams (for example with tools like `pdf-parser.py`, `pdftk`, or a custom PyPDF2 script), you can see:

- A custom font used on page 3 (e.g. `/F2`)
- A `/ToUnicode` map attached to that font
- A text section using that font with operators like `TJ`

If you decode that text using the ToUnicode map, you get a message that basically says:

- The PDF is “actually an EXE”
- You should rename it and run it

This is **intentional misdirection**:

- You should never just run random binaries from CTF challenges.
- In this challenge, the message is only there to waste your time and trick automated solvers.

So we treat this decoded text as a **red herring** and keep looking for genuine hidden content.

---

## Step 4 – Extracting hidden images / files

Since the text is a bait, a very common next step with PDFs is:

> “Maybe there is an embedded image or file that contains the flag.”

There are several ways to check this:

### Option A – Using PDF tools (easiest)

If you have `pdfimages` (from `poppler-utils`) installed:

```bash
pdfimages -all chall.pdf extracted
```

This dumps all images from the PDF into files like `extracted-000.png`, `extracted-001.png`, etc.

Opening the images, one of them is clearly named or shows the flag. In this challenge that image is effectively the `hidden.png` we have in the directory.

### Option B – Using Python (programmatic)

If you prefer a scriptable approach, you can use a small Python script that:

1. Opens the PDF.
2. Walks through each page’s `/XObject` resources.
3. Finds objects with `/Subtype /Image`.
4. Dumps their raw bytes to `png`/`jpg` files.

I put such a script in `solve.py` (see the next section).

Either way, once you extract the images from the PDF, you find a PNG file that clearly contains the flag text.

---

## Step 5 – Reading the flag

Open the extracted PNG (or `hidden.png` in this directory) with any image viewer. The flag is printed right there:

```text
gctf{WH4T_Y0U_D0NT_CH4NG3_Y0U_CH00S3}
```

---

## Automated solve script (`solve.py`)

For convenience, here is a small script you can use to extract images from the PDF automatically.

### Requirements

- Python 3
- `PyPDF2` library:

```bash
pip install PyPDF2
```

### Usage

```bash
python solve.py chall.pdf
```

This will:

- Create an `extracted_images/` folder.
- Dump every embedded image it finds there as `pageX_N.png` / `pageX_N.jpg`.
- You can then open the images and read the flag.

This pattern (looking for images or embedded files in PDFs) is very common in CTFs, so you can reuse the script for other challenges too.

import fitz
import os

pdf_path = r"C:\Users\1\Downloads"
# Find the file
import glob
files = glob.glob(os.path.join(pdf_path, "*.pdf"))
target = None
for f in files:
    try:
        doc = fitz.open(f)
        text = doc[0].get_text()
        if 'индей' in text.lower() or 'паспорт' in text.lower() or 'индюк' in text.lower():
            target = f
        doc.close()
    except:
        pass

if not target:
    # try by size or date
    for f in sorted(files, key=lambda x: os.path.getsize(x)):
        try:
            doc = fitz.open(f)
            if doc.page_count >= 8:
                target = f
            doc.close()
        except:
            pass

print("Target found:", len(target), "chars")

if target:
    doc = fitz.open(target)
    out_path = r"C:\Users\1\screen-capture\pdf_text.txt"
    with open(out_path, 'w', encoding='utf-8') as f:
        for i, page in enumerate(doc):
            text = page.get_text()
            f.write(f"=== Page {i+1} ===\n")
            f.write(text)
            f.write("\n\n")
    doc.close()
    print(f"Written to {out_path}")
else:
    print("Not found")

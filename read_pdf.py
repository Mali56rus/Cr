import fitz
import glob
import os
import sys

# Force UTF-8 output
sys.stdout.reconfigure(encoding='utf-8')

downloads = r"C:\Users\1\Downloads"
all_pdfs = glob.glob(os.path.join(downloads, "*.pdf"))

print(f"Total PDFs: {len(all_pdfs)}")

for pdf_file in all_pdfs:
    fname = os.path.basename(pdf_file)
    print(f"Reading: {fname[:60]}")
    try:
        doc = fitz.open(pdf_file)
        page_count = doc.page_count
        # Check first page for "индей" or "проект" keywords
        text_first = doc[0].get_text().lower()
        if 'индей' in text_first or 'паспорт' in text_first or 'индюк' in text_first or 'инвестиц' in text_first:
            print(f"\n>>> FOUND TARGET PDF: {page_count} pages <<<\n")
            for i, page in enumerate(doc):
                text = page.get_text()
                if text.strip():
                    print(f"=== Page {i+1} ===")
                    print(text)
                    print()
            doc.close()
            break
        doc.close()
    except Exception as e:
        print(f"Error: {e}")

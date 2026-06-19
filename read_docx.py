import glob
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

downloads = r"C:\Users\1\Downloads"
files = glob.glob(os.path.join(downloads, "*.docx"))
print(f"Found {len(files)} DOCX files")

for f in files:
    fname = os.path.basename(f)
    if 'меморандум' in fname.lower() or 'зш' in fname.lower() or 'тд' in fname.lower():
        print(f"Target: {fname[:60]}")
        
        from docx import Document
        doc = Document(f)
        
        out_path = r"C:\Users\1\screen-capture\docx_text.txt"
        with open(out_path, 'w', encoding='utf-8') as out:
            for i, para in enumerate(doc.paragraphs):
                if para.text.strip():
                    out.write(para.text + '\n')
            
            # Also extract tables
            for ti, table in enumerate(doc.tables):
                out.write(f'\n=== Таблица {ti+1} ===\n')
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    out.write(' | '.join(cells) + '\n')
        
        print(f"Written to {out_path}")
        break
else:
    print("No matching DOCX found")

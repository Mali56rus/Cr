import cv2
import numpy as np
import os

outdir = r'C:\Users\1\screen-capture'
img = cv2.imread(os.path.join(outdir, 'now.jpg'))
h, w = img.shape[:2]

# Detailed grid analysis (split into 8x4 grid = 32 cells)
cols, rows = 8, 4
cell_h, cell_w = h // rows, w // cols
print(f'Screen: {w}x{h}')
print(f'Grid: {cols}x{rows} cells, each {cell_w}x{cell_h}')
print()

for r in range(rows):
    for c in range(cols):
        y1, y2 = r * cell_h, (r + 1) * cell_h
        x1, x2 = c * cell_w, (c + 1) * cell_w
        cell = img[y1:y2, x1:x2]
        mean_bgr = cell.mean(axis=0).mean(axis=0)
        bright = cell.mean()
        hsv_cell = cv2.cvtColor(cell, cv2.COLOR_BGR2HSV)
        sat = hsv_cell[:,:,1].mean()
        edges = cv2.Canny(cell, 50, 150)
        edge_density = edges.sum() / (cell_h * cell_w)
        
        # Classify cell
        if edge_density < 5 and sat < 20:
            ctype = 'EMPTY/UI'
        elif edge_density > 30:
            ctype = 'DETAIL'
        elif sat > 50:
            ctype = 'COLORFUL'
        elif bright < 40:
            ctype = 'DARK'
        else:
            ctype = 'MIXED'
        
        pos = f'[{r},{c}]'
        print(f'{pos} B={bright:3.0f} S={sat:3.0f} E={edge_density:4.1f} -> {ctype}')

# Overall
print()
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
print(f'Overall saturation: {hsv[:,:,1].mean():.0f}')
print(f'Overall brightness: {img.mean():.0f}')

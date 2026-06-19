import cv2
import numpy as np
import os

outdir = r'C:\Users\1\screen-capture'
img = cv2.imread(os.path.join(outdir, 'fresh.jpg'))
h, w = img.shape[:2]
print(f'Image: {w}x{h}')

# Split into 4 quadrants
half_h, half_w = h // 2, w // 2
quads = [
    ('Top-Left', img[0:half_h, 0:half_w]),
    ('Top-Right', img[0:half_h, half_w:w]),
    ('Bottom-Left', img[half_h:h, 0:half_w]),
    ('Bottom-Right', img[half_h:h, half_w:w]),
]
for name, quad in quads:
    mean = quad.mean(axis=0).mean(axis=0)
    bright = quad.mean()
    print(f'{name}: brightness={bright:.0f}, BGR=({mean[0]:.0f},{mean[1]:.0f},{mean[2]:.0f})')

# Taskbar analysis (bottom 50px)
taskbar = img[h-50:h, :]
tb_mean = taskbar.mean()
print(f'Taskbar avg brightness: {tb_mean:.0f}')

# Saturation check (games are colorful)
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
saturation = hsv[:,:,1].mean()
print(f'Avg saturation: {saturation:.0f} (higher = more colorful)')
print(f'Min/Mean/Max pixel: {img.min():.0f}/{img.mean():.0f}/{img.max():.0f}')

# Count distinct colored regions (>10% sat)
high_sat = (hsv[:,:,1] > 25).sum() / (h * w) * 100
print(f'Pixels with notable saturation: {high_sat:.1f}%')

# Edge detection - games have many edges
edges = cv2.Canny(img, 50, 150)
edge_density = edges.sum() / (h * w)
print(f'Edge density: {edge_density:.1f} (higher = busier screen)')

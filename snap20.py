import cv2
import numpy as np
import mss
import time
import os

outdir = os.path.dirname(os.path.abspath(__file__))
with mss.MSS() as sct:
    for i in range(1, 11):
        img = sct.grab(sct.monitors[1])
        frame = np.array(img)
        frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
        cv2.imwrite(os.path.join(outdir, f"frame_{i:02d}.jpg"), frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        print(f"Frame {i}/10 at {time.strftime('%H:%M:%S')}")
        if i < 10:
            time.sleep(2)

print("Done - 20s capture complete")

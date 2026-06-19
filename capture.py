import cv2
import numpy as np
import mss
import time
import os

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "screen.jpg")
INTERVAL = 2  # seconds between captures

print(f"[capture] Saving to: {OUTPUT_FILE}")
print(f"[capture] Interval: {INTERVAL}s")
print("[capture] Press Ctrl+C to stop")

with mss.MSS() as sct:
    monitor = sct.monitors[1]  # primary monitor
    while True:
        try:
            img = sct.grab(monitor)
            frame = np.array(img)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

            # Resize to keep file manageable (max 1920 wide)
            h, w = frame.shape[:2]
            if w > 1920:
                scale = 1920 / w
                frame = cv2.resize(frame, (1920, int(h * scale)))

            cv2.imwrite(OUTPUT_FILE, frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            time.sleep(INTERVAL)
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[capture] Error: {e}")
            time.sleep(INTERVAL)

print("[capture] Stopped")

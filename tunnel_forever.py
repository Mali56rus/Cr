import subprocess
import time
import sys

print("Starting tunnel to serveo.net...", flush=True)
proc = subprocess.Popen(
    ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ServerAliveInterval=30", 
     "-R", "80:localhost:8080", "serveo.net"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True
)

url_found = False
while True:
    line = proc.stdout.readline()
    if line:
        print(line.strip(), flush=True)
        if "Forwarding HTTP traffic from" in line and not url_found:
            url = line.split("https://")[1].strip()
            with open(r"C:\Users\1\screen-capture\site_url.txt", "w") as f:
                f.write("https://" + url)
            print(f"SITE URL: https://{url}", flush=True)
            url_found = True
    if proc.poll() is not None:
        break

print("Tunnel closed", flush=True)

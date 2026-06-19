import subprocess
import time

# Start SSH tunnel to serveo.net
proc = subprocess.Popen(
    ["ssh", "-o", "StrictHostKeyChecking=no", "-R", "80:localhost:8080", "serveo.net"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True
)

# Read output for 8 seconds
start = time.time()
output = ""
while time.time() - start < 8:
    line = proc.stdout.readline()
    if line:
        output += line
        print(line, end="")
    else:
        time.sleep(0.5)

# Save output
with open(r"C:\Users\1\screen-capture\tunnel_url.txt", "w") as f:
    f.write(output)

print("\nURL saved to tunnel_url.txt")

import requests
import time
import webbrowser
import sys

print("Requesting GitHub authorization...")
r = requests.post("https://github.com/login/device/code",
    data={"client_id": "Iv1.a2f7a7c6e0a9c9f9", "scope": "repo,workflow"},
    headers={"Accept": "application/json"}, timeout=15)
d = r.json()

if "user_code" not in d:
    print(f"Error: {d}")
    sys.exit(1)

code = d["user_code"]
url = d["verification_uri"]

print(f"\n{'='*50}")
print(f"Open this URL: {url}")
print(f"Enter this code: {code}")
print(f"{'='*50}\n")

webbrowser.open(url)

interval = d.get("interval", 5)
device_code = d["device_code"]

for i in range(30):
    time.sleep(interval)
    tr = requests.post("https://github.com/login/oauth/access_token",
        data={
            "client_id": "Iv1.a2f7a7c6e0a9c9f9",
            "device_code": device_code,
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code"
        },
        headers={"Accept": "application/json"}, timeout=15)
    td = tr.json()
    
    if "access_token" in td:
        token = td["access_token"]
        print(f"Authorized! Token: {token[:15]}...")
        with open(r"C:\Users\1\screen-capture\gh_token.txt", "w") as f:
            f.write(token)
        sys.exit(0)
    
    if "error" in td:
        if td["error"] != "authorization_pending":
            print(f"Error: {td}")
            break
    
    print(f"Waiting for authorization... ({i+1})")

print("Timeout - did not receive authorization")

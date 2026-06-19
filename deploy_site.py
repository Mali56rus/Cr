import requests
import json

# Read HTML
with open(r"C:\Users\1\Desktop\index.html", encoding="utf-8") as f:
    html = f.read()

# Create anonymous GitHub Gist
r = requests.post("https://api.github.com/gists", json={
    "description": "CryptoSniper - trading signals landing page",
    "public": True,
    "files": {
        "index.html": {
            "content": html
        }
    }
}, timeout=15)

if r.status_code == 201:
    data = r.json()
    gist_url = data["html_url"]
    raw_url = data["files"]["index.html"]["raw_url"]
    
    # Save URLs
    with open(r"C:\Users\1\Desktop\site.txt", "w") as f:
        f.write(f"Gist: {gist_url}\nRaw: {raw_url}\n")
        f.write(f"\nLive site: https://gist.githack.com/{data['id']}/raw/index.html\n")
    
    print(f"Gist created: {gist_url}")
    print(f"Live site: https://gist.githack.com/{data['id']}/raw/index.html")
else:
    print(f"Error: {r.status_code} {r.text[:200]}")

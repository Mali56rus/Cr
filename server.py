import http.server
import socketserver
import os

os.chdir(r"C:\Users\1\Desktop")
PORT = 8080
Handler = http.server.SimpleHTTPRequestHandler

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"Site: http://localhost:{PORT}/CryptoSniper.html")
    httpd.serve_forever()

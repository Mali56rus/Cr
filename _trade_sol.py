import requests, time, hmac, hashlib, json, urllib3
urllib3.disable_warnings()
from config import BYBIT_API_KEY as key, BYBIT_API_SECRET as secret
ts=str(int(time.time()*1000)); rw="20000"
params={"category":"linear","symbol":"SOLUSDT","side":"Buy","orderType":"Market","qty":"0.1","positionIdx":1}
body=json.dumps(params)
sign=hmac.new(secret.encode(),(ts+key+rw+body).encode(),hashlib.sha256).hexdigest()
h={"X-BAPI-API-KEY":key,"X-BAPI-TIMESTAMP":ts,"X-BAPI-SIGN":sign,"X-BAPI-RECV-WINDOW":rw,"Content-Type":"application/json"}
r=requests.post("https://api.bybit.com/v5/order/create",headers=h,data=body,timeout=15,verify=False)
print("Status:", r.status_code)
print("Text:", r.text[:300])

import requests
import json
import os
import time
from datetime import datetime

WALLET = "TLS2o7ZduKJwSJ4f11jYmheaL9BBGabmHU"
PAYMENTS_FILE = r"C:\Users\1\screen-capture\payments.json"
CHECK_INTERVAL = 300  # 5 min

def get_trc20_txs(address):
    url = f"https://api.trongrid.io/v1/accounts/{address}/transactions/trc20"
    params = {"limit": 20, "contract_address": "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"}
    try:
        r = requests.get(url, params=params, timeout=15)
        return r.json()
    except:
        return None

def load_payments():
    if os.path.exists(PAYMENTS_FILE):
        with open(PAYMENTS_FILE) as f:
            return json.load(f)
    return {}

def save_payments(p):
    with open(PAYMENTS_FILE, 'w') as f:
        json.dump(p, f, indent=2)

print(f"[{datetime.now().strftime('%H:%M:%S')}] Payment monitor started")
print(f"Wallet: {WALLET}")
print(f"Checking every 5 min")

seen_txs = load_payments()

while True:
    try:
        data = get_trc20_txs(WALLET)
        if data and 'data' in data:
            new_count = 0
            for tx in data['data']:
                tx_id = tx.get('transaction_id', '')
                if tx_id in seen_txs:
                    continue
                
                value = int(tx.get('value', 0)) / 1_000_000
                from_addr = tx.get('from', '')
                timestamp = tx.get('block_timestamp', 0)
                dt = datetime.fromtimestamp(timestamp / 1000).strftime('%Y-%m-%d %H:%M')
                
                seen_txs[tx_id] = {
                    'amount': value,
                    'from': from_addr,
                    'time': dt,
                    'status': 'new'
                }
                
                if value >= 50:
                    print(f"\n>>> PAYMENT: {value} USDT from {from_addr} at {dt}")
                    print(f"    TxID: {tx_id}")
                
                new_count += 1
            
            if new_count:
                save_payments(seen_txs)
        
        # Show summary
        new_payments = sum(1 for v in seen_txs.values() if v['status'] == 'new')
        if new_payments > 0:
            print(f"Pending: {new_payments} new payments")
        
    except Exception as e:
        print(f"Error: {e}")
    
    time.sleep(CHECK_INTERVAL)

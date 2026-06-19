import subprocess
import time
import os
import sys

BOTS = [
    ("crypto_bot.py", r"C:\Users\1\screen-capture\crypto_bot.py"),
]
PYTHON = sys.executable
WORKDIR = r"C:\Users\1\screen-capture"
CHECK_EVERY = 60

print(f"Watchdog started. PID: {os.getpid()}")
print(f"Bots: {[b[0] for b in BOTS]}")
print(f"Check every {CHECK_EVERY}s")

processes = {}
handles = {}

def start_bot(name, path):
    try:
        log_wd = os.path.join(WORKDIR, f"{name.replace('.py','')}_watchdog.log")
        with open(log_wd, 'a') as f:
            f.write(f"\n[{time.strftime('%d.%m.%Y %H:%M:%S')}] STARTED\n")
        out_path = os.path.join(WORKDIR, f"{name.replace('.py','')}_output.log")
        err_path = os.path.join(WORKDIR, f"{name.replace('.py','')}_error.log")
        out_f = open(out_path, 'a')
        err_f = open(err_path, 'a')
        proc = subprocess.Popen(
            [PYTHON, path],
            cwd=WORKDIR,
            stdout=out_f,
            stderr=err_f,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        print(f"[{time.strftime('%H:%M:%S')}] Started {name} (PID: {proc.pid})")
        return proc, out_f, err_f
    except Exception as e:
        print(f"[{time.strftime('%H:%M:%S')}] Failed to start {name}: {e}")
        return None, None, None

for name, path in BOTS:
    proc, out_f, err_f = start_bot(name, path)
    if proc:
        processes[name] = proc
        handles[name] = (out_f, err_f)

while True:
    time.sleep(CHECK_EVERY)
    try:
        for name, path in BOTS:
            proc = processes.get(name)
            if proc is None:
                proc, out_f, err_f = start_bot(name, path)
                if proc:
                    processes[name] = proc
                    handles[name] = (out_f, err_f)
            else:
                poll = proc.poll()
                if poll is not None:
                    print(f"[{time.strftime('%H:%M:%S')}] {name} died (exit code {poll}), restarting...")
                    old_out, old_err = handles.get(name, (None, None))
                    if old_out:
                        old_out.close()
                    if old_err:
                        old_err.close()
                    proc, out_f, err_f = start_bot(name, path)
                    if proc:
                        processes[name] = proc
                        handles[name] = (out_f, err_f)
    except Exception as e:
        print(f"[{time.strftime('%H:%M:%S')}] Watchdog loop err: {e}")
        time.sleep(10)

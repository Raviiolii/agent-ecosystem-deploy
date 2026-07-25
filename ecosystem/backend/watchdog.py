import os, time, subprocess, sys

BASE_DIR = "C:/agent kun/Firstmate-Portable (3)/firstmate/projects/Agent-Ecosystem"
AGENTS = {
    "hermes": f"python {BASE_DIR}/backend/hermes_agent.py",
    "scout": f"python {BASE_DIR}/backend/scout_agent.py",
    "monitor": f"python {BASE_DIR}/backend/monitor_agent.py",
    "builder": f"python {BASE_DIR}/backend/builder_agent.py",
    "searcher": f"python {BASE_DIR}/backend/searcher_agent.py",
}
CHECK_INTERVAL = 10

def log(msg): print(f"[watchdog] {msg}", flush=True)

def is_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except:
        try:
            import subprocess
            r = subprocess.run(['wmic', 'process', 'where', f'processid={pid}', 'get', 'processid'],
                             capture_output=True, text=True, timeout=5)
            return str(pid) in r.stdout
        except: return False

def start_agent(name, cmd):
    try:
        proc = subprocess.Popen(cmd, shell=True, cwd=BASE_DIR, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log(f"Started {name} (PID {proc.pid})")
        return proc
    except Exception as e:
        log(f"Failed to start {name}: {e}")
        return None

procs = {}
for name, cmd in AGENTS.items():
    procs[name] = start_agent(name, cmd)
    time.sleep(1)

log(f"Watchdog active — monitoring {len(procs)} agents")
while True:
    for name, proc in list(procs.items()):
        if proc and not is_alive(proc.pid):
            log(f"{name} died! Restarting...")
            procs[name] = start_agent(name, AGENTS[name])
    time.sleep(CHECK_INTERVAL)

"""Hang test with logging: N no-hook builds, 100 s watchdog each, keeps the engine log so a hang shows its step."""
import subprocess, sys, time
tag, runs = sys.argv[1], int(sys.argv[2])
for i in range(1, runs + 1):
    lf = "/tmp/run_%s_%d.log" % (tag, i); t0 = time.time()
    with open(lf, "w") as fh:
        p = subprocess.Popen(["python3", "-u", sys.argv[3] if len(sys.argv)>3 else "live_nohook.py"], stdout=fh, stderr=subprocess.STDOUT)
        try:
            p.wait(timeout=100)
        except subprocess.TimeoutExpired:
            last = open(lf).read().strip().splitlines()[-1:] 
            print("%s run %d: HANG after 100s. last log line: %s" % (tag, i, last), flush=True)
            subprocess.run("pkill -f flow_engine.py; pkill -f live_; R=$(pgrep -x Resolve|head -1); sample $R 1 -file /tmp/hang_%s_%d.txt >/dev/null 2>&1" % (tag, i), shell=True)
            break
    txt = open(lf).read()
    print("%s run %d: %s in %.0fs" % (tag, i, "OK" if "built {" in txt else "FAILED", time.time() - t0), flush=True)
    time.sleep(8)
print("%s done" % tag, flush=True)

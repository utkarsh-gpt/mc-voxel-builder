"""round 31: resource monitor for one build (measure only, never changes a build).
usage: python res31.py <label> <log.jsonl> -- <command ...>
Runs the command, samples its whole process tree every 0.1 s (psutil) and appends one JSON line to <log.jsonl>:
  wall_s       wall-clock seconds
  cpu_s        CPU seconds (user + system) summed over every process of the tree (last reading per pid)
  cpu_avg_pct  cpu_s / wall_s * 100 (100 = one core busy the whole time)
  cpu_peak_pct highest tree CPU % over a 1 s window
  rss_peak_mb  highest resident memory of the tree (sum of all live processes at one sample), MiB
  procs_max    most processes alive at once;  rc  exit code
The command's own output goes to stdout/stderr as usual."""
import json, os, subprocess, sys, time
import psutil
label, log = sys.argv[1], sys.argv[2]; cmd = sys.argv[sys.argv.index("--") + 1:]
t0 = time.time(); p = subprocess.Popen(cmd); root = psutil.Process(p.pid)
cpu, rss_peak, procs_max, hist = {}, 0, 1, []          # hist: (t, total cpu) for the 1 s peak window
while p.poll() is None:
    try: tree = [root] + root.children(recursive=True)
    except psutil.NoSuchProcess: break
    rss = 0
    for q in tree:
        try:
            with q.oneshot():
                c = q.cpu_times(); cpu[q.pid] = c.user + c.system; rss += q.memory_info().rss
        except (psutil.NoSuchProcess, psutil.AccessDenied): pass
    rss_peak = max(rss_peak, rss); procs_max = max(procs_max, len(tree)); hist.append((time.time(), sum(cpu.values())))
    time.sleep(0.1)
p.wait(); wall = time.time() - t0; tot = sum(cpu.values()); peak = 0.0
for i, (t, c) in enumerate(hist):
    j = next((k for k in range(i, len(hist)) if hist[k][0] - t >= 1.0), None)
    if j is not None: peak = max(peak, (hist[j][1] - c) / (hist[j][0] - t) * 100)
r = dict(label=label, wall_s=round(wall, 1), cpu_s=round(tot, 1), cpu_avg_pct=round(tot / wall * 100) if wall else 0,
         cpu_peak_pct=round(peak), rss_peak_mb=round(rss_peak / 2**20), procs_max=procs_max, rc=p.returncode,
         cores=psutil.cpu_count(), at=time.strftime("%Y-%m-%dT%H:%M:%S"))
open(log, "a").write(json.dumps(r) + "\n"); print("RES31", json.dumps(r), file=sys.stderr)
sys.exit(p.returncode)

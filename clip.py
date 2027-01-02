# Makes one clip from a locked job: joins recorded lines and sounds (mix), draws it (draw), puts both together (join). Logs show only numbers.
import base64, glob, io, json, os, shutil, subprocess, sys, tarfile, time
from box import lock, unlock
K = "/tmp/k"; W = K + "/work/x"

def untar(b, d):
    os.makedirs(d, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(b)) as t: t.extractall(d, filter="data")

def tar(files):  # {name inside: path}
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w") as t:
        for n, p in files.items(): t.add(p, n)
    return b.getvalue()

def run(*a, cwd=K, **env):  # the log of our programs goes into the locked result
    e = {k: v for k, v in os.environ.items() if k not in ("BOX_KEY", "JOB")} | {"PYTHONIOENCODING": "utf8", "PYTHONUNBUFFERED": "1"} | {k: str(v) for k, v in env.items()}
    with open("/tmp/log.txt", "ab") as log: r = subprocess.run(a, cwd=cwd, env=e, stdout=log, stderr=subprocess.STDOUT).returncode
    print(os.path.basename(a[0]), os.path.basename(a[1]) if len(a) > 1 and "/" in a[1] else "", "result", r, flush=True); return r

def main(step):
    t0 = time.time(); J = json.loads(unlock(base64.b64decode(os.environ["JOB"]), "job")); F = J["film"]; O = J["order"]; untar(unlock(open("draw.bin", "rb").read(), "draw"), K); os.makedirs(W, exist_ok=True); os.makedirs("out", exist_ok=True); bad = 0; S = f"{K}/reel/stories/{F['name']}.json"
    if step == "mix":
        if os.path.exists("fx.tar"):
            with tarfile.open("fx.tar") as t: t.extractall(K + "/reel/fx", filter="data")
        for f in glob.glob("in/**/r.bin", recursive=True): untar(unlock(open(f, "rb").read(), "result:" + F.get("voices", O)), "/tmp/takes")
        n = len(json.load(open(S))["lines"]); miss = [i for i in range(n) if not os.path.exists(f"/tmp/takes/{i:03d}.flac")]; print("lines", n, "missing", len(miss), flush=True)
        if miss: sys.exit(1)
        for a in (["qwen.py", S, "/tmp/takes", W], ["tighten.py", S, W], ["timeline.py", S, W], ["sound.py", W]): bad += run(sys.executable, K + "/reel/" + a[0], *a[1:], PACE=F.get("pace", 200), EAR="base.en") != 0
        files = {f: f"{W}/{f}" for f in ("timeline.json", "timing.json", "mix.wav") if os.path.exists(f"{W}/{f}")}
    else:
        for f in glob.glob("in/**/r.bin", recursive=True): untar(unlock(open(f, "rb").read(), "step:" + O), W)
    if step == "draw":
        run("npm", "ci", "--no-audit", "--no-fund"); seg = os.environ.get("SEG", "0/1"); first = seg.startswith("0/"); bad += first and run("node", "reel/audit.mjs", "work/x") != 0
        if F.get("still") and not first: open("out/r.bin", "wb").write(lock(tar({"log-d.txt": "/tmp/log.txt"}), "step:" + O)); return
        bad += run("node", "reel/draw.mjs", *(["still", "work/x", F["still"]] if F.get("still") else ["film", "work/x"]), SCALE=F.get("scale", 1)) != 0
        if os.path.exists(W + "/film.h264"): os.rename(W + "/film.h264", f"{W}/film{seg[0]}.h264")
        files = {f: f"{W}/{f}" for f in ("audit.json", "s", f"film{seg[0]}.h264") if os.path.exists(f"{W}/{f}")}
    if step == "join":
        ff = ["ffmpeg", "-v", "error", "-y"]; D = "/tmp/o"; os.makedirs(D, exist_ok=True)
        P = sorted(glob.glob(W + "/film?.h264"))
        if P:
            with open(W + "/film.h264", "wb") as o: [o.write(open(p, "rb").read()) for p in P]
            bad += run("bash", K + "/tools/join.sh", W + "/film.h264", W + "/mix.wav", D + "/full.mp4") != 0; sec = json.load(open(W + "/timeline.json"))["total"]; rate = min(3200, int(22.5e6 * 8 / sec / 1000) - 140)
            bad += run(*ff, "-i", D + "/full.mp4", "-vf", "scale=720:-2:flags=lanczos", "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-maxrate", f"{rate}k", "-bufsize", f"{rate * 2}k", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", D + "/small.mp4") != 0
        if os.path.isdir(W + "/s"): bad += run(*ff, "-framerate", "1", "-pattern_type", "glob", "-i", W + "/s/*.jpg", "-vf", "scale=270:-1,tile=8x3:padding=4", "-q:v", "4", D + "/sheet%02d.jpg") != 0
        else:  # two moments of every picture on sheets, to look at
            T = [round(s["t0"] + (s["t1"] - s["t0"]) * k, 2) for s in json.load(open(W + "/timeline.json"))["shots"] for k in (.3, .85)]; os.makedirs("/tmp/f", exist_ok=True)
            for i, t in enumerate(T): subprocess.run([*ff, "-ss", str(t), "-i", D + "/small.mp4", "-frames:v", "1", "-vf", "scale=270:-1", f"/tmp/f/{i:03d}.jpg"])
            bad += run(*ff, "-framerate", "1", "-pattern_type", "glob", "-i", "/tmp/f/*.jpg", "-vf", "tile=8x3:padding=4", "-q:v", "4", D + "/sheet%02d.jpg") != 0
        for f in ("timeline.json", "timing.json", "audit.json", "mix.wav"):
            if os.path.exists(f"{W}/{f}"): shutil.copy(f"{W}/{f}", D)
        subprocess.run([*ff, "-i", D + "/mix.wav", "-b:a", "160k", D + "/mix.mp3"]); os.path.exists(D + "/mix.wav") and os.remove(D + "/mix.wav"); files = {f: f"{D}/{f}" for f in os.listdir(D)}
        for f in glob.glob(W + "/log-*.txt"): files[os.path.basename(f)] = f
    shutil.copy("/tmp/log.txt", f"{W}/log-{step}.txt") if os.path.exists("/tmp/log.txt") else open(f"{W}/log-{step}.txt", "w").close(); files[f"log-{step}.txt"] = f"{W}/log-{step}.txt"
    if step == "join" and os.path.exists(D + "/full.mp4"): open("out/full.bin", "wb").write(lock(open(D + "/full.mp4", "rb").read(), "result:" + O)); files.pop("full.mp4")
    open("out/r.bin", "wb").write(lock(tar(files), ("result:" if step == "join" else "step:") + O)); print(step, "took", round(time.time() - t0), "s, problems", bad)

if __name__ == "__main__":
    try: main(sys.argv[1])
    except SystemExit: raise
    except BaseException as e: print("stopped:", type(e).__name__); sys.exit(1)

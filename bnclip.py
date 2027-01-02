# Bangla film, fully online: voices -> best takes -> sound -> pictures -> film. Steps: open | pick | mix | draw | join. Logs never show text.
import base64, collections, glob, io, json, os, re, subprocess, sys, tarfile, urllib.request as u, zipfile
from box import lock, unlock
B = "/tmp/bd"; M = B + "/machine"; os.makedirs(M, exist_ok=True)
job = lambda: json.loads(unlock(base64.b64decode(os.environ["JOB"]), "job"))
def run(*a, **k): subprocess.run(a, check=True, **k)
def untar(b, d): os.makedirs(d, exist_ok=True); tarfile.open(fileobj=io.BytesIO(b)).extractall(d, filter="data")
def save(paths, what, root):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w") as t: [t.add(p, os.path.relpath(p, root)) for p in paths]
    os.makedirs("out", exist_ok=True); open("out/r.bin", "wb").write(lock(b.getvalue(), what))
def setup():
    J = job(); untar(unlock(open("bddraw.bin", "rb").read(), "bddraw"), M); S = J["script"]; os.makedirs(M + "/scripts", exist_ok=True); json.dump(S, open(f"{M}/scripts/{S['id']}.json", "w", encoding="utf-8"), ensure_ascii=False); return J, S, f"{M}/work/{S['id']}"
def open_():  # one machine gets its own share of the lines
    J = job(); k, n = map(int, os.environ["SHARE"].split("/")); J["items"] = J["items"][k::n]; J.pop("script", None); os.makedirs("/tmp/bn", exist_ok=True); json.dump(J, open("/tmp/bn/job.json", "w", encoding="utf-8"), ensure_ascii=False)
def f0(x, sr):
    import numpy as np
    n, h, o = int(.04 * sr), int(.01 * sr), []
    for i in range(0, len(x) - n, h):
        w = x[i:i + n]
        if np.sqrt((w * w).mean()) < .02: continue
        w = w - w.mean(); a = np.fft.irfft(abs(np.fft.rfft(w * np.hanning(n), 2 * n)) ** 2)[:n]; lo, hi = int(sr / 450), int(sr / 70); k = lo + a[lo:hi].argmax()
        if a[k] > .45 * a[0]: o.append(sr / k)
    return np.array(o)
def pick(J, S):  # clear words + even natural speed + lively pitch. Never stretches a voice
    import numpy as np, soundfile as sf
    D = "/tmp/takes"; os.makedirs(D, exist_ok=True); ok = {}
    def add(b, order):
        d = f"{D}/{len(os.listdir(D))}"; untar(unlock(b, "result:" + order), d)
        for n in glob.glob(d + "/notes-*.json"): ok.update({i["id"]: (i["ok"], f"{d}/{i['id']}.flac") for i in json.load(open(n))["items"] if "ok" in i})
    for f in sorted(glob.glob("in/v*/r.bin")): add(open(f, "rb").read(), J["order"])
    for r in J.get("from", []):  # voices made by an earlier run
        api = lambda p: u.urlopen(u.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/{p}", headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Accept": "application/vnd.github+json"}), timeout=120).read()
        for a in json.loads(api(f"runs/{r['run']}/artifacts"))["artifacts"]: 
            class N(u.HTTPRedirectHandler):
                def redirect_request(self, *x): q = super().redirect_request(*x); q.headers.pop("Authorization", None); q.unredirected_hdrs.pop("Authorization", None); return q
            z = u.build_opener(N).open(u.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/artifacts/{a['id']}/zip", headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"]}), timeout=300).read(); add(zipfile.ZipFile(io.BytesIO(z)).read("r.bin"), r["order"])
    C = collections.defaultdict(list); T = {f"{i}.{j}": l["bn"] for i, s in enumerate(S["shots"]) for j, l in enumerate(s["lines"])}
    for k, (o, f) in ok.items():
        if not k.startswith(S["id"] + "."): continue
        b = k[len(S["id"]) + 1:].split("@")[0]; a, sr = sf.read(f, dtype="float32"); on = np.where(abs(a) > .02)[0]
        if b not in T or len(on) < sr * .15: continue
        a = a[on[0]:on[-1]]; p = f0(a, sr); v = 12 * np.log2(p / np.median(p)) if len(p) else np.zeros(1); C[b].append({"f": f, "ok": o, "v": len(re.findall("[\u0985-\u09b9\u09dc-\u09df\u09ce]", T[b])) / (len(a) / sr), "m": float(v[abs(v) < 10].std())})
    miss = [b for b in T if b not in C]; old = J.get("keep", {}); V = B + "/voices"; os.makedirs(V, exist_ok=True)
    if miss and set(miss) - set(old): sys.exit(f"voices missing for {len(set(miss) - set(old))} lines")
    mid = np.percentile([t["v"] for c in C.values() for t in c], 60); best = {}
    for b, c in C.items(): best[b] = max(c, key=lambda t: min(t["ok"], .92) * 2 - 1.3 * abs(np.log(t["v"] / mid)) * (1.4 if t["v"] < mid else 1) + .05 * min(t["m"], 5)); run("ffmpeg", "-v", "error", "-y", "-i", best[b]["f"], "-af", "loudnorm=I=-18:TP=-2", "-ar", "48000", "-ac", "1", f"{V}/{b}.wav")
    for b in miss: open(f"/tmp/{b}.ogg", "wb").write(base64.b64decode(old[b])); run("ffmpeg", "-v", "error", "-y", "-i", f"/tmp/{b}.ogg", "-ar", "48000", "-ac", "1", f"{V}/{b}.wav")
    json.dump({b: {"clear": t["ok"], "speed": round(t["v"] / mid, 2)} for b, t in best.items()}, open(B + "/voices.json", "w")); print(len(best), "lines chosen, lowest clear-word score", min(t["ok"] for t in best.values())); return V
def mix():
    J, S, W = setup(); V = pick(J, S); [run("ffmpeg", "-v", "error", "-y", "-i", f, f[:-5] + ".wav") for f in glob.glob(M + "/sounds/*.flac")]
    run("npm", "install", "--no-audit", "--no-fund", "--silent", cwd=M); E = {**os.environ, "JOB": "", "BOX_KEY": "", "GH_TOKEN": ""}; run(sys.executable, "make3d.py", f"scripts/{S['id']}.json", V, "x.mp4", "time", cwd=M, env=E); run(sys.executable, "sound.py", f"scripts/{S['id']}.json", cwd=M, env=E)
    os.replace(B + "/voices.json", W + "/voices.json"); save([f for f in glob.glob(W + "/*") if f.endswith((".json", ".wav")) and "line-" not in f], "step:" + J["order"], W)
def part(f, J): return unlock(open(f, "rb").read(), "step:" + J["order"])
def draw():
    J, S, W = setup(); untar(part("in/r.bin", J), W); k, n = map(int, os.environ["SHARE"].split("/")); t = json.load(open(W + "/timeline.json"))["total"]; a = [int(t * i / n) for i in range(n)] + [0]
    run("npm", "install", "--no-audit", "--no-fund", "--silent", cwd=M); run("node", "render.mjs", f"scripts/{S['id']}.json", "video", str(a[k]), str(a[k + 1]), cwd=M, env={**os.environ, "JOB": "", "BOX_KEY": ""}); save(glob.glob(W + "/part-*.mp4"), "step:" + J["order"], W)
def join():
    J, S, W = setup(); [untar(part(f, J), W) for f in glob.glob("in/*/r.bin")]; P = sorted(glob.glob(W + "/part-*.mp4")); open(W + "/parts.txt", "w").write("".join(f"file '{p}'\n" for p in P)); o = f"{W}/{S['id']}.mp4"
    run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", W + "/parts.txt", "-i", W + "/mix.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", o); save([o] + [W + "/" + f for f in ("voices.json", "fit.json", "timeline.json") if os.path.exists(W + "/" + f)], "result:" + J["order"], W)
    if J.get("post"): json.dump(J["post"], open(W + "/post.json", "w", encoding="utf-8"), ensure_ascii=False); os.replace(o, W + "/film.mp4"); keep = open("out/r.bin", "rb").read(); save([W + "/film.mp4", W + "/post.json"], "bd:" + S["id"], W); os.replace("out/r.bin", f"out/bd-{S['id']}.bin"); open("out/r.bin", "wb").write(keep); o = W + "/film.mp4"
    print("film", len(P), "parts", os.path.getsize(o) // 1024, "KB")
{"open": open_, "mix": mix, "draw": draw, "join": join}[sys.argv[1]]()

# Runs an open language model on this machine and lets a locked program (kit.bin) work with it. The log shows only that it is alive.
import base64, io, json, os, subprocess, sys, tarfile, time, urllib.request
from box import lock, unlock

def main():
    t0 = time.time(); job = json.loads(unlock(base64.b64decode(os.environ["JOB"]), "job")) if os.environ.get("JOB") else {"cwd": "reel", "minutes": 175, "order": "day", "env": {"PICK": os.environ["K"], "WRITE_MIN": "110"}, "run": [["day.py", "fake", os.environ["K"], "/tmp/kit/reel"]] if os.environ.get("TEST") == "1" else [["trends.py"], ["writer.py", "1"], ["texts.py"]]}  # without a job: the daily one
    if m := job.get("model"):  # another open model, only for tests
        os.remove("model.gguf"); subprocess.run(["curl", "-sSLf", "--retry", "3", "-o", "model.gguf", m[0]], check=True); subprocess.run(["sha256sum", "-c", "-"], input=f"{m[1]}  model.gguf\n".encode(), check=True, stdout=subprocess.DEVNULL)
    server = None
    if os.environ.get("TEST") != "1":
        for extra in (["--spec-type", "ngram-mod"], []):  # ngram-mod: copied text is written many words at a time. If this build refuses it, start plain
            server = subprocess.Popen(["bin/llama-server", "-m", "model.gguf", "-c", str(job.get("ctx", 40960)), "-np", "1", "-t", str(os.cpu_count()), "--jinja", "--port", "8080", "--host", "127.0.0.1", "--cache-reuse", "256", *extra], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); up = False
            for _ in range(300):
                time.sleep(2)
                try: up = urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=3).status == 200
                except Exception: pass
                if up or server.poll() is not None: break
            if up: break
            server.kill(); print("the model did not start", "with" if extra else "without", "the fast way", flush=True)
        if not up: sys.exit(1)
        print("model ready", round(time.time() - t0), "s", *extra, flush=True)
    os.makedirs("/tmp/kit", exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(unlock(open("kit.bin", "rb").read(), "kit"))) as t: t.extractall("/tmp/kit", filter="data")
    before = {os.path.join(d, f): os.path.getmtime(os.path.join(d, f)) for d, _, fs in os.walk("/tmp/kit") for f in fs}; bad = 0
    env = {k: v for k, v in os.environ.items() if k not in ("JOB", "BOX_KEY")} | {"BRAIN_LOCAL": "http://127.0.0.1:8080", "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf8", "SINCE": str(t0)} | job.get("env", {})
    with open("/tmp/log.txt", "wb") as log:
        for cmd in job["run"]:  # each one is a python program of the locked kit
            p = subprocess.Popen([sys.executable, *cmd], cwd="/tmp/kit/" + job.get("cwd", ""), env=env, stdout=log, stderr=subprocess.STDOUT)
            while p.poll() is None:
                time.sleep(30)
                if time.time() - t0 > job.get("minutes", 300) * 60: p.kill(); print("time is up"); break
                if int(time.time() - t0) % 300 < 30: print("working", round((time.time() - t0) / 60), "min", flush=True)
            bad += p.wait() != 0
    server and server.kill(); out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as t:
        t.add("/tmp/log.txt", "log.txt")
        for d, _, fs in os.walk("/tmp/kit"):
            for f in fs:
                p = os.path.join(d, f)
                if "__pycache__" not in p and before.get(p) != os.path.getmtime(p): t.add(p, os.path.relpath(p, "/tmp/kit"))
    os.makedirs("out", exist_ok=True); open("out/r.bin", "wb").write(lock(out.getvalue(), "result:" + job["order"])); print("done", round((time.time() - t0) / 60), "min, programs that failed:", bad)

if __name__ == "__main__":
    try: main()
    except SystemExit: raise
    except BaseException as e: print("stopped:", type(e).__name__); sys.exit(1)

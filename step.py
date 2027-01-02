# One step of the day: opens the locked programs and the locked results of earlier steps, runs one program, locks what it made. The log shows only numbers.
import glob, io, os, shutil, subprocess, sys, tarfile, time
from box import lock, unlock

def open_all(src, dst):
    for f in glob.glob(src + "/**/*.bin", recursive=True):
        d = os.path.join(dst, os.path.basename(os.path.dirname(f)) or "x"); os.makedirs(d, exist_ok=True)
        for what in ("result:day", "step"):
            try: b = unlock(open(f, "rb").read(), what); break
            except Exception: b = None
        if b is None: print("one result could not be opened"); continue
        with tarfile.open(fileobj=io.BytesIO(b)) as t: t.extractall(d, filter="data")

def kit(dst="/tmp/kit"):
    with tarfile.open(fileobj=io.BytesIO(unlock(open("kit.bin", "rb").read(), "kit"))) as t: t.extractall(dst, filter="data")

def pack(folder, what):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w") as t: t.add(folder, ".")
    return lock(b.getvalue(), what)

if __name__ == "__main__":
    name = sys.argv[1]; kit(); open_all("in", "/tmp/in"); os.makedirs("/tmp/out", exist_ok=True); os.makedirs("out", exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k != "BOX_KEY"} | {"SAY": "/tmp/say.txt", "PYTHONIOENCODING": "utf8", "PYTHONUNBUFFERED": "1"}; t0 = time.time()
    if name == "pack" and os.path.exists("fx.tar"):  # the sound library lives beside the programs, not inside them
        with tarfile.open("fx.tar") as t: t.extractall("/tmp/kit/reel/fx", filter="data")
    with open("/tmp/log.txt", "wb") as log: r = subprocess.run([sys.executable, "day.py", name, "/tmp/in", "/tmp/out"], cwd="/tmp/kit/reel", env=env, stdout=log, stderr=subprocess.STDOUT)
    shutil.copy("/tmp/log.txt", f"/tmp/out/log-{name}.txt")
    if name == "choose" and os.path.isdir("/tmp/out/kit"):  # remember today's work inside the locked programs
        shutil.copytree("/tmp/out/kit", "/tmp/kit/reel", dirs_exist_ok=True); shutil.rmtree("/tmp/kit/reel/__pycache__", ignore_errors=True)
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode="w") as t: t.add("/tmp/kit/reel", "reel")
        open("kit.bin", "wb").write(lock(b.getvalue(), "kit")); shutil.rmtree("/tmp/out/kit")
    open("out/r.bin", "wb").write(pack("/tmp/out", "step")); say = open("/tmp/say.txt").read() if os.path.exists("/tmp/say.txt") else ""
    print(name, "took", round(time.time() - t0), "s, result", r.returncode); print(say.replace("parts=", "parts: "))
    open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a").write(say); sys.exit(r.returncode)

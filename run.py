# Reads one locked job, speaks its part of the lines, writes one locked result. Logs never show text, names or errors in full.
import base64, gc, io, json, os, re, shutil, sys, tarfile, time
from difflib import SequenceMatcher
from box import lock, unlock

def main(part):
    import numpy as np, soundfile as sf, torch
    from faster_whisper import WhisperModel
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(os.cpu_count()); DEV = "mps" if os.environ.get("USE_MPS") == "1" and torch.backends.mps.is_available() else "cpu"; cpu = open("/proc/cpuinfo").read() if os.path.exists("/proc/cpuinfo") else ""
    KIND = torch.float16 if DEV == "mps" else torch.bfloat16 if "avx512_bf16" in cpu or "amx_bf16" in cpu else torch.float32  # a processor that cannot do bfloat16 itself needs about 8 minutes for a line
    print("machine", sys.platform, os.cpu_count(), DEV, (re.findall(r"model name\s*: (.+)", cpu) or ["?"])[0], KIND, flush=True)
    if os.environ.get("JOB"): job = json.loads(unlock(base64.b64decode(os.environ["JOB"]), "job"))
    else:
        from step import open_all
        open_all("in", "/tmp/in"); job = json.load(open("/tmp/in/" + os.listdir("/tmp/in")[0] + "/job.json", encoding="utf-8"))
    items = [x for x in job["items"] if x["part"] == part]
    bank = tarfile.open(fileobj=io.BytesIO(unlock(open("bank.bin", "rb").read(), "bank"))) if os.path.exists("bank.bin") else None
    ear = WhisperModel("base.en", device="cpu", compute_type="int8")
    words = lambda s: re.findall(r"[a-z0-9]+", s.lower().replace("'", ""))
    sound, notes, t0 = {}, [], time.time()

    def match(a, sr, text):
        n = int(len(a) * 16000 / sr)
        seg, _ = ear.transcribe(np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype("float32"), language="en")
        return SequenceMatcher(None, words(text), words(" ".join(s.text for s in seg)), autojunk=False).ratio()

    def ref(name):  # a voice made in this job, else one from the saved bank
        if name in sound: return sound[name]
        t = json.load(bank.extractfile(name + ".json"))["text"]
        a, sr = sf.read(io.BytesIO(bank.extractfile(name + ".flac").read()), dtype="float32")
        return a, sr, t

    for kind, model in (("design", "VoiceDesign"), ("speak", "CustomVoice"), ("copy", "Base")):
        todo = [x for x in items if x["kind"] == kind]
        if not todo: continue
        m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-" + model, device_map=DEV, dtype=KIND)
        print(kind, "loaded", round(time.time() - t0), "s", flush=True)
        for x in todo:
            best = None
            try:
                for go in range(4):  # another try only when words are missing or the voice did not stop talking
                    torch.manual_seed(x.get("seed", 7) + 100 * go)
                    cap = 5 + .8 * len(words(x["text"]))  # seconds. Without a limit a voice that misses its stop talks for 164 s and eats 10 minutes
                    k = dict(text=x["text"], language=x.get("language", "English"), max_new_tokens=int(cap * 12.5))
                    if kind == "design": w, sr = m.generate_voice_design(instruct=x["how"], **k)
                    elif kind == "speak": w, sr = m.generate_custom_voice(speaker=x["voice"], instruct=x.get("how", ""), **k)
                    else:
                        a, r, t = ref(x["voice"]); w, sr = m.generate_voice_clone(ref_audio=(a, r), ref_text=t, **k)
                    a = np.asarray(w[0], dtype="float32").squeeze(); ok = match(a, sr, x["text"]) * (.5 if len(a) / sr > cap - .5 else 1)
                    if best is None or ok > best[1]: best = (a, ok, sr)
                    if ok >= .75: break
                sound[x["id"]] = (best[0], best[2], x["text"])
                notes.append({"id": x["id"], "ok": round(best[1], 2), "seconds": round(len(best[0]) / best[2], 2)})
            except Exception as e: notes.append({"id": x["id"], "error": type(e).__name__ + ": " + str(e)[:300]})
            print(len(notes), "of", len(items), round(time.time() - t0), "s", flush=True)
        del m; gc.collect(); shutil.rmtree(os.path.expanduser("~/.cache/huggingface/hub/models--Qwen--Qwen3-TTS-12Hz-1.7B-" + model), ignore_errors=True)  # room for the next model

    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as t:
        def add(n, b): i = tarfile.TarInfo(n); i.size = len(b); t.addfile(i, io.BytesIO(b))
        for k, (a, sr, text) in sound.items():
            b = io.BytesIO(); sf.write(b, a, sr, format="FLAC"); add(k + ".flac", b.getvalue()); add(k + ".json", json.dumps({"text": text}).encode())
        add(f"notes-{part}.json", json.dumps({"items": notes, "took": round(time.time() - t0)}).encode())
    os.makedirs("out", exist_ok=True); open("out/r.bin", "wb").write(lock(out.getvalue(), "result:" + job["order"]))
    bad = sum("error" in n for n in notes); print("done", len(sound), "failed", bad)
    if bad: sys.exit(3)

if __name__ == "__main__":
    try: main(int(sys.argv[1]))
    except SystemExit: raise
    except BaseException as e: print("stopped:", type(e).__name__); sys.exit(1)

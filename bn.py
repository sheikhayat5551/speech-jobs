# Bangla voices. Steps: open (unlock the job) | make (one voice system speaks; this step never sees the key) | ear (checks the words) | close (lock the result). Logs never show text.
import base64, io, json, os, re, subprocess, sys, tarfile, time
T = "/tmp/bn"; J = T + "/job.json"; os.makedirs(T, exist_ok=True)
REV = {"maya": "87a83efdd6551e038246b6b37836a6264713eec3", "higgs": "30f01593ee6a12efa586c92455afe4b76e45095d", "svara": "db8a02fc1e4eab827ff6dda5bed3b56d4d2dd51e", "zonos": "932e429e3c75b5eda8325bf9c21f6c3d2b3059e2", "parler": "54a9211368f4ef7519da9647d560942dff154a7d", "mio": "25feace00ca76c71c40b1e8d921fd3c2943c545e", "codec": "3a737f0de2c6324cb2fe40c1fbd1056c7add423d", "chatter": "025a56f71bef7fddc9ee878c9e9557d2ca559499", "zstudio": "8843977b1f3340c2bd8d7082692809ad5189e33c"}
REF = lambda x: f"refs/{x['voice']}.flac"  # our own made-up voices (Maya 2 samples, no real person), used as the voice to copy
part = sys.argv[2] if len(sys.argv) > 2 else ""
def items(): return [x for x in json.load(open(J, encoding="utf-8"))["items"] if x["part"] == part]

def maya():  # named, trained voices of several ages. Our own short loop, because the original engine needs an NVIDIA card
    import numpy as np, torch, torch.nn.functional as F
    from huggingface_hub import snapshot_download as get
    from transformers import MimiModel
    from tts.data.packing_v2 import PackerV2
    from tts.model.load_s3 import load_model_for_eval
    from tts.tokens import AEOS_CLASS
    from scripts import s2_serve_controls as S
    from serve.fast_depth import FastDepth
    from maya3.prompt import VoiceRegistry, load_named_voices
    from maya3.text import normalise_text
    d = get("maya-research/maya2-native", revision=REV["maya"], ignore_patterns=["*.mp4", "samples/*", "*.png"]); src = os.environ["MAYA_SRC"]
    kind = torch.bfloat16 if "bf16" in open("/proc/cpuinfo").read() else torch.float32
    m, _ = load_model_for_eval(d, device="cpu", dtype=kind, cfg={"model": {"backbone": d + "/backbone", "attn": "sdpa"}, "data": {"max_tokens": 8192}}, config=src + "/configs/s3_fresh_v1.yaml", amortize_frac=1.0, require_anchor=True, verbose=False)
    pk = PackerV2(m.backbone.tokenizer, m.backbone.token_ids, max_tokens=8192); reg = VoiceRegistry(); load_named_voices(reg, d + "/voices/voices.json"); prior = S.load_prior(src + "/configs/text_frames_prior.json")
    dep = FastDepth(m, 1, dtype=kind, temp=.7); mem = m.depth.spk_memory(torch.zeros(1, 1, 192, dtype=kind), "ecapa", null_mask=torch.tensor([True])); dep.set_speaker(0, mem, torch.ones(1, 1, dtype=torch.bool)); mimi = MimiModel.from_pretrained("kyutai/mimi", revision="89091b3e466eb6a9d11e537bf26b144f194978f7").eval(); slot = torch.tensor([0])
    def say(x):
        torch.manual_seed(x.get("seed", 7)); dep.generator.manual_seed(x.get("seed", 7)); v = reg.get(x["voice"]); v.spk_refs = np.zeros((1, 192), np.float32)
        txt = normalise_text(x["text"], "bn"); emb, n = S.prompt_from_example(v.builder.example(pk, v, txt, "bn"), m, "cpu", kind, 32); ef, er = S.expected_frames(prior, "bn", len(x["text"])); cap, low = int(2 * (ef + er) + 40), max(4, int(.5 * ef))
        h, past = m.backbone(emb, use_cache=True); h = h[:, -1]; out = []; haz = 0.0
        for t in range(cap):
            z = m.backbone.cb0_logits(h).float()[0] / .9
            for c in {int(o[0]) for o in out[-12:]}: z[c] -= .8
            z[z < z.topk(64).values[-1]] = -float("inf"); p = z.softmax(-1); pa = float(p[AEOS_CLASS])
            if t >= low:
                haz = 1 - (1 - haz) * (1 - pa)
                if int(p.argmax()) == AEOS_CLASS or pa >= .35 or haz >= .6: break
            p[AEOS_CLASS] = 0; codes, fb = dep._compute(slot, h.to(kind), torch.multinomial(p, 1)); out.append(codes[0]); h, past = m.backbone(fb[:, None].to(kind), past_key_values=past, use_cache=True); h = h[:, -1]
        return mimi.decode(torch.stack(out, -1)[None].long())[0][0, 0].float().numpy(), 24000
    return say

def higgs():
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    r = "multimodalart/higgs-audio-v3-tts-4b-transformers"; tok = AutoTokenizer.from_pretrained(r, revision=REV["higgs"]); m = AutoModelForCausalLM.from_pretrained(r, revision=REV["higgs"], trust_remote_code=True, dtype=torch.bfloat16, low_cpu_mem_usage=True).eval()
    def say(x): torch.manual_seed(x.get("seed", 7)); return m.generate_speech(x.get("how", "") + x["text"], tok, temperature=.7, top_p=.95, max_new_tokens=int(25 * (4 + .16 * len(x["text"])))).numpy(), m.config.sample_rate
    return say

def svara():
    import torch
    from snac import SNAC
    from transformers import AutoModelForCausalLM, AutoTokenizer
    r = "kenpath/svara-tts-v1"; tok = AutoTokenizer.from_pretrained(r, revision=REV["svara"]); m = AutoModelForCausalLM.from_pretrained(r, revision=REV["svara"], dtype=torch.bfloat16, low_cpu_mem_usage=True).eval(); sn = SNAC.from_pretrained("hubertsiuzdak/snac_24khz").eval()
    def say(x):
        torch.manual_seed(x.get("seed", 7)); ids = tok(f"Bengali ({x['voice']}): {x['text']} {x.get('how', '')}".strip(), return_tensors="pt").input_ids; ids = torch.cat([torch.tensor([[128259]]), ids, torch.tensor([[128009, 128260]])], 1)
        g = m.generate(input_ids=ids, attention_mask=torch.ones_like(ids), max_new_tokens=int(84 * (3 + .13 * len(x["text"]))), do_sample=True, temperature=.75, top_p=.9, repetition_penalty=1.1, eos_token_id=128258, pad_token_id=128258)[0].tolist()
        g = g[len(g) - g[::-1].index(128257):] if 128257 in g else g[ids.shape[1]:]; c = [t - 128266 for t in g if t != 128258]; c = c[:len(c) // 7 * 7]; a, b, e = [], [], []
        for i in range(0, len(c), 7): q = [c[i + k] - k * 4096 for k in range(7)]; a.append(q[0]); b += [q[1], q[4]]; e += [q[2], q[3], q[5], q[6]]
        with torch.inference_mode(): return sn.decode([torch.tensor([t]).clamp(0, 4095) for t in (a, b, e)]).squeeze().numpy(), 24000
    return say

def zonos():
    import glob, soundfile as sf, urllib.request as u
    from huggingface_hub import hf_hub_download as get
    r = "ggml-org/ZONOS3-Mini-GGUF"; f = [get(r, n, revision=REV["zonos"]) for n in ("ZONOS3-Mini-BF16.gguf", "mmproj-ZONOS3-Mini-F32.gguf")]; exe = glob.glob("bin/**/llama-server", recursive=True)[0]
    subprocess.Popen([exe, "-m", f[0], "-mm", f[1], "--port", "8099"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={**os.environ, "LD_LIBRARY_PATH": os.path.dirname(exe)})
    for _ in range(60):
        try: p = json.load(u.urlopen("http://127.0.0.1:8099/props", timeout=5)); break
        except Exception: time.sleep(2)
    names = json.dumps(p); V = sorted(set(re.findall(r"[A-Z][a-z]+_[a-z]{2}[A-Za-z-]*_[FM]_\d", names))); print("voices", V, flush=True)
    def say(x):
        v = next(n for n in V if n.startswith(x["voice"] + "_")); q = u.Request("http://127.0.0.1:8099/tts", json.dumps({"input": x["text"], "lang": "bn", "voice": v, "seed": x.get("seed", 7)}).encode(), {"Content-Type": "application/json"}); return sf.read(io.BytesIO(u.urlopen(q, timeout=600).read()), dtype="float32")
    return say

def parler():  # the feeling is an English sentence about how the person speaks
    import torch
    from parler_tts import ParlerTTSForConditionalGeneration as P
    from transformers import AutoTokenizer
    r = "puravsh/indic-parler-tts-copy"; m = P.from_pretrained(r, revision=REV["parler"], torch_dtype=torch.float32).eval(); tok = AutoTokenizer.from_pretrained(r, revision=REV["parler"]); dt = AutoTokenizer.from_pretrained(m.config.text_encoder._name_or_path)
    def say(x):
        torch.manual_seed(x.get("seed", 7)); d, t = dt(x["how"], return_tensors="pt"), tok(x["text"], return_tensors="pt")
        return m.generate(input_ids=d.input_ids, attention_mask=d.attention_mask, prompt_input_ids=t.input_ids, prompt_attention_mask=t.attention_mask, do_sample=True, temperature=1.0, max_new_tokens=int(86 * (4 + .13 * len(x["text"])))).float().numpy(), m.config.sampling_rate
    return say

def mio():  # copies a voice; feeling tag at the end of the line
    import torch
    from huggingface_hub import snapshot_download as get
    from miocodec import MioCodecModel, load_audio
    from transformers import AutoModelForCausalLM, AutoTokenizer
    r = "SPRINGLab/Indic-Mio"; tok = AutoTokenizer.from_pretrained(r, revision=REV["mio"]); m = AutoModelForCausalLM.from_pretrained(r, revision=REV["mio"], dtype=torch.float32).eval(); c = MioCodecModel.from_pretrained("Aratako/MioCodec-25Hz-24kHz").eval(); sr = c.config.sample_rate; V = {}
    def say(x):
        torch.manual_seed(x.get("seed", 7)); v = x["voice"]
        if v not in V: V[v] = c.encode(load_audio(REF(x), sample_rate=sr)).global_embedding
        q = tok(tok.apply_chat_template([{"role": "user", "content": x["text"] + " " + x.get("how", "")}], tokenize=False, add_generation_prompt=True), return_tensors="pt"); g = m.generate(**q, max_new_tokens=int(25 * (4 + .16 * len(x["text"]))), do_sample=True, temperature=.8, top_p=.9)[0][q.input_ids.shape[1]:].tolist()
        return c.decode(content_token_indices=torch.tensor([t - 151669 for t in g if 151669 <= t < 151669 + 12800]), global_embedding=V[v]).float().numpy(), sr
    return say

def chatter():  # copies a voice; "how" is the strength of feeling, 0.5 is normal
    import torch
    from huggingface_hub import snapshot_download as get
    sys.path.insert(0, "/tmp/chatter"); from src.chatterbox_.tts import ChatterboxTTS
    m = ChatterboxTTS.from_local(get("BosonLab/chatterbox-bangla", revision=REV["chatter"], ignore_patterns=["audios/*"]), "cpu")
    def say(x): torch.manual_seed(x.get("seed", 7)); h = float(x.get("how") or .5); return m.generate(x["text"], audio_prompt_path=REF(x), exaggeration=h, cfg_weight=.5 if h < .7 else .3).numpy(), m.sr
    return say

def zstudio():  # ZONOS3 on its maker's own program: mood, age and voice controls. "how" = {"emotions.scared": 6, ...}
    import soundfile as sf, urllib.request as u, urllib.error as ue
    from huggingface_hub import hf_hub_download as get
    f = [get("Zyphra/ZONOS3-Mini", "gguf/" + n + ".gguf", revision=REV["zstudio"]) for n in ("backbone-ptq", "zac-keep2", "spk-encoder", "steer")]; B = "http://127.0.0.1:1919"
    subprocess.Popen(["/tmp/z3/servers/ggml/build/zonos3-server", f[0], "--port", "1919"], stdout=open("/tmp/z.log", "w"), stderr=subprocess.STDOUT)
    for _ in range(90):
        try: k = json.load(u.urlopen(B + "/v2/capabilities", timeout=5)); break
        except Exception: time.sleep(2)
    else: print(open("/tmp/z.log").read()[-1500:]); raise SystemExit("server did not start")
    print("languages", str(k.get("languages"))[:600], flush=True)
    def say(x):
        d = {"text": x["text"], "language": x.get("lang", "bn"), "stream": False, "format": "wav", "seed": x.get("seed", 7), "speaker_mode": "embedding", "speaker_audio_base64": base64.b64encode(open(REF(x), "rb").read()).decode(), "controls": x.get("how") or {}}
        try: return sf.read(io.BytesIO(u.urlopen(u.Request(B + "/v2/generate", json.dumps(d).encode(), {"Content-Type": "application/json"}), timeout=900).read()), dtype="float32")
        except ue.HTTPError as e: z = re.sub(r"[\u0980-\u09ff]+", "..", e.read().decode("utf-8", "ignore"))[:300]; print("refused", z, flush=True); raise RuntimeError(z)
    return say

def make():
    import numpy as np, soundfile as sf, torch
    torch.set_num_threads(os.cpu_count()); t0 = time.time()
    with torch.inference_mode():
        say = {"maya": maya, "higgs": higgs, "svara": svara, "zonos": zonos, "parler": parler, "mio": mio, "chatter": chatter, "zstudio": zstudio}[part](); notes = []; print("loaded", round(time.time() - t0), "s", flush=True)
        for x in items():
            t = time.time()
            try: a, sr = say(x); a = np.asarray(a, "float32").squeeze(); a = a.mean(1) if a.ndim > 1 else a; assert len(a) > sr * .3 and np.isfinite(a).all(), "empty sound"; sf.write(f"{T}/{x['id']}.flac", a / max(1, np.abs(a).max()), sr); notes.append({"id": x["id"], "seconds": round(len(a) / sr, 2), "took": round(time.time() - t)})
            except Exception as e: notes.append({"id": x["id"], "error": type(e).__name__ + ": " + str(e)[:400]})
            n = notes[-1]; print(len(notes), {k: n[k] for k in n if k in ("seconds", "took")} or n["error"][:60].split(":")[0], flush=True); json.dump({"items": notes, "took": round(time.time() - t0)}, open(f"{T}/notes-{part}.json", "w"))
        assert any("seconds" in n for n in notes), "no line worked"

def ear():
    import numpy as np, soundfile as sf
    from difflib import SequenceMatcher
    from faster_whisper import WhisperModel
    w = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8"); n = lambda s: re.sub(r"[^\u0980-\u09ff]", "", s.replace("\u09df", "\u09af\u09bc").replace("\u09dc", "\u09a1\u09bc")); p = f"{T}/notes-{part}.json"; N = json.load(open(p)); X = {x["id"]: x for x in items()}
    for i in N["items"]:
        if "error" in i: continue
        a, sr = sf.read(f"{T}/{i['id']}.flac", dtype="float32"); k = int(len(a) * 16000 / sr); s, _ = w.transcribe(np.interp(np.linspace(0, len(a) - 1, k), np.arange(len(a)), a).astype("float32"), language="bn", beam_size=2, condition_on_previous_text=False); i["ok"] = round(SequenceMatcher(None, n(X[i["id"]]["text"]), n(" ".join(q.text for q in s)), autojunk=False).ratio(), 2)
    json.dump(N, open(p, "w")); print("checked")

def close():
    from box import lock
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w") as t:
        for f in sorted(os.listdir(T)):
            if f.endswith(".flac") or f.startswith("notes-"): t.add(f"{T}/{f}", f)
    os.makedirs("out", exist_ok=True); open("out/r.bin", "wb").write(lock(b.getvalue(), "result:" + json.load(open(J, encoding="utf-8"))["order"]))

if __name__ == "__main__":
    if sys.argv[1] == "open":
        from box import unlock
        open(J, "w", encoding="utf-8").write(unlock(base64.b64decode(os.environ["JOB"]), "job").decode())
    else: {"make": make, "ear": ear, "close": close}[sys.argv[1]]()

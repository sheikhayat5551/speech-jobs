# Builds a small pack of real recorded sounds. Only clips whose makers gave them away (CC0) are used. An open audio model scores which clip fits each name best.
import json, os, re, subprocess, sys, tarfile, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
B = "https://huggingface.co/datasets/Fhrozen/FSD50k/resolve/main/"; SR = 48000
WANT = {  # name: (words in the title or tags, what it must sound like, longest seconds, how many)
"swordhit": ("sword|blade|clash", "two metal swords clashing once", 2, 3), "sworddraw": ("sword|unsheath|knife|sheath", "a sword drawn out of its sheath", 2, 2), "thunder": ("thunder", "one loud thunder crack close by", 5, 3), "zap": ("electric|zap|spark|tesla|arc", "strong electric zap, lightning sparks", 2.5, 3),
"explosion": ("explosion|explode|blast|bomb", "a huge cinematic explosion", 4, 3), "boom": ("boom|sub|impact|cinematic|hit", "deep cinematic bass impact boom", 4, 3), "rumble": ("rumble|earthquake|quake", "earthquake, the ground rumbles deeply", 6, 2), "rocks": ("rock|stone|rubble|debris|crumbl|gravel", "stones and rubble falling and crumbling", 4, 3),
"glass": ("glass|window|shatter", "a big glass window shatters", 3, 3), "thud": ("thud|fall|drop|body", "a heavy body falls on the ground, thud", 1.5, 3), "metalhit": ("metal|anvil|clang|iron", "heavy metal hit, clang", 2.5, 2), "gong": ("gong|tam", "a deep gong is struck", 6, 1), "taiko": ("taiko|drum|tom|timpani", "one deep big war drum hit", 2, 3),
"whoosh": ("whoosh|swoosh|swish|swing", "fast air whoosh", 1.5, 4), "bigwhoosh": ("whoosh|swoosh|flyby|pass", "deep cinematic whoosh passing by", 3, 2), "wings": ("wing|flap|flutter|pigeon|bird", "large bird wings flapping", 3, 3), "wind": ("wind|storm|blow", "strong wind blowing outdoors", 8, 2), "softwind": ("wind|breeze", "soft gentle wind", 8, 1), "fire": ("fire|flame|burn", "a fire burning and crackling", 6, 2),
"rain": ("rain", "steady rain outdoors", 8, 1), "splash": ("splash|water", "a big water splash", 2.5, 2), "waves": ("wave|sea|ocean", "sea waves on a beach", 8, 1), "stepstone": ("footstep|walk|step", "a single footsteps walk on stone floor", 5, 2), "steprun": ("run|footstep|jog", "a person running fast, footsteps", 4, 2), "stepheavy": ("footstep|step|boot|stomp", "heavy slow footsteps with boots", 5, 2), "stepsnow": ("snow|footstep", "footsteps in snow", 5, 1),
"dooropen": ("door", "an old wooden door opens with a creak", 3, 2), "doorslam": ("door|slam", "a door slams shut", 2, 2), "knock": ("knock", "knocking on a wooden door three times", 2.5, 2), "creak": ("creak|rope|wood|squeak", "wood and rope creaking under weight", 3, 3), "lock": ("lock|latch|key", "a metal lock clicks shut", 1.5, 2), "chain": ("chain", "metal chains rattling", 3, 2),
"cheer": ("cheer|crowd|applau", "a big crowd cheers loudly", 5, 3), "gasp": ("gasp|shock|crowd|surprise", "people gasp in shock", 2, 3), "laugh": ("laugh", "a group of people laughing", 3, 3), "kidlaugh": ("laugh|giggle|child|kid", "a child laughing", 2.5, 2), "panic": ("scream|panic|crowd|riot", "a crowd screams and panics", 5, 2), "murmur": ("crowd|murmur|chatter|people", "a crowd murmurs quietly", 7, 1), "clap": ("applau|clap", "people clapping, applause", 5, 1),
"churchbell": ("bell|church", "a big church bell rings once", 5, 2), "schoolbell": ("bell|school|ring", "a school bell rings", 3, 1), "chime": ("chime|magic|fairy|sparkle|glock", "magic sparkle, soft glittering chimes", 3, 3), "heart": ("heart", "a human heartbeat", 4, 2), "clock": ("clock|tick", "a clock ticking", 5, 1), "roar": ("roar|lion|monster|dragon|growl|beast", "a huge monster roars", 4, 3), "growl": ("growl|wolf|dog|bear", "a low animal growl", 3, 2),
"birds": ("bird|chirp|forest", "birds singing in the morning", 8, 2), "crickets": ("cricket|night|insect", "crickets at night", 8, 1), "cough": ("cough", "a man coughs", 1.5, 2), "sigh": ("sigh|breath|exhale", "a person sighs", 1.5, 1), "typing": ("typ|keyboard", "typing on a keyboard", 3, 1), "ding": ("notif|ding|bell|message|alert", "a short phone notification ding", 1.2, 2), "camera": ("camera|shutter", "a camera shutter click", 1, 1),
"page": ("page|paper|book", "a page of a book is turned", 1.5, 1), "coin": ("coin|money", "coins falling", 2, 1), "robot": ("robot|servo|motor|mechan", "a robot servo motor moves", 2, 2), "engine": ("train|engine|locomotive", "a train passes by", 5, 1), "horse": ("horse|hoof", "a horse gallops", 4, 1), "bubble": ("pop|bubble|cork", "a short cartoon pop", .7, 2), "riser": ("riser|rise|tension|sweep|reverse", "rising tension sound that builds up", 4, 2), "drone": ("drone|dark|ambient|horror", "dark scary low drone", 8, 2), "choir": ("choir|vocal|angel|sing|chant|voice", "an angelic choir sings one long note", 6, 2)}

def get(p, f=None):
    for _ in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(B + p, headers={"User-Agent": "sound-pack"}), timeout=60).read()
            if f: open(f, "wb").write(b)
            return b
        except Exception: pass

def main():
    import torch
    from transformers import ClapModel, ClapProcessor
    M = {}
    for s in ("dev", "eval"):
        for k, v in json.loads(get(f"metadata/{s}_clips_info_FSD50K.json")).items():
            if "publicdomain/zero" in v.get("license", "") or "CC0" in v.get("license", ""): M[k] = (s, v["title"], " ".join(v.get("tags", [])), v.get("uploader", ""))
    print("free clips", len(M), flush=True); C = {}
    for n, (w, *_ ) in WANT.items():
        r = re.compile(w, re.I); a = [k for k, v in M.items() if r.search(v[1])]; b = [k for k, v in M.items() if k not in a and r.search(v[2])]
        a.sort(key=lambda k: -len(r.findall(M[k][1] + " " + M[k][2]))); b.sort(key=lambda k: -len(r.findall(M[k][2]))); C[n] = (a[:45] + b[:25])[:60]
    need = {k for v in C.values() for k in v}; os.makedirs("w", exist_ok=True); os.makedirs("pack", exist_ok=True); print("to read", len(need), flush=True)
    list(ThreadPoolExecutor(24).map(lambda k: get(f"clips/{M[k][0]}/{k}.wav", f"w/{k}.wav"), need))
    def load(k):
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", f"w/{k}.wav", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout; x = np.frombuffer(r, "f4").copy(); return k, x if len(x) > SR * .12 and np.abs(x).max() > .02 else None
    A = {k: x for k, x in ThreadPoolExecutor(8).map(load, need) if x is not None}; print("read", len(A), flush=True)
    def cut(x, sec):  # from just before the first loud moment, at most sec long
        e = np.abs(x); e = np.convolve(e, np.ones(480) / 480, "same"); i = max(0, int(np.argmax(e > e.max() * .12)) - int(.012 * SR)); y = x[i:i + int(sec * SR)]; n = len(y); f = min(n // 3, int(.25 * SR)) if n >= int(sec * SR) * .98 else min(n // 4, int(.03 * SR)); y = y.copy(); y[-f:] *= np.linspace(1, 0, f); return y / (np.abs(y).max() + 1e-9) * .9
    m = ClapModel.from_pretrained("laion/clap-htsat-unfused").eval(); P = ClapProcessor.from_pretrained("laion/clap-htsat-unfused"); BAD = ["a man speaking", "a musical song with melody", "static noise and hiss, bad recording", "silence"]
    vec = lambda o: torch.nn.functional.normalize(o if torch.is_tensor(o) else o.pooler_output, dim=-1)
    with torch.no_grad():
        T = vec(m.get_text_features(**P(text=[v[1] for v in WANT.values()] + BAD, return_tensors="pt", padding=True))); notes = []
        for j, (n, (_, say, sec, many)) in enumerate(WANT.items()):
            K = [k for k in C[n] if k in A]; X = [cut(A[k], sec) for k in K]; S = []
            for i in range(0, len(X), 12):
                try: q = P(audio=X[i:i + 12], sampling_rate=SR, return_tensors="pt")
                except (TypeError, ValueError): q = P(audios=X[i:i + 12], sampling_rate=SR, return_tensors="pt")
                v = vec(m.get_audio_features(**q)); s = v @ T.T; S += (s[:, j] - .6 * s[:, len(WANT):].max(1).values.clamp(min=0)).tolist()
            o = sorted(range(len(K)), key=lambda i: -S[i]); used = []
            for i in o:
                if len(used) == many: break
                used.append(i); f = f"pack/{n}{len(used)}"; X[i].astype("f4").tofile("t.raw")
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "t.raw", "-ar", "44100", "-c:a", "libvorbis", "-q:a", "4", f + ".ogg"], check=True); notes.append(dict(name=n + str(len(used)), score=round(S[i], 3), seconds=round(len(X[i]) / SR, 2), freesound=K[i], title=M[K[i]][1], by=M[K[i]][3]))
            print(n, len(K), [round(S[i], 2) for i in o[:many]], flush=True)
    json.dump(notes, open("pack/credits.json", "w"), indent=0); print(len(notes), "sounds", sum(os.path.getsize("pack/" + f) for f in os.listdir("pack")) // 1024, "KB")
main()

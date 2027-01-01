# Finds real story ideas: reads public headlines and encyclopedia pages, an open language model on this machine picks and describes, plain rules check. Result is locked. Logs never show text.
import base64, io, json, os, random, re, subprocess, sys, tarfile, time, html, urllib.parse as q, urllib.request as u, xml.etree.ElementTree as X
from difflib import SequenceMatcher
T = "/tmp/find"; os.makedirs(T, exist_ok=True)
ASK = {"jinn": ["জিনের গল্প গ্রাম", "জিন আতঙ্ক এলাকাবাসী", "জিনের বাদশা প্রতারণা", "রহস্যময় আগুন গ্রাম"], "folk": ["গ্রামের লোককাহিনী", "লোককথা দিঘি কিংবদন্তি", "পুরোনো গাছ নিয়ে জনশ্রুতি", "ভূতের গল্প গ্রামবাংলা"], "place": ["শত বছরের পুরোনো মসজিদ জনশ্রুতি", "পরিত্যক্ত জমিদার বাড়ি রহস্য", "রাজবাড়ি ইতিহাস কাহিনী"], "history": ["মুক্তিযুদ্ধের অজানা গল্প", "পুরান ঢাকার ইতিহাস", "হারিয়ে যাওয়া পেশা", "নব্বই দশকের স্মৃতি"], "life": ["বাবার ত্যাগ গল্প", "প্রবাসী স্বামী স্ত্রী ঘটনা", "বৃদ্ধাশ্রম মা সন্তান", "বিচ্ছেদ সন্তান আদালত", "সততার দৃষ্টান্ত টাকা ফেরত", "বিয়েবাড়ি কাণ্ড", "প্রতারণার ফাঁদ"], "generation": ["জেন জি বাবা মা", "আলফা প্রজন্ম শিশু ফোন", "বিশ্ববিদ্যালয় শিক্ষার্থী টিউশনি গল্প"]}
WIKI = {"folk": ["বাংলাদেশের লোককাহিনী", "ভূত বাংলা লোকসাহিত্য", "ঠাকুরমার ঝুলি"], "history": ["ঢাকার ইতিহাস", "বাংলার নবাব কাহিনী", "বাংলাদেশের ঐতিহ্যবাহী পেশা"], "place": ["বাংলাদেশের প্রত্নস্থল কিংবদন্তি", "দিঘি বাংলাদেশ কিংবদন্তি"]}
NO = ["ধর্ষণ", "শিশু নির্যাতন", "আত্মহত্যা", "রাসূল বললেন", "দেবী", "কালী", "তান্ত্রিক", "rape", "suicide", "goddess"]
get = lambda a: u.urlopen(u.Request(a, headers={"User-Agent": "Mozilla/5.0 story-finder"}), timeout=25).read()
clean = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def news(ask): return [{"t": clean(i.findtext("title")), "x": clean(i.findtext("description"))[:240], "url": i.findtext("link"), "when": (i.findtext("pubDate") or "")[:16]} for i in X.fromstring(get("https://news.google.com/rss/search?q=" + q.quote(ask) + "&hl=bn&gl=BD&ceid=BD:bn")).iter("item")][:14]
def wiki(ask): d = json.loads(get("https://bn.wikipedia.org/w/api.php?action=query&generator=search&gsrlimit=8&prop=extracts&exintro=1&explaintext=1&exchars=420&format=json&gsrsearch=" + q.quote(ask))); return [{"t": p["title"], "x": clean(p.get("extract"))[:420], "url": "https://bn.wikipedia.org/wiki/" + q.quote(p["title"].replace(" ", "_")), "when": ""} for p in d.get("query", {}).get("pages", {}).values() if p.get("extract")]

FORM = {"type": "object", "properties": {"stories": {"type": "array", "maxItems": 2, "items": {"type": "object", "properties": {"number": {"type": "integer"}, "title_bn": {"type": "string"}, "title_en": {"type": "string"}, "real": {"type": "string"}, "what": {"type": "string"}, "hook": {"type": "string"}, "twist": {"type": "string"}, "who_relates": {"type": "string"}, "year": {"type": "string"}, "place": {"type": "string"}, "feeling": {"type": "string"}, "strength": {"type": "integer"}, "care": {"type": "string"}}, "required": ["number", "title_bn", "title_en", "real", "what", "hook", "twist", "who_relates", "year", "place", "feeling", "strength", "care"]}}}, "required": ["stories"]}
RULE = """You find true-feeling stories for one-minute animated films for ordinary people in Bangladesh. From the numbered items choose at most 2 that hold a real STORY: one person who wants something, one turn nobody expects, a feeling that stays. Skip plain news, politics, crime reports, adverts and lists. It is right to return an empty list.
Rules: use only what the item says, do not invent facts. Never use real private names. Never make a faith look bad. Horror only from jinn or Bangladeshi village tales, never from Hindu, Christian or Buddhist belief. Never quote or show the Prophet.
Skip any item about a film, song, book, poem, show, award, politician or celebrity: only ordinary people's lives, local tales and history.
Fields: number = the item. real = the item's own headline said again in one plain English sentence. Translate it, add nothing, no reasons, no feelings. title_bn = short spoken Bangla title, no more than 7 words. what = our made-up story inspired by it, 2 simple English sentences. It must keep the real event and its meaning. hook = the very first picture and line, at the hottest moment. twist = the turn. who_relates = which age or kind of viewer says "this is my home". year = time it happens. strength = 1 to 10, be strict."""
def think(group, L):
    b = {"messages": [{"role": "system", "content": RULE}, {"role": "user", "content": f"Kind of story: {group}\n\n" + "\n".join(f"{i + 1}. {x['t']} {x['when']}\n   {x['x']}" for i, x in enumerate(L))}], "temperature": .6, "max_tokens": 900, "chat_template_kwargs": {"enable_thinking": False}, "response_format": {"type": "json_schema", "json_schema": {"name": "s", "schema": FORM}}}
    return json.loads(json.loads(u.urlopen(u.Request("http://127.0.0.1:8080/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=1500).read())["choices"][0]["message"]["content"])["stories"]

CHK = {"type": "object", "properties": {"says": {"type": "string"}, "same_event": {"type": "boolean"}, "about_film_song_book_or_famous": {"type": "boolean"}, "real_sentence_adds_facts": {"type": "boolean"}, "turn": {"type": "integer"}, "feeling": {"type": "integer"}, "familiar": {"type": "integer"}, "plain_bangla_title": {"type": "boolean"}}, "required": ["says", "same_event", "about_film_song_book_or_famous", "real_sentence_adds_facts", "turn", "feeling", "familiar", "plain_bangla_title"]}
JUDGE = """You are a strict story editor for a Bangladeshi channel. Most ideas are bad: a usual score is 4 to 6, 8 is rare. You get a SOURCE and an IDEA. says = what the source really reports, in your words. Compare ONLY the REAL sentence with the SOURCE: same_event = true if both report the same happening. real_sentence_adds_facts = true only if REAL claims an important thing the source does not say (a shorter or simpler wording is fine). The STORY is allowed to be invented: do not punish it for that. turn = how surprising the change is (a moral, a photo of the dead or 'it was love all along' is 3). feeling = how strong. familiar = would an ordinary family in Bangladesh say 'this happened near us'. plain_bangla_title = correct everyday Bangla."""
def check(i, x):
    b = {"messages": [{"role": "system", "content": JUDGE}, {"role": "user", "content": f"SOURCE: {i['t']}\n{i['x']}\n\nIDEA\nTITLE: {x['title_bn']}\nREAL: {x['real']}\nSTORY: {x['what']}\nFIRST PICTURE: {x['hook']}\nTURN: {x['twist']}"}], "temperature": .1, "max_tokens": 400, "chat_template_kwargs": {"enable_thinking": False}, "response_format": {"type": "json_schema", "json_schema": {"name": "c", "schema": CHK}}}
    return json.loads(json.loads(u.urlopen(u.Request("http://127.0.0.1:8080/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=900).read())["choices"][0]["message"]["content"])

def main():
    job = json.load(open(T + "/job.json", encoding="utf-8")); t0 = time.time(); old = job.get("have", []); R = random.Random(job["order"]); out, drop, seen, lost = [], [], 0, []
    s = subprocess.Popen(["bin/llama-server", "-m", "model.gguf", "-c", "12288", "-np", "1", "-t", str(os.cpu_count()), "--jinja", "--port", "8080"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(300):
        time.sleep(2)
        try:
            if u.urlopen("http://127.0.0.1:8080/health", timeout=3).status == 200: break
        except Exception: pass
    print("model ready", round(time.time() - t0), flush=True)
    plan = [(g, news, a) for g, v in ASK.items() for a in R.sample(v, 2)] + [(g, wiki, R.choice(v)) for g, v in WIKI.items()]; R.shuffle(plan)
    for g, f, a in plan:
        if time.time() - t0 > job.get("minutes", 50) * 60: break
        try: L = f(a)
        except Exception as e: print("source failed", type(e).__name__, flush=True); continue
        L = [x for x in L if len(x["t"]) > 12][:12]; seen += len(L)
        if not L: continue
        try: S = think(g, L)
        except Exception as e: print("no answer", type(e).__name__, flush=True); continue
        for x in S:
            why = "number" if not 1 <= x["number"] <= len(L) else "weak" if x["strength"] < 7 else "word" if any(w in json.dumps(x, ensure_ascii=False) + L[x["number"] - 1]["t"] for w in NO) else "old" if any(SequenceMatcher(None, x["title_bn"], o).ratio() > .72 for o in old) else "long" if len(x["title_bn"].split()) > 9 else ""
            if why: drop.append(why); continue
            i = L[x["number"] - 1]
            try: c = check(i, x)
            except Exception: drop.append("no check"); continue
            m = [c["turn"], c["feeling"], c["familiar"]]; why = "film or famous" if c["about_film_song_book_or_famous"] else "not what the source says" if not c["same_event"] or c["real_sentence_adds_facts"] else "title" if not c["plain_bangla_title"] else "not strong enough" if min(m) < 6 or sum(m) < 20 else ""
            if why: drop.append(why); lost.append({**x, "why": why, "editor": c, "source": i["t"]}); continue
            x["strength"] = round(sum(m) / 3, 1); x["editor"] = c; old.append(x["title_bn"]); out.append({**x, "group": g, "src": [i["url"]], "source_title": i["t"], "found": time.strftime("%F"), "checked": "by machine only"})
        print(len(out), "kept", len(drop), "dropped", round((time.time() - t0) / 60), "min", flush=True)
    s.kill(); json.dump({"stories": sorted(out, key=lambda x: -x["strength"]), "read": seen, "dropped": drop, "lost": lost}, open(T + "/found.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    if sys.argv[1] == "open":
        from box import unlock
        open(T + "/job.json", "w", encoding="utf-8").write(unlock(base64.b64decode(os.environ["JOB"]), "job").decode())
    elif sys.argv[1] == "close":
        from box import lock
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode="w") as t: t.add(T + "/found.json", "found.json")
        os.makedirs("out", exist_ok=True); open("out/r.bin", "wb").write(lock(b.getvalue(), "result:" + json.load(open(T + "/job.json", encoding="utf-8"))["order"]))
    else: main()

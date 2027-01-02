# Our own story writer. An open model runs on this machine: plan -> drafts -> pick -> polish. Logs never show text.
import base64, io, json, os, re, subprocess, sys, tarfile, time, urllib.request as u
T = "/tmp/st"; J = T + "/job.json"; os.makedirs(T, exist_ok=True)
def ask(sys_, usr, n, temp, think=False):
    b = {"messages": [{"role": "system", "content": sys_}, {"role": "user", "content": usr}], "temperature": temp, "top_p": .95, "max_tokens": n, "chat_template_kwargs": {"enable_thinking": think}}; t = time.time()
    r = json.load(u.urlopen(u.Request("http://127.0.0.1:8080/v1/chat/completions", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=3000)); print("  answer", r["usage"]["completion_tokens"], "words parts in", round(time.time() - t), "s", flush=True); return re.sub(r"<think>.*?</think>", "", r["choices"][0]["message"].get("content") or "", flags=re.S).strip()
def good(x):  # plain count of what is usable: lines in the right form, no repeats, no English
    L = [l.split("|", 5)[-1].strip() for l in x.split("\n") if l.count("|") >= 5 and re.match(r"\W*[0-9\u09e6-\u09ef]", l)]; return len(set(L)) - 3 * (len(L) - len(set(L))) - 2 * sum(bool(re.search("[A-Za-z]", l)) for l in L) - abs(len(L) - 17) * .5
def work():
    s = subprocess.Popen(["bin/llama-server", "-m", "model.gguf", "-c", "12288", "-np", "1", "-t", str(os.cpu_count()), "--jinja", "--port", "8080"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); D = json.load(open(J, encoding="utf-8")); out = []; t0 = time.time()
    for _ in range(300):
        try: u.urlopen("http://127.0.0.1:8080/health", timeout=3); break
        except Exception: time.sleep(2); assert s.poll() is None, "the model stopped"
    print("model ready", round(time.time() - t0), "s", flush=True); n = D["drafts"][os.environ["PART"]]
    for x in D["stories"]:
        if time.time() - t0 > D["minutes"] * 60: print("time is up"); break
        t = time.time(); plan = ask(D["planner"], x["ask"], 900, .9); dr = [ask(D["rules"], x["ask"] + "\n\nPLAN:\n" + plan + "\n\nWrite the story now.", 1800, .75 + .1 * i) for i in range(n)]; dr.sort(key=good, reverse=True); best = dr[0]
        if n > 1: p = ask(D["judge"], x["ask"] + "\n\nSTORY A:\n" + dr[0] + "\n\nSTORY B:\n" + dr[1], 200, .1); best = dr[1] if re.search(r"BEST:\s*B", p) else dr[0]
        fin = ask(D["rules"], x["ask"] + "\n\nDRAFT:\n" + best + "\n\n" + D["polish"], 1800, .5); out.append({"id": x["id"], "plan": plan, "drafts": dr, "final": fin if good(fin) >= good(best) - 2 else best, "took": round(time.time() - t)}); print("story", len(out), "done", round(time.time() - t), "s", flush=True); json.dump(out, open(f"{T}/notes-{os.environ['PART']}.json", "w", encoding="utf-8"), ensure_ascii=False)
    s.kill(); assert out, "no story"
if __name__ == "__main__":
    if sys.argv[1] == "open":
        from box import unlock
        open(J, "w", encoding="utf-8").write(unlock(base64.b64decode(os.environ["JOB"]), "job").decode())
    elif sys.argv[1] == "close":
        from box import lock
        b = io.BytesIO(); t = tarfile.open(fileobj=b, mode="w"); [t.add(f"{T}/{f}", f) for f in os.listdir(T) if f.startswith("notes-")]; t.close(); os.makedirs("out", exist_ok=True); open("out/r.bin", "wb").write(lock(b.getvalue(), "result:" + json.load(open(J, encoding="utf-8"))["order"]))
    else: work()

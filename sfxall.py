# The big sound library. part I/N: an open audio model listens to every free clip (CC0) once and keeps its fingerprint. pick: for every name the clips that fit best, out of all of them.
import glob, json, os, re, subprocess, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
B = "https://huggingface.co/datasets/Fhrozen/FSD50k/resolve/main/"; SR = 48000
# name: what it must sound like | words that should be in its title or tags | longest seconds | how many.  b_ = a background bed
L = """
b_forestday birds and leaves in a quiet forest by day|forest,bird,wood,nature|12|4
b_forestnight a dark forest at night with insects and an owl|night,owl,forest,insect|12|4
b_jungle a tropical jungle full of animals|jungle,tropic,rainforest|12|2
b_morning a calm village morning, birds and a rooster|morning,rooster,village,bird|12|3
b_farm a farm with animals|farm,cow,sheep,chicken|12|3
b_meadow a summer field with crickets and bees|field,summer,meadow,cricket,bee|12|2
b_city city traffic and distant cars|city,traffic,street,urban|12|4
b_citynight a quiet city at night with a far siren|city,night,siren,urban|12|2
b_market a busy street market with many voices|market,bazaar,crowd,street|12|3
b_cafe people talking in a cafe with cups|cafe,restaurant,coffee,bar|12|3
b_school children talk in a school corridor|school,children,corridor,class|12|3
b_playground children play outside and shout|playground,children,kids,play|12|3
b_party a party, people talk and laugh|party,crowd,people|12|2
b_stadium a big stadium crowd|stadium,crowd,football,match|12|3
b_office an office with keyboards and a phone|office,keyboard,printer|12|2
b_library a silent room with a little noise|library,room,quiet,museum|12|2
b_hospital a hospital room with beeps|hospital,medical,beep,monitor|10|2
b_kitchen cooking in a kitchen, frying and dishes|kitchen,cook,fry,dishes|12|3
b_home a quiet living room with a ticking clock|room,clock,house,home|12|2
b_church inside a big church with echo|church,cathedral,echo|12|2
b_hall a large empty hall with echo|hall,echo,reverb,room|12|2
b_cave water drips in a dark cave|cave,drip,water|12|3
b_sewer a wet tunnel with echo|tunnel,sewer,drip,underground|12|2
b_river a small river flows|river,stream,creek,brook|12|3
b_waterfall a strong waterfall|waterfall,water|12|2
b_beach sea waves and gulls|beach,wave,sea,gull|12|3
b_harbor a harbor with boats and water|harbor,harbour,boat,dock|12|2
b_underwater deep under water, bubbles|underwater,bubble,water|12|3
b_ship inside a wooden ship that creaks|ship,boat,creak|12|2
b_rainsoft soft rain on leaves|rain|12|3
b_rainroof rain on a roof or window|rain,roof,window|12|3
b_storm a storm with thunder and heavy rain|storm,thunder,rain|12|4
b_wind strong wind howls|wind,howl,storm|12|4
b_windsoft soft wind in the trees|wind,breeze,tree|12|3
b_snowstorm a cold blizzard|wind,snow,blizzard,winter|12|2
b_desert dry desert wind|wind,desert,sand|12|2
b_campfire a campfire crackles at night|fire,campfire,crackl|12|3
b_bigfire a huge fire burns a house|fire,burn,flame|12|2
b_lava lava bubbles and rumbles|lava,bubbl,boil,volcano|12|2
b_horrordrone a dark scary horror drone|drone,dark,horror,ambient|14|6
b_horrorroom a haunted house with creaks and far sounds|haunt,creepy,horror,house,ghost|14|4
b_whispers creepy whispers|whisper,creepy,ghost|10|3
b_scrapes eerie metal scrapes and groans|scrape,metal,eerie,creepy|12|3
b_heartbed a slow deep heartbeat|heart,heartbeat,pulse|10|2
b_space the low hum of a spaceship|space,hum,sci-fi,ship,drone|14|4
b_lab machines hum in a science laboratory|machine,hum,lab,computer,electric|12|3
b_factory a loud factory with machines|factory,machine,industrial|12|3
b_robotroom robots move and beep|robot,mechan,beep,servo|10|3
b_power high electric power hum|electric,hum,power,transformer|12|3
b_magic a magical shimmering ambience|magic,shimmer,ambient,bell,sparkle|14|4
b_heaven a bright heavenly choir pad|choir,heaven,angel,pad,ambient|14|4
b_dream a soft dreamy ambient pad|dream,ambient,pad,soft|14|4
b_sadpad a slow sad ambient tone|sad,ambient,pad,slow|14|3
b_tension a tense pulsing suspense sound|tension,suspense,pulse,dark|14|4
b_battle a battlefield with shouts and explosions|battle,war,fight,explosion|12|3
b_army many soldiers march|march,soldier,army,step|12|2
b_medieval a medieval town with hooves and hammers|medieval,horse,blacksmith,hammer|12|2
b_forge a blacksmith hammers hot iron|blacksmith,anvil,hammer,metal|10|2
b_train inside a moving train|train,rail,subway|12|3
b_station a train station with announcements|station,train,announce|12|2
b_airport an airport hall|airport,plane,terminal|12|2
b_car inside a driving car|car,drive,interior,engine|12|2
b_arcade an arcade with video games|arcade,game,8-bit,coin|10|3
b_fair a fun fair with music and children|fair,carnival,amusement|12|2
b_construction a building site with drills|construct,drill,hammer|12|2
b_night crickets on a warm night|cricket,night|12|3
b_swamp frogs in a swamp at night|frog,swamp,night|12|3
b_graveyard crows and wind in a graveyard|crow,raven,wind|12|2
b_wolves wolves howl far away|wolf,howl,dog|10|2
b_bees a swarm of insects|bee,fly,insect,swarm|8|2
angry crowd shouts angrily|crowd,angry,protest,riot|5|3
boo a crowd boos|boo,crowd|4|2
ooh a crowd says ooh in wonder|crowd,wow,ooh,aah|3|2
babycry a baby cries|baby,cry|4|2
cry a person sobs|cry,sob,weep|4|3
scream a woman screams in fear|scream,shriek|3|4
manscream a man screams|scream,yell,man|3|3
shout a man shouts|shout,yell,man|3|2
evil an evil villain laughs|evil,laugh,villain,witch|4|4
giggle a little girl giggles|giggle,child,girl,laugh|3|3
breath heavy scared breathing|breath,pant|4|3
snore a person snores|snor,sleep|4|2
yawn a person yawns|yawn|3|1
sneeze a person sneezes|sneez|2|2
gulp a person swallows a drink|gulp,drink,swallow|2|2
eat a person bites an apple|eat,bite,crunch,chew|3|3
burp a person burps|burp,belch|1.5|1
kiss a kiss sound|kiss|1|1
whistle a person whistles|whistl|3|2
clapone one single hand clap|clap|1|2
snapf fingers snap|snap,finger|1|2
punch a hard punch hits a face|punch,hit,fight|1|5
kick a strong kick hit|kick,hit,impact|1|3
slap a slap on the cheek|slap|1|3
bonecrack bones crack|bone,crack,break|1.5|3
grab cloth moves quickly|cloth,rustl,fabric|1.5|3
jump a person jumps and lands|jump,land|1.5|2
landheavy something very heavy lands|impact,heavy,land,drop|3|4
giantstep the step of a giant|stomp,giant,step,impact|2.5|4
quakehit a deep hit that shakes the ground|impact,sub,quake,hit|4|4
shock an energy shockwave|shockwave,blast,energy|3|3
powerup energy charges up|charge,power,rise,energy|4|4
powerdown a machine loses power|power,down,stop|3|3
laser a laser shot|laser,zap,sci-fi|1.5|4
forcefield an energy shield hums|shield,force,energy,hum|4|2
lightning a sharp lightning strike|lightning,thunder,strike|4|3
electro electric sparks|electric,spark,short|3|3
teleport a science fiction teleport|teleport,sci-fi,portal|3|3
portal a magic portal opens|portal,magic,whoosh|4|3
spell a magic spell is cast|magic,spell,cast|3|5
heal a soft healing magic sound|heal,magic,chime|3|2
curse a dark magic curse|dark,magic,curse,evil|4|3
sparkle tiny bright sparkles|sparkl,chime,glitter|3|4
twinkle a music box twinkles|music box,twinkl|5|2
harp a harp glissando|harp,gliss|4|3
angelhit a bright heavenly chord|choir,chord,heaven|6|3
orchhit a dramatic orchestra hit|orchestra,hit,dramatic|3|4
brass a deep brass horn blast|horn,brass,trumpet|4|3
warhorn a long war horn|horn,viking,war|5|2
fanfare a trumpet fanfare|trumpet,fanfare|4|2
drumroll a snare drum roll|drum,roll,snare|4|2
wardrum deep war drums|drum,taiko,tribal|6|4
subdrop a deep bass drop|sub,bass,drop|4|4
reverse a reversed cymbal rises|reverse,cymbal|4|3
stinger a horror jump scare hit|horror,sting,scare,hit|4|5
violinscare high scary violins|violin,string,horror|4|3
pianolow one low dark piano note|piano,low,note|5|3
pianosad soft sad piano notes|piano,sad,soft|8|3
musicbox a creepy music box|music box,creepy|8|2
glitchy digital glitch noise|glitch,digital,noise|2|4
static television static|static,tv,radio,noise|4|3
radio a radio is tuned|radio,tun,static|5|2
rewindt a tape rewinds|rewind,tape|3|2
alarm a loud alarm siren|alarm,siren|5|3
police a police siren|police,siren|6|2
clockalarm an old alarm clock rings|alarm,clock,ring|3|2
phonering a phone rings|phone,ring|4|3
phonebuzz a phone vibrates on a table|phone,vibrat,buzz|3|2
keytap typing on a phone|typ,key,tap|3|2
click a small switch click|click,switch,button|.8|3
error an error buzzer|error,buzz,wrong|1.5|3
correct a happy correct answer sound|correct,win,success|2.5|3
levelup a video game level up|game,level,win,8-bit|3|3
gameover a video game lose sound|game,lose,over|3|2
coinget a video game coin|coin,game|1.2|2
cash a cash register opens|cash,register|2|2
coins many gold coins fall|coin,money|3|3
paper paper is crumpled|paper,crumpl|2.5|2
tear paper is torn|tear,rip,paper|2|2
pen a pen writes on paper|writ,pen,pencil|4|2
bookshut a heavy book closes|book,close,slam|1.5|2
camerashot a camera takes a photo|camera,shutter|1.2|2
zip a zipper|zip|1.5|2
bag a school bag drops on the floor|bag,drop|2|2
chairmove a chair scrapes on the floor|chair,scrape|3|2
platebreak a plate breaks on the floor|plate,break,ceramic|2.5|2
pour water is poured into a glass|pour,water,glass|4|2
boilpot water boils|boil,water|5|2
drip one water drop|drip,drop,water|1.5|3
bubbles bubbles rise in water|bubbl|4|3
bigsplash a body jumps into water|splash,water,jump|3|3
icecrack ice cracks|ice,crack|3|3
freeze something freezes with ice|ice,freez|3|2
woodbreak wood breaks|wood,break,snap|2.5|4
treefall a tree falls|tree,fall,wood|5|2
wallbreak a brick wall breaks|wall,brick,debris,break|4|3
stoneslide a heavy stone door slides|stone,slide,drag|5|3
gate an iron gate opens|gate,iron,metal,creak|4|3
metaldoor a heavy metal door shuts|metal,door|3|3
creakdoor a slow creaking door|creak,door,squeak|5|3
keyturn a key turns in a lock|key,lock|2.5|2
chainsdrag heavy chains drag on stone|chain,drag,metal|5|3
ropepull a rope is pulled tight|rope,stretch,creak|3|2
armor armour moves and clinks|armor,armour,chain,metal|3|2
swordswing a blade cuts the air|sword,swing,whoosh|1|4
swordclash two swords hit|sword,clash,metal|2|4
bow an arrow is shot|arrow,bow|2|3
gun one gun shot|gun,shot,pistol|2.5|2
cannon a cannon fires|cannon,fire,explosion|4|2
firework fireworks explode|firework|5|3
rocket a rocket starts|rocket,launch,engine|6|3
fireball a ball of fire flies past|fire,whoosh,flame|2.5|4
match a match is lit|match,lit,fire|2.5|1
steam steam hisses|steam,hiss|4|2
carpass a car drives past fast|car,pass|4|3
carbrake car tires screech|tire,skid,brake,car|3|2
carcrash a car crash|crash,car|4|3
carhorn a car horn|horn,car|2|2
carstart a car engine starts|car,engine,start|4|2
motorbike a motorbike|motorcycle,motorbike|5|2
bike a bicycle bell|bicycle,bell|2|2
trainhorn a train horn|train,horn|4|2
plane an airplane flies over|plane,airplane,jet|7|2
helicopter a helicopter|helicopter|6|2
elevator an elevator bell|elevator,lift,ding|3|2
doorbell a door bell rings|doorbell,bell|3|2
knockhard someone bangs on a door|knock,bang,door|3|3
catmeow a cat meows|cat,meow|2.5|3
dogbark a dog barks|dog,bark|3|3
wolfhowl a wolf howls|wolf,howl|5|2
lion a lion roars|lion,roar|4|2
monster a monster growls|monster,growl,creature|4|6
dragonroar a dragon roars|dragon,roar,monster|4|4
zombie a zombie groans|zombie,groan,moan|4|4
ghost a ghost moans|ghost,moan,creepy|5|3
snake a snake hisses|snake,hiss|3|2
crowcaw a crow caws|crow,raven|3|2
owl an owl hoots|owl|4|2
eagle an eagle screams|eagle,hawk|3|2
rooster a rooster crows|rooster,cock|4|2
horsegallop a horse gallops|horse,gallop,hoof|5|2
horseneigh a horse neighs|horse,neigh|3|2
cow a cow moos|cow,moo|3|1
sheep a sheep bleats|sheep,goat|3|1
pig a pig oinks|pig|3|1
frog one frog|frog|2.5|1
elephant an elephant trumpets|elephant|3|1
whale a whale sings|whale|8|2
squeaky a squeaky toy|squeak,toy|1.5|2
boing a funny spring boing|boing,spring|1.5|3
poppy a cork pops|pop,cork|1|3
slidewhistle a funny slide whistle|slide,whistle|2|2
trombone a sad trombone joke|trombone,fail|4|1
bell1 one small bell|bell,small,ring|3|3
bellbig a huge deep bell|bell,church,deep|8|3
windchime wind chimes|chime,wind|7|3
singbowl a singing bowl|bowl,tibet|9|2
stepswood footsteps on a wood floor|footstep,wood|5|3
stepsgravel footsteps on gravel|footstep,gravel|5|3
stepswater footsteps in water|footstep,water,puddle|5|2
stepsmetal footsteps on metal|footstep,metal|5|2
stepsleaves footsteps in dry leaves|footstep,leaves,forest|5|2
stairs someone runs up stairs|stair,footstep|5|2
spaceship a spaceship flies past|spaceship,sci-fi,pass|5|3
robotvoice a robot beeps and talks|robot,beep|3|3
servo a robot arm moves|servo,motor,robot|2.5|3
scan a science fiction scanner|scan,sci-fi,beep|4|3
countdown countdown beeps|beep,countdown,timer|5|2
tickfast a clock ticks fast|tick,clock|5|2
""".strip().splitlines()
WANT = []
for r in L:
    a, w, s, n = r.split("|"); k, say = a.split(" ", 1); WANT.append((k, say, w.split(","), float(s), int(n)))

def get(p, f=None):
    for _ in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(B + p, headers={"User-Agent": "sound-pack"}), timeout=60).read()
            if f: open(f, "wb").write(b)
            return b
        except Exception: pass

def meta():
    M = {}
    for s in ("dev", "eval"):
        for k, v in json.loads(get(f"metadata/{s}_clips_info_FSD50K.json")).items():
            if "publicdomain/zero" in v.get("license", ""): M[k] = (s, v["title"], " ".join(v.get("tags", [])), v.get("uploader", ""))
    return M

def read(f):
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout, "f4").copy(); return x if len(x) > SR * .12 and np.abs(x).max() > .01 else None

def start(x): e = np.convolve(np.abs(x), np.ones(480) / 480, "same"); return max(0, int(np.argmax(e > e.max() * .12)) - int(.012 * SR))

def model():
    import torch
    from transformers import ClapModel, ClapProcessor
    N = "laion/clap-htsat-unfused"; return torch, ClapModel.from_pretrained(N).eval(), ClapProcessor.from_pretrained(N), lambda o: torch.nn.functional.normalize(o if torch.is_tensor(o) else o.pooler_output, dim=-1)

def part(i, n):
    M = meta(); K = sorted(M)[i::n]; torch, m, P, vec = model(); os.makedirs("w", exist_ok=True); ids, V, sec, loud = [], [], [], []; print("clips", len(K), flush=True)
    def one(k):
        f = f"w/{k}.wav"
        if not get(f"clips/{M[k][0]}/{k}.wav", f): return k, None
        x = read(f); os.remove(f); return k, x
    with torch.no_grad(), ThreadPoolExecutor(12) as X:
        for a in range(0, len(K), 48):
            G = [(k, x) for k, x in X.map(one, K[a:a + 48]) if x is not None]
            for b in range(0, len(G), 16):
                S = [x[start(x):][:10 * SR] for _, x in G[b:b + 16]]; S = [x / (np.abs(x).max() + 1e-9) * .9 for x in S]; v = vec(m.get_audio_features(**P(audio=S, sampling_rate=SR, return_tensors="pt"))).numpy(); V.append(v); ids += [k for k, _ in G[b:b + 16]]; sec += [len(x) / SR for _, x in G[b:b + 16]]
            if a % 480 == 0: print(a, flush=True)
    np.savez_compressed(f"ear{i}.npz", ids=np.array(ids), v=np.concatenate(V).astype("f2"), sec=np.array(sec)); print("heard", len(ids))

def pick():
    F = [np.load(f) for f in glob.glob("in/**/ear*.npz", recursive=True)]; ids = np.concatenate([f["ids"] for f in F]); V = np.concatenate([f["v"] for f in F]).astype("f4"); sec = np.concatenate([f["sec"] for f in F]); M = meta(); print("heard", len(ids), flush=True); torch, m, P, vec = model()
    BAD = ["a man speaking", "a song with melody and drums", "static noise and hiss, bad recording"]
    with torch.no_grad(): T = vec(m.get_text_features(**P(text=[w[1] for w in WANT] + BAD, return_tensors="pt", padding=True))).numpy()
    S = V @ T.T; bad = np.clip(S[:, len(WANT):].max(1), 0, 1); txt = [(M[k][1] + " " + M[k][2]).lower() for k in ids]; tit = [M[k][1].lower() for k in ids]; used, notes = set(), []; os.makedirs("pack", exist_ok=True)
    for j, (n, say, words, mx, many) in enumerate(WANT):
        hit = np.array([sum(w in t for w in words) for t in txt]); ht = np.array([any(w in t for w in words) for t in tit]); s = S[:, j] - .4 * bad + .05 * np.minimum(hit, 2) + .05 * ht
        if n.startswith("b_"): s = s - .3 * (sec < 4) - .1 * (sec < 7)
        c = 0
        for i in np.argsort(-s)[:40]:
            if c == many: break
            if ids[i] in used or not hit[i] or S[i, j] < .3: continue
            f = "t.wav"
            if not get(f"clips/{M[ids[i]][0]}/{ids[i]}.wav", f): continue
            x = read(f)
            if x is None: continue
            bed = n.startswith("b_"); a = 0 if bed else start(x); y = x[a:a + int(mx * SR)].copy(); L0 = len(y); k = min(L0 // 3, int(.25 * SR)) if L0 >= mx * SR * .98 else min(L0 // 4, int(.03 * SR))
            if k and not bed: y[-k:] *= np.linspace(1, 0, k)
            y = y / (np.abs(y).max() + 1e-9) * .9; y.astype("f4").tofile("t.raw"); c += 1; used.add(ids[i])
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "t.raw", "-ar", "44100", "-c:a", "libvorbis", "-q:a", "2" if bed else "4", f"pack/{n}{c}.ogg"], check=True); notes.append(dict(name=f"{n}{c}", fit=round(float(S[i, j]), 2), seconds=round(L0 / SR, 1), freesound=str(ids[i]), title=M[ids[i]][1], by=M[ids[i]][3]))
    json.dump(notes, open("pack/credits.json", "w"), indent=0); print(len(notes), "sounds of", sum(w[4] for w in WANT), sum(os.path.getsize("pack/" + f) for f in os.listdir("pack")) // 1024, "KB; none for", [w[0] for w in WANT if not any(x["name"].rstrip("0123456789") == w[0].rstrip("0123456789") for x in notes)])

if __name__ == "__main__": part(int(sys.argv[2]), int(sys.argv[3])) if sys.argv[1] == "part" else pick()

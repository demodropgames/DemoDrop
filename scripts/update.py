"""DemoDrop daily updater.

Collects free demos from Steam, Xbox and itch.io, downloads thumbnails,
removes demos that are gone, and writes demos.js for the website.

Run it from the repo's top folder:  python scripts/update.py
Hand-picked demos (with your own descriptions) live in picks.json.
"""
import io, json, os, re, time, html, datetime
import requests
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THUMBS = os.path.join(ROOT, "thumbs")
os.makedirs(THUMBS, exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DemoDropBot"

# ---------- settings you can change ----------
STEAM_PAGES = int(os.environ.get("STEAM_PAGES", 5))   # 100 demos per page from Steam's demo list
ITCH_PAGES = int(os.environ.get("ITCH_PAGES", 12))    # 36 demos per page from itch.io
XBOX_SEARCHES = ["demo", "demos", "free demo", "game demo", "demo version", "trial",
                 "demo edition", "demo racing", "demo horror", "demo puzzle", "demo rpg",
                 "demo lego", "demo adventure", "demo shooter", "demo strategy", "demo simulator",
                 "demo sports", "demo fighting", "demo platformer", "demo family", "demo indie",
                 "demo action", "demo survival", "demo co-op", "demo kids", "playable demo", "prologue demo"]
TRENDING = 12            # how many Steam demos get the "Trending" badge
MIN_DEMOS = int(os.environ.get("MIN_DEMOS", 50))  # if fewer are found, something broke: leave the site alone
# Words that keep a game off the site (adult or political content). Horror is allowed.
BLOCK_WORDS = r"romance|dating|lewd|nsfw|18\+|adult|sexy|erotic|waifu|girlfriend|boyfriend|\blove\b|seduc|kiss|harem|fetish|nude|lust|yandere|succubus|bdsm|onlyfans|naughty|spicy|beautiful women|five hearts|politic|socialis|communis|fascis|election|propaganda|parliament|desktop companion|gore|massacre"
HORROR_WORDS = r"horror|scary|spooky|creepy|haunt|terror|nightmare|scream|zombie|dread|jumpscare"
# ----------------------------------------------


def get(url, **kw):
    for attempt in range(4):
        try:
            r = S.get(url, timeout=30, **kw)
            if r.status_code == 429:
                time.sleep(20 * (attempt + 1)); continue
            return r
        except requests.RequestException:
            time.sleep(5)
    return None


def save_thumb(url, path, crop=False):
    """Download a picture and save it as a small JPG. Returns True if it worked."""
    if os.path.exists(path) and os.path.getsize(path) > 3000:
        return True
    r = get(url)
    if not r or r.status_code != 200:
        return False
    try:
        im = Image.open(io.BytesIO(r.content)); im.seek(0); im = im.convert("RGB")
        if crop:  # make wide pictures the same shape as Steam headers
            w, h = im.size; th = int(w * 215 / 460)
            if h > th:
                top = (h - th) // 2; im = im.crop((0, top, w, top + th))
        im.thumbnail((400, 400)); im.save(path, quality=72)
        return True
    except Exception:
        return False


def blocked(text):
    return re.search(BLOCK_WORDS, text.lower()) is not None


def steam_details(appid):
    """Returns the game's info, "GONE" if Steam says it no longer exists, or None if Steam didn't answer."""
    for attempt in range(4):
        r = get(f"https://store.steampowered.com/api/appdetails?appids={appid}&l=english&cc=us")
        time.sleep(1.6)  # Steam allows about 200 lookups per 5 minutes
        try:
            d = r.json()[str(appid)]
            return d["data"] if d.get("success") else "GONE"
        except Exception:
            time.sleep(30)  # Steam is busy; wait and try again
    return None


def steam_ok(x):
    """Rated for everyone, no mature content flags, and actually a game."""
    if str(x.get("required_age", "0")) not in ("0", ""):
        return False
    if (x.get("content_descriptors") or {}).get("ids"):
        return False
    genres = {g["description"] for g in x.get("genres", [])}
    if not genres or genres & {"Utilities", "Software", "Audio Production", "Video Production",
                               "Design & Illustration", "Animation & Modeling", "Photo Editing",
                               "Web Publishing", "Education", "Game Development"}:
        return False
    return True


def pick_genre(genres, text):
    text = text.lower()
    if re.search(HORROR_WORDS, text) and "cozy" not in text:
        return "Horror"
    g = next((m for m in ["Racing", "Sports", "RPG", "Strategy", "Simulation", "Action",
                          "Adventure", "Casual", "Indie"] if m in genres), "Indie")
    if "deck" in text and g == "Strategy": g = "Card game"
    if re.search(r"roguel", text) and g in ("Action", "Indie"): g = "Roguelike"
    if re.search(r"puzzle", text) and g in ("Casual", "Indie", "Adventure"): g = "Puzzle"
    if re.search(r"city builder|automat|factory|build.*(town|city|kingdom)", text) and g in ("Simulation", "Strategy", "Casual", "Indie"): g = "Building"
    if re.search(r"cozy|relax", text) and g in ("Casual", "Indie", "Simulation"): g = "Cozy"
    return g


def clean_title(t):
    t = html.unescape(t)
    t = re.sub(r"\s*[-–:]?\s*\(?(Summer )?(Free )?(Demo\(n\)|Demo|DEMO|Free Trial|Trial)\b.*$", "", t)
    return t.strip(" -–:®™[]()") or t


# ---------------- Steam ----------------
def steam():
    out, seen = [], set()
    picks = json.load(open(os.path.join(ROOT, "picks.json")))
    for p in picks["picks"]:  # hand picks: keep only if still on Steam
        x = steam_details(p["id"])
        if x == "GONE":
            print("  removed (gone from Steam):", p["t"]); continue
        if not x:  # Steam didn't answer: keep the demo with its old picture
            path = f"thumbs/{p['id']}.jpg"
            if os.path.exists(os.path.join(ROOT, path)):
                out.append({**p, "pick": 1, "p": ["steam"], "img": path, "url": f"https://store.steampowered.com/app/{p['id']}/"}); seen.add(p["id"])
            continue
        path = f"thumbs/{p['id']}.jpg"
        if save_thumb(x["header_image"], os.path.join(ROOT, path)):
            out.append({**p, "pick": 1, "p": ["steam"], "img": path, "url": f"https://store.steampowered.com/app/{p['id']}/"})
            seen.add(p["id"]); seen.add(x.get("fullgame", {}).get("appid"))
    ids = []
    for page in range(STEAM_PAGES):
        r = get("https://store.steampowered.com/search/results/", params={
            "query": "", "start": page * 100, "count": 100, "category1": 10,
            "supportedlang": "english", "ndl": 1, "infinite": 1, "cc": "us", "l": "english"})
        if r and r.ok:
            ids += [int(i) for i in re.findall(r'data-ds-appid="(\d+)"', r.json().get("results_html", ""))]
    pick_names = [p["t"].lower() for p in picks["picks"]]
    hot = 0
    for appid in ids:
        if appid in seen: continue
        seen.add(appid)
        x = steam_details(appid)
        if not isinstance(x, dict) or not steam_ok(x): continue
        name = html.unescape(x["name"]); short = x.get("short_description", "")
        if blocked(name + " " + short): continue
        if not re.fullmatch(r"[\x20-\x7e’'–—&!:.,?()-]+", name): continue  # English titles only
        title = clean_title(name)
        if any(n in title.lower() for n in pick_names): continue
        path = f"thumbs/{appid}.jpg"
        if not save_thumb(x["header_image"], os.path.join(ROOT, path)): continue
        genres = [g["description"] for g in x.get("genres", [])]
        dev = html.unescape((x.get("developers") or [""])[0])
        e = {"t": title, "id": appid, "g": pick_genre(genres, name + " " + short), "p": ["steam"],
             "tags": [g for g in genres if g not in ("Indie", "Free To Play")][:3],
             "d": f"A free demo by {dev}." if dev else "A free demo on Steam.",
             "img": path, "url": f"https://store.steampowered.com/app/{appid}/"}
        if hot < TRENDING: e["hot"] = 1; hot += 1
        out.append(e)
    print("Steam:", len(out))
    return out, picks.get("featured")


# ---------------- itch.io ----------------
def itch():
    out, seen = [], set()
    grab = lambda pat, c: (lambda m: html.unescape(m.group(1)).strip() if m else "")(re.search(pat, c, re.S))
    gmap = {"Platformer": "Action", "Shooter": "Action", "Role Playing": "RPG", "Survival": "Action",
            "Action": "Action", "Adventure": "Adventure", "Puzzle": "Puzzle", "Strategy": "Strategy",
            "Simulation": "Simulation", "Racing": "Racing", "Sports": "Sports"}
    for page in range(1, ITCH_PAGES + 1):
        time.sleep(10)  # itch.io slows down fast visitors
        r = get(f"https://itch.io/games/has-demo?page={page}&format=json")
        try: content = r.json()["content"]
        except Exception: print("  itch.io page", page, "skipped"); continue
        for c in re.split(r'(?=<div[^>]*class="game_cell has_cover)', content)[1:]:
            gid = grab(r'data-game_id="(\d+)"', c)
            if not gid or gid in seen: continue
            seen.add(gid)
            a = re.search(r'<a[^>]*class="thumb_link game_link"[^>]*>', c)
            url = grab(r'href="([^"]+)"', a.group(0)) if a else ""
            t = grab(r'<a[^>]*class="title game_link"[^>]*>(.*?)</a>', c)
            text = grab(r'<div[^>]*class="game_text"[^>]*>(.*?)</div>', c)
            genre = grab(r'<div class="game_genre">(.*?)</div>', c)
            img = grab(r'data-lazy_src="([^"]+)"', c)
            dev = grab(r'<div class="game_author"><a[^>]*>(.*?)</a>', c)
            if genre in ("Visual Novel", "Interactive Fiction") or blocked(t + " " + text): continue
            if re.search(r"\[?full( game)?\]?", t, re.I) or not img or not url.startswith("https://"): continue
            g = "Horror" if re.search(HORROR_WORDS, (t + " " + text).lower()) else gmap.get(genre, "Indie")
            path = f"thumbs/itch_{gid}.jpg"
            if not save_thumb(img, os.path.join(ROOT, path)): continue
            out.append({"t": re.sub(r"\s*[\[(](demo|free demo|early access)[\])]\s*", "", t, flags=re.I).strip(),
                        "id": "itch" + gid, "g": g, "p": ["itch"],
                        "d": f"A free demo on itch.io by {dev}." if dev else "A free demo on itch.io.",
                        "img": path, "url": url, "btn": "Get demo on itch.io"})
    print("itch.io:", len(out))
    return out


# ---------------- Xbox ----------------
def xbox():
    found = {}
    for q in XBOX_SEARCHES[:int(os.environ.get("XBOX_SEARCHES", len(XBOX_SEARCHES)))]:
        time.sleep(2)
        r = get("https://www.xbox.com/en-US/search/results/games", params={"q": q})
        try:
            s = r.text; j = s.index("{", s.index("window.__PRELOADED_STATE__"))
            d, _ = json.JSONDecoder().raw_decode(s[j:])
            ps = d["core2"]["products"]["productSummaries"]
        except Exception:
            print("  Xbox search skipped:", q); continue
        for k, v in ps.items():
            t = v.get("title", "")
            if k in found or not re.search(r"\b(demo|trial)\b", t, re.I): continue
            pr = ((v.get("specificPrices") or {}).get("purchaseable") or [{}])[0]
            if pr.get("listPrice", 0) != 0: continue
            found[k] = v
    gm = [("Racing & flying", "Racing"), ("Role playing", "RPG"), ("Puzzle & trivia", "Puzzle"),
          ("Strategy", "Strategy"), ("Sports", "Sports"), ("Simulation", "Simulation"), ("Fighting", "Action"),
          ("Shooter", "Action"), ("Platformer", "Action"), ("Music", "Action"),
          ("Action & adventure", "Adventure"), ("Family & kids", "Adventure")]
    out, names = [], set()
    for k, v in found.items():
        cr = v.get("contentRating") or {}
        if (cr.get("ratingAge") or 0) >= 17: continue  # skip Mature 17+
        t = clean_title(v["title"])
        if t.lower() in names or blocked(t): continue
        imgs = v.get("images") or {}
        u = next((imgs[key]["url"] for key in ["superHeroArt", "titledHeroArt", "boxArt", "poster"]
                  if (imgs.get(key) or {}).get("url")), None)
        if not u: continue
        path = f"thumbs/xbox_{k}.jpg"
        if not save_thumb(u + ("&" if "?" in u else "?") + "w=480", os.path.join(ROOT, path), crop=True): continue
        names.add(t.lower())
        cats = v.get("categories", [])
        g = "Horror" if re.search(HORROR_WORDS, t.lower()) else next((b for a, b in gm if a in cats), "Action")
        rating = (cr.get("rating") or "").title()
        out.append({"t": t, "id": "xb" + k, "g": g, "p": ["xbox"],
                    "d": f"A free demo on the Xbox store. Rated {rating}." if rating else "A free demo on the Xbox store.",
                    "img": path, "url": f"https://www.xbox.com/en-US/games/store/p/{k}", "btn": "Get demo on Xbox"})
    print("Xbox:", len(out))
    return out


def load_previous():
    """Read yesterday's list from demos.js, if there is one."""
    try:
        txt = open(os.path.join(ROOT, "demos.js"), encoding="utf-8").read()
        return json.loads(re.search(r"window\.DEMOS=(.*);\n", txt).group(1))
    except Exception:
        return []


def still_works(d):
    """Check a demo that wasn't in today's store lists. True = keep it."""
    store = d["p"][0]
    if store == "steam":
        x = steam_details(d["id"])
        if x == "GONE": return False
        return x is None or steam_ok(x)  # no answer from Steam: keep it for now
    r = get(d["url"], allow_redirects=True)
    time.sleep(1)
    if r is None: return True
    if r.status_code in (404, 410): return False
    if store == "itch" and r.ok and "demo" not in r.text.lower(): return False  # demo was taken down
    return True


def main():
    previous = load_previous()
    steam_list, featured = steam()
    fresh = steam_list + itch() + xbox()
    if not [d for d in fresh if not d.get("pick")]:
        raise SystemExit("Couldn't reach any of the stores today, so the site was left unchanged.")
    seen = {str(d["id"]) for d in fresh}
    kept = removed = 0
    old_ones = []
    for d in previous:
        if str(d["id"]) in seen or d.get("pick") or blocked(d.get("t", "")): continue
        seen.add(str(d["id"]))
        if not os.path.exists(os.path.join(ROOT, d["img"])): continue
        if still_works(d):
            d.pop("hot", None); old_ones.append(d); kept += 1
        else:
            removed += 1; print("  removed (no longer works):", d["t"])
    print(f"Kept {kept} demos from before, removed {removed} that stopped working.")
    order = {"steam": 0, "itch": 1, "xbox": 2}
    all_demos = sorted(fresh + old_ones, key=lambda d: order.get(d["p"][0], 3))  # stable: new ones stay first
    if len(all_demos) < MIN_DEMOS:
        raise SystemExit("Too few demos found; something went wrong, so the site was left unchanged.")
    # delete thumbnails nobody uses anymore
    used = {os.path.basename(d["img"]) for d in all_demos}
    for f in os.listdir(THUMBS):
        if f not in used: os.remove(os.path.join(THUMBS, f))
    today = datetime.date.today().isoformat()
    with open(os.path.join(ROOT, "demos.js"), "w", encoding="utf-8") as f:
        f.write("// Made automatically by scripts/update.py. Don't edit by hand: change picks.json instead.\n")
        f.write(f"window.DEMOS_UPDATED={json.dumps(today)};\n")
        f.write(f"window.DEMOS_FEATURED={json.dumps(featured)};\n")
        f.write("window.DEMOS=" + json.dumps(all_demos, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("Total:", len(all_demos), "demos, updated", today)


if __name__ == "__main__":
    main()

"""Adds a demo that a developer sent in with the "List your demo" form.

GitHub runs this when someone opens a "[Demo]" issue. It reads the link from
the issue, checks that it is a real, safe demo on Steam or itch.io, and adds
it to demos.js. The message for the developer is written to result.md.
"""
import html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from update import (ROOT, get, save_thumb, blocked, steam_details, steam_ok,
                    pick_genre, clean_title, load_previous, HORROR_WORDS)

RESULT = os.path.join(ROOT, "result.md")


def done(msg, added=False):
    open(RESULT, "w", encoding="utf-8").write(msg)
    print(msg)
    sys.exit(0 if added else 3)


def steam_entry(appid):
    x = steam_details(appid)
    if not isinstance(x, dict):
        done("We couldn't find that game on Steam. Please check the link and try again.")
    if x.get("type") != "demo":  # a full game's page: use its demo
        demos = x.get("demos") or []
        if not demos:
            done("That Steam game doesn't have a demo yet. DemoDrop only lists games with a free demo.")
        appid = demos[0]["appid"]
        x = steam_details(appid)
        if not isinstance(x, dict):
            done("Steam didn't answer about the demo. Please try again later.")
    name = html.unescape(x["name"]); short = x.get("short_description", "")
    if not steam_ok(x) or blocked(name + " " + short):
        done("Sorry, this demo can't be listed. DemoDrop only lists games that are OK for all ages.")
    path = f"thumbs/{appid}.jpg"
    if not save_thumb(x["header_image"], os.path.join(ROOT, path)):
        done("We couldn't load the game's picture from Steam. Please try again later.")
    genres = [g["description"] for g in x.get("genres", [])]
    dev = html.unescape((x.get("developers") or [""])[0])
    return {"t": clean_title(name), "id": appid, "g": pick_genre(genres, name + " " + short), "p": ["steam"],
            "tags": [g for g in genres if g not in ("Indie", "Free To Play")][:3],
            "d": f"A free demo by {dev.rstrip('.')}." if dev else "A free demo on Steam.",
            "img": path, "url": f"https://store.steampowered.com/app/{appid}/"}


def itch_entry(url):
    r = get(url)
    if not r or not r.ok:
        done("We couldn't open that itch.io page. Please check the link and try again.")
    page = r.text
    metas = {}
    for tag in re.findall(r"<meta\b[^>]*>", page):
        k = re.search(r'(?:property|name)="([^"]+)"', tag); v = re.search(r'content="([^"]*)"', tag)
        if k and v: metas.setdefault(k.group(1), html.unescape(v.group(1)).strip())
    t = metas.get("og:title") or metas.get("twitter:title", "")
    t = re.sub(r"\s+by\s+[^,]+$", "", t)  # "Game by Studio" -> "Game"
    desc, img = metas.get("og:description", ""), metas.get("og:image", "")
    gid = re.search(r'game_id="(\d+)"', page) or re.search(r'"id":(\d+)', page)
    if not t or not img or not gid:
        done("That doesn't look like an itch.io game page. Please send the page for your game.")
    if "demo" not in page.lower():
        done("We couldn't find a demo on that itch.io page. Add the word \"demo\" to your download or page, then try again.")
    if blocked(t + " " + desc) or re.search(r"adult content|nsfw", page, re.I):
        done("Sorry, this demo can't be listed. DemoDrop only lists games that are OK for all ages.")
    gid = gid.group(1)
    path = f"thumbs/itch_{gid}.jpg"
    if not save_thumb(img, os.path.join(ROOT, path), crop=True):
        done("We couldn't load the game's picture from itch.io. Please try again later.")
    dev = re.match(r"https://([a-z0-9-]+)\.itch\.io/", url).group(1)
    t = re.sub(r"\s*[\[(](demo|free demo|early access)[\])]\s*", "", t, flags=re.I).strip()
    return {"t": t, "id": "itch" + gid, "g": "Horror" if re.search(HORROR_WORDS, (t + " " + desc).lower()) else "Indie",
            "p": ["itch"], "d": f"A free demo on itch.io by {dev}.", "img": path, "url": url,
            "btn": "Get demo on itch.io"}


def main():
    body = os.environ.get("ISSUE_BODY", "")
    steam = re.search(r"https?://store\.steampowered\.com/app/(\d+)", body)
    itch = re.search(r"https?://([a-z0-9-]+)\.itch\.io/([a-z0-9_-]+)", body, re.I)
    if steam:
        e = steam_entry(int(steam.group(1)))
    elif itch:
        e = itch_entry(f"https://{itch.group(1).lower()}.itch.io/{itch.group(2)}")
    else:
        done("Please send a link to your game's Steam page or itch.io page. Other stores aren't supported yet.")

    demos = load_previous()
    if not demos:
        done("Something went wrong on our side. Please try again later.")
    if any(str(d["id"]) == str(e["id"]) or d["url"] == e["url"] for d in demos):
        done(f"Good news: **{e['t']}** is already on DemoDrop! https://demodropgames.com", added=True)
    store = e["p"][0]
    at = next((i for i, d in enumerate(demos) if d["p"][0] == store), len(demos))
    demos.insert(at, e)  # newest at the top of its store's list

    txt = open(os.path.join(ROOT, "demos.js"), encoding="utf-8").read()
    txt = re.sub(r"window\.DEMOS=.*;\n", lambda _: "window.DEMOS=" + json.dumps(
        demos, ensure_ascii=False, separators=(",", ":")) + ";\n", txt)
    open(os.path.join(ROOT, "demos.js"), "w", encoding="utf-8").write(txt)
    done(f"Thanks! **{e['t']}** is now listed on DemoDrop for free. It will show up on "
         "https://demodropgames.com in a minute or two.\n\nWant more players? "
         "A Featured week puts your demo at the top of the homepage: https://demodropgames.com/#devs", added=True)


if __name__ == "__main__":
    main()

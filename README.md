# DemoDrop

Every free game demo, in one place.

## How it works

- `index.html` is the website.
- `demos.js` holds the list of demos. **Don't edit it by hand.** It gets rebuilt every day.
- `thumbs/` holds the game pictures.
- `scripts/update.py` is the program that finds demos on Steam, Xbox and itch.io, removes ones that are gone, and downloads new pictures.
- `.github/workflows/update.yml` tells GitHub to run that program every day and save the changes.
- `picks.json` is your hand-picked list. Demos here always show up first, with your own descriptions. Change `featured` to pick the demo shown at the top of the page.

## Update right now

Go to the **Actions** tab → **Update demos** → **Run workflow**.

## What happens every day

1. New demos from Steam, Xbox and itch.io are added.
2. Demos from before are kept as long as their store page still works.
3. Demos whose page is gone (or whose demo was taken down) are removed.
4. If no store can be reached, nothing changes and the run shows a red X. GitHub emails you when that happens. One bad day is normal; if it fails several days in a row, a store probably changed its website.

## Change settings

Open `scripts/update.py` and look at the "settings you can change" section near the top:
how many pages to check on each store, how many demos get the Trending badge, and which words keep a game off the site.

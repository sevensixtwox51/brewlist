# README screenshots

The pictures in `screenshots/` are taken from a copy of the app that runs on a made-up collection, so nothing of anyone's
real collection or decks ends up in the public repo.

```bash
scripts/screenshots/setup.sh            # about a minute and a half: builds the sandbox in /tmp/brewlist-shots, starts it on port 5053
node /tmp/brewlist-shots/shoot.mjs      # every picture, in a few minutes; they land in /tmp/brewlist-shots/out/shots
lsof -ti tcp:5053 | xargs kill          # stop the sandbox (never `pkill -f app.py`: it can hit your own server)
```

* `sample/collection.csv` is a ManaBox-format collection of 1,440 cheap cards picked from public card data.
* `sample/projects/` are saved decks to show: two brews and two comparisons (the comparison pages themselves are made again
  from the public Archidekt decks while shooting, so that needs the network).
* `sample/commander_scores.json` is what the app's commander scoring made of that collection.
* The sandbox links to the public caches in your `data/` folder (card database, EDHREC, printings, images, combos) and never
  to your `collection.csv`, projects or scores.
* `shoot.mjs` takes pictures by name (`node shoot.mjs decks analyze`); read each one before copying it into `screenshots/`.
  It needs node 22 or newer and Chrome.

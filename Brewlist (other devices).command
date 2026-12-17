#!/bin/bash
# Double-click to launch Brewlist so other devices on your Wi-Fi can open it too (a phone, a tablet, another computer).
# It opens in your browser here as usual, and this Terminal window prints the addresses to type on the other device.
# Closing this window (or the "Shut Down" button in the page) stops it.
#
# While it is open, anyone on your network can reach Brewlist, so it asks you for a password to require. Press Enter to use none
# (only on a network you trust). To skip the question, put a line like  BREWLIST_PASSWORD=something  in a file called
# brewlist.local.env next to this one (it is not committed to git).
cd "$(dirname "$0")"
if [ -f brewlist.local.env ]; then set -a; . ./brewlist.local.env; set +a; fi
if [ -z "${BREWLIST_PASSWORD+x}" ]; then
  read -r -s -p "Password to ask other devices for (Enter for none): " BREWLIST_PASSWORD
  echo
fi
export BREWLIST_PASSWORD
export HOST=0.0.0.0
python3 app.py

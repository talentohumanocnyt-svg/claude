import json, urllib.parse, requests
C = {
 "energia": ["Volatile Reaction", "Movement Proposition", "Itty Bitty 8 Bit", "Funkorama", "Cipher", "Raving Energy", "Ouroboros", "Pixel Peeker Polka - faster", "Sneaky Snitch", "Run Amok", "Life of Riley", "Fearless First"],
 "epica": ["Five Armies", "Clash Defiant", "Heroic Age", "Prelude and Action", "Achaidh Cheide", "Curse of the Scarab", "Desert City", "Tempting Secrets", "Crusade", "Killers", "Crossing the Chasm", "Rites"],
 "misterio": ["Darkest Child", "Ghost Story", "Unseen Horrors", "Long Note Four", "Dark Times", "Hiding Your Reality", "Gathering Darkness", "Lightless Dawn", "Ossuary 6 - Air", "Ice Demon", "Echoes of Time", "Mystery Bazaar"],
 "tension": ["Hidden Agenda", "Mistake the Getaway", "Spy Glass", "Investigations", "The Descent", "Interloper", "Night on the Docks - Sax", "Dangerous", "Hitman", "Anxiety"],
 "lofi": ["Wallpaper", "Lobby Time", "Local Forecast - Elevator", "Easy Lemon", "Carefree", "Airport Lounge", "Bossa Antigua", "Smooth Lovin", "Dreamer", "Chill Wave"],
}
ok = {}
for m, ls in C.items():
    for t in ls:
        u = "https://incompetech.com/music/royalty-free/mp3-royaltyfree/" + urllib.parse.quote(t) + ".mp3"
        try:
            r = requests.head(u, timeout=20, allow_redirects=True)
            print("MUSICA", r.status_code, r.headers.get("content-type"), r.headers.get("content-length"), m, t, flush=True)
            if r.status_code == 200 and "audio" in (r.headers.get("content-type") or ""):
                ok.setdefault(m, []).append(t)
        except Exception as e:
            print("MUSICA ERR", m, t, e)
print("RESULTADO", json.dumps(ok))

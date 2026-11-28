"""Optional: download real dish photos (best effort) into static/images/<slug>.jpg. They override the illustrations.
Run with internet:  python fetch_images.py   -- review the results; delete any photo that looks wrong."""
import os, urllib.request
import app
for m in app.MENU:
    dest = f"static/images/{app.slug(m)}.jpg"
    for url in app.commons_urls(m):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "VocalDine/1.0 (hackathon prototype)"})
            open(dest, "wb").write(urllib.request.urlopen(req, timeout=20).read()); print("OK  ", m["name"], "<-", url); break
        except Exception as e: print("miss", url.split("/")[-1][:40], e)
    else: print("NONE", m["name"], "- keeping illustration; or add your own photo as", dest)

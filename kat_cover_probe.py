import os, re, glob, requests, cover_fetch as CF
UA = {"User-Agent": "Norbert Stahl norbert@loop.local"}
for accn, tk in (("0000096289-14-000005", "RSH"), ("0001271024-16-000035", "LNKD"), ("0000865436-16-000366", "WFM")):
    p32 = glob.glob(os.path.join("raw", "cover32k", accn + "_*"))[0]
    t32 = CF.to_text(open(p32, "rb").read())
    url = [l for l in open(p32 + ".url").read().split()] if os.path.exists(p32 + ".url") else None
    full_p = p32.replace("cover32k", "cover_full_kat")
    if not os.path.exists(full_p):
        import sqlite3
        u = sqlite3.connect("spine.db").execute("SELECT url FROM cover_ticker WHERE accn=?", (accn,)).fetchone()[0]
        os.makedirs(os.path.dirname(full_p), exist_ok=True)
        open(full_p, "wb").write(requests.get(u, headers=UA, timeout=60).content)
    raw = open(full_p, "rb").read()
    t = CF.to_text(raw)
    i = t.find(tk)
    print(accn, tk, "32KB text chars", len(t32), "| ticker in 32KB text:", tk in t32, "| full doc bytes", len(raw), "text chars", len(t),
          "| first occurrence at text char", i, "| byte offset in HTML", raw.find(tk.encode()))
    print("   parser on full doc:", CF.parse(t))
    print("   context:", t[max(0, i - 150): i + 60] if i >= 0 else None)

# -*- coding: utf-8 -*-
"""borsapy_bridge testi (ağ gerekmez): sahte borsapy modülüyle mum/sayfalama/sembol/canlı tik akışını dener.
Çalıştır:  python tests/test_borsapy_bridge.py"""
import sys, os, time
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); sys.path.insert(0,os.path.join(HERE,'..'))
import tempfile; os.environ["PINECHART_HOME"]=tempfile.mkdtemp()
import fake_borsapy, borsapy_bridge as bb
B=bb.BRIDGE
# split_symbol
for s,e in [("thyao",("THYAO","equities")),("XU100",("XU100","indices")),("usdtry",("USDTRY","fx")),("BTCTRY",("BTCTRY","crypto")),("garan.is",("GARAN","equities")),("idx:XBANK",("XBANK","indices")),("XAUUSD",("XAUUSD","fx"))]:
    assert bb.split_symbol(s)==e,(s,bb.split_symbol(s))
print("split ok")
# bars all tfs
for tf in ["1m","3m","5m","15m","30m","1h","2h","4h","1d","1w","1M","3M"]:
    r=B.bars("THYAO",tf,count=100)
    assert len(r["t"])>=20 and r["t"]==sorted(r["t"]) and len(set(r["t"]))==len(r["t"]),tf
    assert all(len(r[k])==len(r["t"]) for k in "ohlcv")
    print(tf,len(r["t"]),r["source"], r["q"])
# paging back with before
r=B.bars("THYAO","5m",count=300)
t0=r["t"][0]; tot=len(r["t"]); pages=0
while True:
    p=B.bars("THYAO","5m",count=300,before=t0)
    if not p["t"]: assert p.get("end"); break
    assert p["t"][-1]<t0
    t0=p["t"][0]; tot+=len(p["t"]); pages+=1
    if pages>50: break
print("paged 5m total",tot,"pages",pages,"hist req",B._hist[("THYAO","5m")]["req"],"full",B._hist[("THYAO","5m")]["full"])
# span
sp=B.bars_span("GARAN","1d",total=1500)
print("span 1d",len(sp["t"]),sp["pages"])
# bad symbol
try: B.bars("BAD","1d"); print("NO ERR")
except bb.BridgeError as e: print("err ok",e.status,e.msg)
# symbols
d=B.symbols(); from collections import Counter
print(Counter(e["t"] for e in d["items"]), [e for e in d["items"] if e["s"]=="S001"][0])
# stream + live bar + quotes
B.start("THYAO")
assert B._live()
sub=B.subscribe("THYAO","1m")
B.bars("THYAO","1m",count=50)
B.stream.push("THYAO",111.0,5000); B.stream.push("THYAO",112.0,5300)
evs=[]
while not sub.q.empty(): evs.append(sub.q.get())
print("live events",len(evs), evs[-1] if evs else None)
print("quotes",B.quotes(["THYAO","XU100","USDTRY"]))
time.sleep(0.6); print("quotes2",B.quotes(["THYAO","USDTRY"]))
qs=B.quote_subscribe(["THYAO"]); B.stream.push("THYAO",113.0,5400); print("dirty",qs.take()); 
print("status",B.status()["state"],B.status().get("message"))
B.set_background(True); B.set_alarm_symbols(["THYAO"],True); print("bg subs",B.stream.subs)
B.set_background(False); B.stop(); print("stopped",B.status()["state"])

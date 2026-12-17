import types, datetime as dt, math, threading, time
import pandas as pd
CALLS=[]
def _gen(interval, start, total_hist_days=4000):
    now=dt.datetime.now()
    mins={"1m":1,"5m":5,"15m":15,"30m":30,"1h":60,"4h":240}.get(interval)
    rows=[]
    if mins is None:  # daily
        days=(now-start).days
        d=now.replace(hour=0,minute=0,second=0,microsecond=0)
        n=min(days, 3000)
        dates=[]
        x=d
        while len(dates)<n:
            if x.weekday()<5: dates.append(x)
            x-=dt.timedelta(days=1)
        dates.reverse()
        idx=[pd.Timestamp(t).tz_localize("Europe/Istanbul") for t in dates]
    else:
        nb=int(((now-start).days*510)/mins)
        nb=max(nb,10)
        # generate last nb bars on session grid 10:00-18:00
        ts=[]; x=now.replace(second=0,microsecond=0)
        x=x.replace(hour=17,minute=59)
        while len(ts)<nb:
            if x.weekday()<5 and 10<=x.hour<18:
                ts.append(x - dt.timedelta(minutes=(x.hour*60+x.minute)%mins)) if False else ts.append(x.replace(minute=(x.minute//mins*mins) if mins<60 else 0) if mins<60 else x.replace(minute=0))
            x-=dt.timedelta(minutes=mins if mins<=60 else 60)
        ts=sorted(set(ts))[-nb:]
        idx=[pd.Timestamp(t).tz_localize("Europe/Istanbul") for t in ts]
    keep=[i for i,t in enumerate(idx) if t.tz_localize(None)>=start]
    idx=[idx[i] for i in keep]
    df=pd.DataFrame({"Open":[100+i%7 for i in range(len(idx))],"High":[105+i%7 for i in range(len(idx))],
                     "Low":[95+i%7 for i in range(len(idx))],"Close":[101+i%7 for i in range(len(idx))],"Volume":[1000.0]*len(idx)},index=idx)
    return df
class _H:
    def __init__(s,sym): s.symbol=sym
    def history(s, period="1mo", interval="1d", start=None, end=None, **k):
        CALLS.append((s.symbol,interval,start)); 
        if s.symbol=="BAD": raise RuntimeError("TickerNotFoundError")
        return _gen(interval,start or dt.datetime.now()-dt.timedelta(days=30))
class Ticker(_H): pass
class FX(_H): pass
class Crypto(_H): pass
class Index(_H):
    @property
    def components(s):
        n={"XU030":30,"XU050":50,"XU100":100,"XUTUM":120}[s.symbol]
        return [{"symbol":"S%03d"%i,"name":"Sirket %d"%i} for i in range(n)]
    @property
    def component_symbols(s): return [c["symbol"] for c in s.components]
def indices(detailed=False): return [{"symbol":"XU100","name":"BIST 100","count":100},{"symbol":"XBANK","name":"BIST Banka","count":10}]
def get_tradingview_auth(): return None
class TradingViewStream:
    def __init__(s): s.q={}; s.cbs=[]; s.on=False; s.subs=set()
    def on_any_quote(s,cb): s.cbs.append(cb)
    def connect(s,timeout=10): s.on=True; return True
    @property
    def is_connected(s): return s.on
    def subscribe(s,sym,exchange="BIST"): s.subs.add(sym)
    def unsubscribe(s,sym,exchange="BIST"): s.subs.discard(sym)
    def get_quote(s,sym): return s.q.get(sym)
    def disconnect(s): s.on=False
    def push(s,sym,last,vol):
        q={"symbol":sym,"last":last,"volume":vol,"prev_close":99.0,"bid":last-.01,"ask":last+.01,"timestamp":time.time()+86400}
        s.q[sym]=q
        for cb in s.cbs: cb(sym,q)
m=types.ModuleType("borsapy")
for n in ("Ticker","FX","Crypto","Index","indices","get_tradingview_auth","TradingViewStream"): setattr(m,n,globals()[n])
m.CALLS=CALLS
import sys; sys.modules["borsapy"]=m

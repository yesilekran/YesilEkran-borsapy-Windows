# -*- coding: utf-8 -*-
"""
YeşilEkran-borsapy <-> borsapy köprüsü
=============================
Önceki `matriks_bridge.py` ile AYNI arayüzü sunar (BRIDGE, BridgeError, split_symbol, locate ...), bu yüzden
pinechart_server.py / alarm_watcher.py ve YesilEkran-borsapy.html'in API uçları (/api/matriks/...) değişmeden çalışır.
Tek fark veri kaynağıdır: Matriks (Ziraat) yerine https://github.com/saidsurucu/borsapy (TradingView tabanlı).

  * Giriş / oturum / captcha / SMS YOKTUR.
  * Geçmiş mumlar : bp.Ticker / bp.Index / bp.FX / bp.Crypto  .history(start=..., interval=...)
  * Canlı fiyat   : bp.TradingViewStream (WebSocket). Tikler her zaman dilimi için canlı mumlara dönüştürülür.
  * Zaman dilimleri: 1m 3m 5m 15m 30m 1h 2h 4h 1d 1w 1M 3M  (3m/2h/1w/1M/3M taban mumlardan toplanır).
  * Varsayılan olarak BIST verisi TradingView'de ~15 dk GECİKMELİDİR. Gerçek zamanlı için TradingView hesabı +
    BIST veri paketi gerekir; çerezleri şu iki yoldan birine koyun:
        - ortam değişkenleri  BORSAPY_TV_SESSION  ve  BORSAPY_TV_SESSION_SIGN
        - uygulama klasöründe  tradingview_auth.json   {"session": "...", "session_sign": "..."}
  * Canlı tik akışı yalnızca BIST hisse/endeksleri için vardır. Döviz/emtia/kripto grafikleri geçmiş veriden
    yüklenir ve her yeniden yüklemede güncellenir (tik akışı yok).

Ortam değişkenleri (isteğe bağlı):
    BORSAPY_MAX_BARS   bir sembol/taban için en fazla çekilecek mum (varsayılan 4000)
    BORSAPY_BARS_TTL   "en son mumlar" önbellek süresi sn (varsayılan 25)
"""
import bisect
import calendar  # noqa: F401  (eski modülle uyum)
import datetime as _dt
import json
import math
import os
import queue
import re
import sys
import threading
import time


def app_dir():
    """Kalıcı uygulama klasörü: Android'de PINECHART_HOME, exe olarak çalışırken exe'nin yanı, aksi halde bu dosyanın klasörü."""
    h = os.environ.get("PINECHART_HOME")
    if h:
        return h
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


IST_MS = 3 * 3600 * 1000          # İstanbul = UTC+3 (DST yok)
DAY_MS = 86400000
EPOCH = _dt.date(1970, 1, 1)
BASE_DIR = app_dir()

TF_SECS = {"1m": 60, "3m": 180, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "2h": 7200, "4h": 14400}
# arayüz zaman dilimi -> borsapy'den çekilecek taban aralık
BASE_FOR = {"1m": "1m", "3m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1h": "1h", "2h": "1h", "4h": "4h",
            "1d": "1d", "1w": "1d", "1M": "1d", "3M": "1d"}
RATIO = {"1m": 1, "3m": 3, "5m": 1, "15m": 1, "30m": 1, "1h": 1, "2h": 2, "4h": 1, "1d": 1, "1w": 1, "1M": 1, "3M": 1}
BASE_MIN = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240}
SESSION_MIN = 510                 # borsapy'nin gün başına işlem dakikası varsayımı (09:30-18:00)
DPB = {"1d": 1.5, "1w": 7.0, "1M": 31.0, "3M": 93.0}      # tf mumu başına takvim günü (kaba)

MAX_BARS = int(os.environ.get("BORSAPY_MAX_BARS", "4000") or 4000)
BARS_TTL = float(os.environ.get("BORSAPY_BARS_TTL", "25") or 25)
MAX_WATCH = 400                   # aynı anda canlı abone olunabilecek en çok sembol (TradingView sınırı için güvenli)
RECENT_KEEP = 8
WATCH_TTL = 40

# Döviz / emtia: uygulama kodu -> borsapy FX kodu
FX_MAP = {
    "USDTRY": "USD", "EURTRY": "EUR", "GBPTRY": "GBP", "CHFTRY": "CHF", "JPYTRY": "JPY", "CADTRY": "CAD", "AUDTRY": "AUD",
    "XAUUSD": "XAU", "XAGUSD": "XAG", "XPTUSD": "XPT", "XPDUSD": "XPD", "BRENT": "BRENT", "WTIUSD": "WTI",
    "GRAMALTIN": "gram-altin", "CEYREKALTIN": "ceyrek-altin", "YARIMALTIN": "yarim-altin", "TAMALTIN": "tam-altin",
    "CUMHURIYETALTIN": "cumhuriyet-altin", "ATAALTIN": "ata-altin", "GRAMGUMUS": "gram-gumus", "GRAMPLATIN": "gram-platin",
}
FX_NAMES = {
    "USDTRY": "ABD Doları / Türk Lirası", "EURTRY": "Euro / Türk Lirası", "GBPTRY": "İngiliz Sterlini / Türk Lirası",
    "CHFTRY": "İsviçre Frangı / Türk Lirası", "JPYTRY": "Japon Yeni / Türk Lirası", "CADTRY": "Kanada Doları / Türk Lirası",
    "AUDTRY": "Avustralya Doları / Türk Lirası", "XAUUSD": "Altın Ons (USD)", "XAGUSD": "Gümüş Ons (USD)",
    "XPTUSD": "Platin (USD)", "XPDUSD": "Paladyum (USD)", "BRENT": "Brent Petrol", "WTIUSD": "WTI Petrol",
    "GRAMALTIN": "Gram Altın", "CEYREKALTIN": "Çeyrek Altın", "YARIMALTIN": "Yarım Altın", "TAMALTIN": "Tam Altın",
    "CUMHURIYETALTIN": "Cumhuriyet Altını", "ATAALTIN": "Ata Altın", "GRAMGUMUS": "Gram Gümüş", "GRAMPLATIN": "Gram Platin",
}
CRYPTO_CODES = {"BTCTRY": "Bitcoin / TL", "ETHTRY": "Ethereum / TL", "XRPTRY": "Ripple / TL", "SOLTRY": "Solana / TL",
                "AVAXTRY": "Avalanche / TL", "DOGETRY": "Dogecoin / TL", "ADATRY": "Cardano / TL", "USDTTRY": "Tether / TL"}
INDEX_CODES = set(["XU100", "XU050", "XU030", "XUTUM", "XBANK", "XHOLD", "XKURY", "XTRZM", "XILTM", "XULAS", "XGIDA",
                   "XELKT", "XMADN", "XTEKN"])
STREAMABLE = ("equities", "indices")      # canlı WebSocket tiki olan türler


def local_min(ts_ms):
    """UTC ms -> İstanbul'da günün dakikası (0..1439)."""
    return int(((ts_ms + IST_MS) % DAY_MS) // 60000)


def day_no(ts_ms):
    return int((ts_ms + IST_MS) // DAY_MS)


class BridgeError(Exception):
    def __init__(self, status, msg):
        Exception.__init__(self, msg)
        self.status = status
        self.msg = msg


# ------------------------------------------------------------------ zaman dilimi yardımcıları
def bucket(ts_ms, tf):
    """Zaman damgasının ait olduğu mumun başlangıcı. Gün içi: gerçek an; günlük+: UTC gece yarısı (yerel tarih)."""
    if tf in TF_SECS:
        s = TF_SECS[tf] * 1000
        return (ts_ms + IST_MS) // s * s - IST_MS
    days = (ts_ms + IST_MS) // DAY_MS
    d = EPOCH + _dt.timedelta(days=int(days))
    if tf == "1w":
        d = d - _dt.timedelta(days=d.weekday())
    elif tf == "1M":
        d = d.replace(day=1)
    elif tf == "3M":
        d = d.replace(month=3 * ((d.month - 1) // 3) + 1, day=1)
    elif tf != "1d":
        raise BridgeError(400, "Bu zaman dilimi desteklenmiyor: %s" % tf)
    return (d - EPOCH).days * DAY_MS


def split_symbol(raw):
    """Kullanıcı girdisi -> (SEMBOL, tür). Tür: indices / fx / crypto / equities.
    'idx:XU100', 'fx:USDTRY', 'eq:THYAO' ön ekleri ve 'THYAO.IS' biçimi desteklenir."""
    s = (raw or "").strip().upper()
    if not s:
        raise BridgeError(400, "Sembol boş")
    kinds = {"IDX": "indices", "FX": "fx", "EQ": "equities", "CR": "crypto"}
    if ":" in s:
        p, rest = s.split(":", 1)
        if p in kinds and rest:
            return rest, kinds[p]
        s = rest or s
    if s.endswith(".IS"):
        s = s[:-3]
    if not re.match(r"^[A-Z0-9_.\-]{1,24}$", s):
        raise BridgeError(400, "Geçersiz sembol: %s" % raw)
    if s in FX_MAP:
        return s, "fx"
    if s in CRYPTO_CODES or (s.endswith("TRY") and len(s) >= 6 and s not in INDEX_CODES and s[:-3] not in ("US", "EU", "GB")):
        return s, "crypto"
    if s in INDEX_CODES or s.startswith(("XU", "XK")):
        return s, "indices"
    return s, "equities"


def locate():
    """Eski modülle uyum için: harici klasör gerekmez, uygulama klasörünü döndürür."""
    return app_dir()


class Sub(object):
    def __init__(self, sym, tf):
        self.sym, self.tf = sym, tf
        self.q = queue.Queue(maxsize=500)

    def push(self, ev):
        try:
            self.q.put_nowait(ev)
        except queue.Full:
            try:
                self.q.get_nowait()
                self.q.put_nowait(ev)
            except Exception:  # noqa: BLE001
                pass


class QSub(object):
    """İzleme listesi kotasyon aboneliği: ilgilendiği sembollerden tik gelince 'dirty' olur, SSE döngüsü uyanır."""
    def __init__(self, syms):
        self.syms = list(syms)
        self.dirty = set()
        self.lock = threading.Lock()
        self.ev = threading.Event()

    def mark(self, sym):
        with self.lock:
            self.dirty.add(sym)
        self.ev.set()

    def take(self):
        with self.lock:
            d, self.dirty = self.dirty, set()
        return d


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None          # NaN -> None


class Bridge(object):
    def __init__(self):
        self.lock = threading.RLock()
        self.bp = None             # borsapy modülü
        self.err = None
        self.home = app_dir()
        self.stream = None         # bp.TradingViewStream
        self._stream_t0 = 0.0
        self.on_login_done = None  # eski arayüzle uyum (kullanılmaz)
        self.subs = []             # aktif SSE aboneleri
        self.recent = {}           # sembol -> son istek zamanı
        self.kind = {}             # sembol -> tür
        self.forming = {}          # (sym, tf) -> {t,o,h,l,c,v}
        self.prev_vol = {}         # sembol -> (yerel gün, son kümülatif günlük hacim)
        self.last_tick = 0.0
        self.ticks = 0
        self.watch = {}            # sembol -> son kotasyon isteği
        self._subbed = set()       # TradingView'e şu an abone olunan semboller
        self._hist = {}            # (sym, taban) -> {rows, req, full, at}
        self._sym = None
        self._dq = {}              # sembol -> (zaman, {last, prev}) günlük kapanış önbelleği
        self._dq_pending = set()
        self._exec = None
        self.qsubs = []
        self._qint = {}
        self._chart_syms = frozenset()
        self.bg = False            # Android: uygulama arka planda
        self.alarm_syms = set()
        self.alarm_on = False
        self.sym_t = {}            # sembol -> son güncelleme zamanı
        self.rng = {}              # sembol -> [en düşük, en yüksek] tik fiyatı
        self.fx_map = dict(FX_MAP)

    # ---------------------------------------------------------- yükleme
    def load(self):
        with self.lock:
            if self.bp is not None:
                return self.bp
            self._ensure_screener_stub()
            try:
                import borsapy as bp
            except Exception as e:  # noqa: BLE001
                self.err = ("borsapy yüklenemedi: %s: %s — kurulum: pip install borsapy" % (type(e).__name__, e))
                raise BridgeError(503, self.err)
            self._apply_tv_auth(bp)
            self.bp, self.err = bp, None
            return bp

    @staticmethod
    def _ensure_screener_stub():
        """borsapy 0.11+, yalnızca TARAYICI (screener) özelliği için `tradingview-screener` paketini import eder; YeşilEkran-borsapy
        bu özelliği kullanmaz. Paket kurulu değilse (ör. pip dizininde bulunamıyorsa) boş bir yer tutucu eklenir."""
        try:
            import tradingview_screener  # noqa: F401
            return
        except ImportError:
            pass
        import types

        def _unavailable(*a, **k):
            raise RuntimeError("tradingview-screener kurulu değil (taray\u0131c\u0131 \u00f6zelli\u011fi kullan\u0131lamaz)")

        m = types.ModuleType("tradingview_screener")
        m.Query = _unavailable
        m.col = _unavailable
        sys.modules["tradingview_screener"] = m

    def _apply_tv_auth(self, bp):
        """İsteğe bağlı TradingView oturumu (gerçek zamanlı BIST verisi için)."""
        sess = os.environ.get("BORSAPY_TV_SESSION")
        sign = os.environ.get("BORSAPY_TV_SESSION_SIGN")
        if not sess:
            try:
                with open(os.path.join(self.home, "tradingview_auth.json"), encoding="utf-8") as f:
                    j = json.load(f)
                sess, sign = j.get("session"), j.get("session_sign") or j.get("signature")
            except Exception:  # noqa: BLE001
                return
        if not sess:
            return
        try:
            try:
                bp.set_tradingview_auth(session=sess, session_sign=sign or "")
            except TypeError:
                bp.set_tradingview_auth(session=sess, signature=sign or "")
            print("[borsapy] TradingView oturumu ayarlandı")
        except Exception as e:  # noqa: BLE001
            print("[borsapy] TradingView oturumu ayarlanamadı:", repr(e))

    def has_session(self):
        return True        # giriş gerekmez

    def _live(self):
        st = self.stream
        if st is None:
            return False
        try:
            c = st.is_connected
            return bool(c() if callable(c) else c)
        except Exception:  # noqa: BLE001
            return False

    def _rebuild_chart_syms(self):
        self._chart_syms = frozenset(set(k[0] for k in self.forming) | set(x.sym for x in self.subs))

    def _rebuild_qint(self):
        d = {}
        for qs in self.qsubs:
            for s in qs.syms:
                d.setdefault(s, []).append(qs)
        self._qint = {k: tuple(v) for k, v in d.items()}

    # ---------------------------------------------------------- canlı akış (TradingViewStream)
    def _wanted(self):
        now = time.time()
        if self.bg:
            syms = set(self.alarm_syms) if self.alarm_on else set()
        else:
            syms = set(x.sym for x in self.subs)
            for s, _ in sorted(self.recent.items(), key=lambda kv: -kv[1])[:RECENT_KEEP]:
                syms.add(s)
            for s in [k for k, t in self.watch.items() if now - t > WATCH_TTL]:
                self.watch.pop(s, None)
            for s in sorted(self.watch, key=lambda k: -self.watch[k]):
                if len(syms) >= MAX_WATCH:
                    break
                syms.add(s)
        return set(s for s in syms if self.kind.get(s, "equities") in STREAMABLE)

    def _apply_watchlist(self):
        st = self.stream
        if st is None:
            return
        want = self._wanted()
        for s in sorted(self._subbed - want):
            try:
                st.unsubscribe(s)
            except Exception as e:  # noqa: BLE001
                print("[borsapy] abonelik bırakılamadı (%s): %r" % (s, e))
            self._subbed.discard(s)
        for s in sorted(want - self._subbed):
            try:
                st.subscribe(s)
                self._subbed.add(s)
            except Exception as e:  # noqa: BLE001
                print("[borsapy] abone olunamadı (%s): %r" % (s, e))

    def start(self, symbol=None):
        bp = self.load()
        with self.lock:
            if symbol:
                s, k = split_symbol(symbol)
                self.kind[s] = k
                self.recent[s] = time.time()
            if self.stream is not None and not self._live() and time.time() - self._stream_t0 > 20:
                old, self.stream, self._subbed = self.stream, None, set()
                try:
                    old.disconnect()
                except Exception as e:  # noqa: BLE001
                    print("[borsapy] eski akış kapatılamadı:", repr(e))
            if self.stream is None:
                if not self.recent:
                    self.recent["XU100"] = time.time()
                    self.kind["XU100"] = "indices"
                st = bp.TradingViewStream()
                st.on_any_quote(self._on_quote)
                self._stream_t0 = time.time()
                ok = False
                try:
                    ok = st.connect(timeout=10.0)
                except Exception as e:  # noqa: BLE001
                    self.err = "TradingView bağlantısı kurulamadı: %s: %s" % (type(e).__name__, e)
                    raise BridgeError(502, self.err)
                if ok is False:
                    self.err = "TradingView bağlantısı kurulamadı (zaman aşımı). İnternet bağlantınızı kontrol edin."
                    raise BridgeError(502, self.err)
                self.stream, self._subbed, self.err = st, set(), None
            self._apply_watchlist()
        return self.status()

    def set_background(self, flag):
        """Android: uygulama arka plana geçti/döndü. Arka planda yalnız alarm sembolleri abone kalır."""
        with self.lock:
            flag = bool(flag)
            if self.bg == flag:
                return
            self.bg = flag
            if self._live():
                self._apply_watchlist()

    def take_range(self, sym):
        return self.rng.pop(sym, None)

    def set_alarm_symbols(self, raws, active):
        clean = set()
        for raw in raws:
            try:
                s, k = split_symbol(raw)
            except BridgeError:
                continue
            self.kind.setdefault(s, k)
            clean.add(s)
        with self.lock:
            self.alarm_syms = clean
            self.alarm_on = bool(active)
            if self.bg and self._live():
                self._apply_watchlist()

    def stop(self):
        with self.lock:
            st, self.stream = self.stream, None
            self._subbed = set()
        if st is not None:
            try:
                st.disconnect()
            except Exception as e:  # noqa: BLE001
                print("[borsapy] durdurma hatası:", repr(e))

    # ---------------------------------------------------------- tik -> mum
    def _on_quote(self, symbol, q):
        try:
            if not symbol or not isinstance(q, dict):
                return
            self.sym_t[symbol] = time.time()
            last = _num(q.get("last"))
            if symbol in self.alarm_syms and last and last > 0:
                r_ = self.rng.get(symbol)
                if r_ is None:
                    self.rng[symbol] = [last, last]
                else:
                    r_[0], r_[1] = min(r_[0], last), max(r_[1], last)
            qs = self._qint.get(symbol)
            if qs:
                for q_ in qs:
                    q_.mark(symbol)
            if symbol not in self._chart_syms:
                return
            if not last or last <= 0:
                return
            ts = int(time.time() * 1000)
            tv = _num(q.get("timestamp"))
            if tv and tv > 1e9:
                ts = int(tv * 1000) if tv < 1e12 else int(tv)
            dq = _num(q.get("volume"))
            delta, first = 0.0, False
            if dq is not None:
                with self.lock:
                    prev = self.prev_vol.get(symbol)
                    self.prev_vol[symbol] = (day_no(ts), dq)
                if prev is None or prev[0] != day_no(ts) or dq < prev[1]:
                    delta, first = (dq if prev is not None else 0.0), True
                else:
                    delta = dq - prev[1]
            self.last_tick = time.time()
            self.ticks += 1
            qq = {"last": last, "bid": _num(q.get("bid")), "ask": _num(q.get("ask")), "prev": _num(q.get("prev_close"))}
            with self.lock:
                tfs = set(k[1] for k in self.forming if k[0] == symbol) | set(s.tf for s in self.subs if s.sym == symbol)
                for tf in tfs:
                    bar = self._fold(symbol, tf, ts, last, delta, first)
                    if bar is None:
                        continue
                    ev = dict(bar, symbol=symbol, tf=tf, q=qq)
                    for s in self.subs:
                        if s.sym == symbol and s.tf == tf:
                            s.push(ev)
        except Exception as e:  # noqa: BLE001
            print("[borsapy] tik işlenemedi:", repr(e))

    def _fold(self, sym, tf, ts, price, vol, first=False):
        t = bucket(ts, tf)
        cur = self.forming.get((sym, tf))
        if first and cur is not None and t == cur["t"]:
            vol = 0.0
        if cur is None or t > cur["t"]:
            cur = {"t": t, "o": price, "h": price, "l": price, "c": price, "v": max(0.0, vol)}
            self.forming[(sym, tf)] = cur
        elif t == cur["t"]:
            cur["h"] = max(cur["h"], price)
            cur["l"] = min(cur["l"], price)
            cur["c"] = price
            cur["v"] += max(0.0, vol)
        else:
            return None
        return dict(cur)

    # ---------------------------------------------------------- geçmiş (borsapy history)
    def _make(self, sym, kind):
        bp = self.load()
        if kind == "indices":
            return bp.Index(sym)
        if kind == "fx":
            return bp.FX(self.fx_map.get(sym, sym))
        if kind == "crypto":
            return bp.Crypto(sym)
        return bp.Ticker(sym)

    def _fetch(self, sym, kind, base, nbars):
        """borsapy'den en son ~nbars taban mum çeker -> [(t,o,h,l,c,v)] (artan)."""
        # borsapy (>=0.11) sonucu start tarihine göre kırpar: hafta sonu/tatil payıyla TAKVİM günü hesapla
        if base == "1d":
            days = int(nbars * 1.45) + 10
        else:
            days = int(math.ceil(nbars * BASE_MIN[base] / float(SESSION_MIN) * 1.45)) + 3
        start = _dt.datetime.now() - _dt.timedelta(days=days)
        try:
            df = self._make(sym, kind).history(start=start, interval=base)
        except BridgeError:
            raise
        except Exception as e:  # noqa: BLE001
            name = type(e).__name__
            msg = "%s: %s" % (name, e)
            if "NotFound" in name or "No data" in msg or "not found" in msg.lower():
                raise BridgeError(404, "%s için borsapy'de veri bulunamadı" % sym)
            raise BridgeError(502, "borsapy geçmiş veri hatası — " + msg[:200])
        rows = []
        if df is None or len(df) == 0:
            return rows
        cols = {c.lower(): c for c in df.columns}
        co, ch, cl, cc = (cols.get(k) for k in ("open", "high", "low", "close"))
        cv = cols.get("volume")
        if not all((co, ch, cl, cc)):
            raise BridgeError(502, "borsapy beklenmeyen sütunlar döndürdü: %s" % list(df.columns))
        for ts, r in zip(df.index, df[[co, ch, cl, cc] + ([cv] if cv else [])].itertuples(index=False, name=None)):
            o, h, l, c = (_num(r[i]) for i in range(4))
            if not all(x is not None and x > 0 for x in (o, h, l, c)):
                continue
            v = _num(r[4]) if cv else 0.0
            rows.append((int(ts.timestamp() * 1000), o, h, l, c, v or 0.0))
        rows.sort(key=lambda x: x[0])
        return rows

    def _rows(self, sym, kind, base, need, enough, fresh):
        """Taban mumlar. fresh=True: en son mumlar (kısa süreli önbellek); değilse önbellekten (gerekirse derinleştirerek)."""
        key = (sym, base)
        with self.lock:
            ent = self._hist.get(key)
        now = time.time()
        if ent is not None and fresh and now - ent["at"] > BARS_TTL:
            req = max(300, min(MAX_BARS, need))
            ent = None
        else:
            req = ent["req"] if ent else max(300, min(MAX_BARS, need))
        while True:
            if ent is None or ent["req"] < req:
                prev_first = ent["rows"][0][0] if ent and ent["rows"] else None
                rows = self._fetch(sym, kind, base, req)
                # geçmişin başına ulaşıldı: istenenden belirgin az geldi YA DA daha derin istek daha eski mum getirmedi
                full = len(rows) < 0.75 * req or (prev_first is not None and bool(rows) and rows[0][0] >= prev_first)
                ent = {"rows": rows, "req": req, "full": full, "at": time.time()}
                with self.lock:
                    self._hist[key] = ent
                    if len(self._hist) > 120:
                        for k in sorted(self._hist, key=lambda x: self._hist[x]["at"])[:40]:
                            self._hist.pop(k, None)
            if enough(ent["rows"]) or ent["full"] or ent["req"] >= MAX_BARS:
                return ent
            req = min(MAX_BARS, max(req * 2, int(len(ent["rows"]) * 1.5) + 1))

    @staticmethod
    def aggregate(rows, tf):
        keys, agg = [], {}
        for (t, o, h, l, c, v) in rows:
            k = bucket(t, tf)
            r = agg.get(k)
            if r is None:
                agg[k] = [o, h, l, c, v]
                keys.append(k)
            else:
                r[1] = max(r[1], h)
                r[2] = min(r[2], l)
                r[3] = c
                r[4] += v
        keys.sort()
        return {"t": keys, "o": [agg[k][0] for k in keys], "h": [agg[k][1] for k in keys],
                "l": [agg[k][2] for k in keys], "c": [agg[k][3] for k in keys], "v": [agg[k][4] for k in keys]}

    def bars(self, symbol, tf, count=300, before=None, track=True):
        """count adet mum döndürür. before (ms) verilirse o mumdan ÖNCEKİ mumlar (geriye doğru sayfalama)."""
        self.load()
        s, k = split_symbol(symbol)
        base = BASE_FOR.get(tf)
        if not base:
            raise BridgeError(400, "Bu zaman dilimi desteklenmiyor: %s" % tf)
        count = max(20, min(int(count or 300), 1000))
        if track:
            with self.lock:
                self.kind.setdefault(s, k)
                self.recent[s] = time.time()
                if len(self.recent) > 60:
                    for x in sorted(self.recent, key=self.recent.get)[:20]:
                        self.recent.pop(x, None)
        kind = self.kind.get(s, k)
        ratio = RATIO[tf]
        if tf in DPB:
            per = {"1d": 1, "1w": 5, "1M": 21, "3M": 63}[tf]          # tf mumu başına taban (günlük) mum
        else:
            per = ratio
        need_base = count * per + per + 10

        def enough(rows):
            if before is None:
                return len(rows) >= need_base
            i = bisect.bisect_left([r[0] for r in rows], int(before))
            return i >= need_base

        ent = self._rows(s, kind, base, need_base, enough, fresh=before is None)
        rows = ent["rows"]
        if not rows:
            if before is not None:
                return dict(t=[], o=[], h=[], l=[], c=[], v=[], symbol=s, tf=tf, q=None, source="borsapy", end=True)
            raise BridgeError(404, "%s için borsapy'de mum bulunamadı" % s)
        out = self.aggregate(rows, tf)
        # kesilmiş (eksik) ilk mumu at: derinleştirilince tam gelir
        if len(out["t"]) > 1 and not ent["full"] and (per > 1 or tf in ("1w", "1M", "3M")):
            for key in ("t", "o", "h", "l", "c", "v"):
                out[key] = out[key][1:]
        if before is not None:
            cut = bisect.bisect_left(out["t"], int(before))
            for key in ("t", "o", "h", "l", "c", "v"):
                out[key] = out[key][:cut]
        for key in ("t", "o", "h", "l", "c", "v"):
            out[key] = out[key][-count:]
        if not out["t"]:
            if before is not None:
                out.update(symbol=s, tf=tf, q=None, source="borsapy", end=True)
                return out
            raise BridgeError(404, "%s için borsapy'de mum bulunamadı" % s)
        end_flag = before is not None and ent["full"] and len(out["t"]) < count
        q = None
        if before is None and track:
            with self.lock:
                cur = {"t": out["t"][-1], "o": out["o"][-1], "h": out["h"][-1], "l": out["l"][-1], "c": out["c"][-1],
                       "v": out["v"][-1]}
                if k in STREAMABLE or kind in STREAMABLE:
                    self.forming[(s, tf)] = cur       # canlı mum geçmişin son mumundan devam eder
                    self._rebuild_chart_syms()
            snap = self._snap(s)
            if snap:
                q = snap
        out.update(symbol=s, tf=tf, q=q, source="borsapy")
        if end_flag:
            out["end"] = True
        return out

    def bars_span(self, symbol, tf, total=None, start_ms=None, end_ms=None, warm=0, track=True, max_pages=80):
        """Birden çok sayfayı geriye doğru birleştirir (grafik ilk yükleme / tarama / aralık)."""
        total = min(int(total), 30000) if total else None
        warm = max(0, int(warm or 0))
        acc, pages = None, 0
        before = int(end_ms) + 1 if end_ms is not None else None
        while True:
            r = self.bars(symbol, tf, count=1000, before=before, track=track and before is None)
            if acc is None:
                acc = r
            else:
                for key in ("t", "o", "h", "l", "c", "v"):
                    acc[key] = r[key] + acc[key]
            pages += 1
            if r.get("end") or not r["t"]:
                break
            if total is not None and len(acc["t"]) >= total:
                break
            if start_ms is not None and bisect.bisect_left(acc["t"], int(start_ms)) >= warm:
                break
            if total is None and start_ms is None:
                break
            if pages >= max_pages:
                break
            before = acc["t"][0]
        if total is not None:
            for key in ("t", "o", "h", "l", "c", "v"):
                acc[key] = acc[key][-total:]
        acc.pop("end", None)
        acc["pages"] = pages
        return acc

    # ---------------------------------------------------------- sembol listesi
    def symbols(self):
        """BIST hisseleri + endeksler (borsapy) + döviz/emtia/kripto. 6 saat önbellek; ağ yoksa son dosya / paketli liste."""
        bp = self.load()
        now = time.time()
        with self.lock:
            if self._sym and now - self._sym[0] < 6 * 3600:
                return self._sym[1]
        path = os.path.join(self.home or BASE_DIR, "borsapy_symbols.json")
        data = None
        try:
            data = self._build_symbols(bp, now)
            data["items"] = self._merge_seed(data["items"], path)
            try:
                with open(path + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
                os.replace(path + ".tmp", path)
            except OSError:
                pass
        except Exception as ex:  # noqa: BLE001
            print("[borsapy] sembol listesi canlı alınamadı, önbellek kullanılıyor: %r" % (ex,))
            for p in (path, os.path.join(os.path.dirname(os.path.abspath(__file__)), "borsapy_symbols.json")):
                try:
                    with open(p, encoding="utf-8") as f:
                        data = json.load(f)
                    break
                except Exception:  # noqa: BLE001
                    continue
            if data is None:
                raise BridgeError(502, "Sembol listesi alınamadı — %s: %s" % (type(ex).__name__, str(ex)[:160]))
        data = dict(data, items=self._with_extras(data["items"]))
        with self.lock:
            for e in data["items"]:
                if e["t"] == "X":
                    self.kind[e["s"]] = "crypto" if e["s"] in CRYPTO_CODES else "fx"
                elif e["t"] == "I":
                    INDEX_CODES.add(e["s"])
                    self.kind[e["s"]] = "indices"
                else:
                    self.kind.setdefault(e["s"], "equities")
            self._sym = (now, data)
        return data

    @staticmethod
    def _merge_seed(items, cache_path):
        """Canlı listede olmayan (endeks bileşeni olarak dönmeyen) HİSSELERİ paketli/önbellek listeden ekler (endeksler yalnız canlı listeden).
        Canlı listede bulunmayanlar BIST30/50/100 üyesi sayılmaz (yalnızca 'tüm hisseler' grubunda görünür)."""
        have = set((e["s"], e["t"]) for e in items)
        extra = []
        for p in (cache_path, os.path.join(os.path.dirname(os.path.abspath(__file__)), "borsapy_symbols.json")):
            try:
                with open(p, encoding="utf-8") as f:
                    seed = json.load(f)["items"]
            except Exception:  # noqa: BLE001
                continue
            for e in seed:
                if e.get("t") == "S" and (e["s"], e["t"]) not in have:
                    have.add((e["s"], e["t"]))
                    extra.append({"s": e["s"], "d": e.get("d", ""), "t": e["t"],
                                  "ix": [x for x in (e.get("ix") or []) if x == "BISTTUM"]})
        if extra:
            items = list(items) + extra
            items.sort(key=lambda e: (e["t"], e["s"]))
        return items

    @staticmethod
    def _with_extras(items):
        """Döviz/emtia/kripto girdilerini (borsapy kodlarıyla) listeye ekler; varsa eski X girdilerini atar."""
        out = [e for e in items if e.get("t") in ("S", "I")]
        have = set(e["s"] for e in out)
        for code, name in sorted(FX_NAMES.items()):
            if code not in have:
                out.append({"s": code, "d": name, "t": "X", "ix": []})
        for code, name in sorted(CRYPTO_CODES.items()):
            if code not in have:
                out.append({"s": code, "d": name, "t": "X", "ix": []})
        out.sort(key=lambda e: (e["t"], e["s"]))
        return out

    def _build_symbols(self, bp, now):
        tags = {"XU030": "BIST30", "XU050": "BIST50", "XU100": "BIST100", "XUTUM": "BISTTUM"}
        eq = {}
        for code, tag in tags.items():
            idx = bp.Index(code)
            comps = None
            try:
                comps = idx.components
            except Exception:  # noqa: BLE001
                comps = None
            if comps:
                for c in comps:
                    sym = str(c.get("symbol") or "").upper()
                    if not sym:
                        continue
                    e = eq.setdefault(sym, {"s": sym, "d": (c.get("name") or "")[:60], "t": "S", "ix": []})
                    if tag not in e["ix"]:
                        e["ix"].append(tag)
            else:
                for sym in idx.component_symbols:
                    e = eq.setdefault(str(sym).upper(), {"s": str(sym).upper(), "d": "", "t": "S", "ix": []})
                    if tag not in e["ix"]:
                        e["ix"].append(tag)
        if len(eq) < 50:
            raise BridgeError(502, "Endeks bileşenleri eksik geldi")
        items = list(eq.values())
        try:
            for r in bp.indices(detailed=True):
                sym = str(r.get("symbol") or "").upper()
                if sym:
                    items.append({"s": sym, "d": (r.get("name") or "")[:60], "t": "I", "ix": []})
        except Exception as e:  # noqa: BLE001
            print("[borsapy] endeks listesi alınamadı:", repr(e))
            for sym in sorted(INDEX_CODES):
                items.append({"s": sym, "d": "", "t": "I", "ix": []})
        items.sort(key=lambda e: (e["t"], e["s"]))
        return {"at": int(now), "items": items}

    # ---------------------------------------------------------- kotasyon
    def _snap(self, s):
        """Canlı akıştaki son kotasyon (yoksa None)."""
        st = self.stream
        if st is None or self.kind.get(s, "equities") not in STREAMABLE:
            return None
        try:
            q = st.get_quote(s)
        except Exception:  # noqa: BLE001
            return None
        if not isinstance(q, dict):
            return None
        last = _num(q.get("last"))
        if not last or last <= 0:
            return None
        return {"last": last, "bid": _num(q.get("bid")), "ask": _num(q.get("ask")), "prev": _num(q.get("prev_close"))}

    def _fill_daily(self, s):
        """Canlı tik gelmeyen sembol için (piyasa kapalı/akış yok) son iki günlük kapanıştan fiyat + önceki kapanış."""
        try:
            kind = self.kind.get(s) or split_symbol(s)[1]
            ent = self._rows(s, kind, "1d", 5, lambda r: len(r) >= 3, fresh=True)
            cl = [r[4] for r in ent["rows"]]
            if len(cl) >= 2:
                self._dq[s] = (time.time(), {"last": cl[-1], "prev": cl[-2]})
            elif cl:
                self._dq[s] = (time.time(), {"last": cl[-1], "prev": None})
        except Exception:  # noqa: BLE001
            self._dq[s] = (time.time() - 100, None)
        finally:
            self._dq_pending.discard(s)
            for q_ in self._qint.get(s, ()):
                q_.mark(s)

    def _quote_of(self, s, now):
        snap = self._snap(s)
        d = self._dq.get(s)
        dd = d[1] if d and d[1] else None
        ttl = 1800 if self.kind.get(s, "equities") in STREAMABLE else 60
        res = None
        if snap:
            prev = snap.get("prev")
            if not (prev and prev > 0) and dd:
                prev = dd.get("prev")
            res = {"last": snap["last"], "prev": prev, "bid": snap.get("bid"), "ask": snap.get("ask")}
            if not (prev and prev > 0) and s not in self._dq_pending and (not d or now - d[0] > ttl):
                self._dq_pending.add(s)
                self._pool().submit(self._fill_daily, s)
        else:
            if dd:
                res = {"last": dd["last"], "prev": dd["prev"], "bid": None, "ask": None, "eod": 1}
            if (not d or now - d[0] > ttl) and s not in self._dq_pending and len(self._dq_pending) < 60:
                self._dq_pending.add(s)
                self._pool().submit(self._fill_daily, s)
        return res

    def quotes(self, syms):
        """İstenen sembollerin fiyatı + günlük değişim için önceki kapanış (yoklama yolu)."""
        out = {}
        now = time.time()
        clean = []
        for raw in syms[:MAX_WATCH]:
            try:
                clean.append(split_symbol(raw))
            except BridgeError:
                continue
        with self.lock:
            for s, k in clean:
                self.kind.setdefault(s, k)
                self.watch[s] = now
            if self._live():
                self._apply_watchlist()
        for s, _ in clean:
            r = self._quote_of(s, now)
            if r is not None:
                out[s] = r
        return out

    def quote_subscribe(self, syms):
        self.load()
        clean, seen = [], set()
        for raw in syms[:MAX_WATCH]:
            try:
                s, k = split_symbol(raw)
            except BridgeError:
                continue
            if s not in seen:
                seen.add(s)
                clean.append((s, k))
        qs = QSub([s for s, _ in clean])
        now = time.time()
        with self.lock:
            for s, k in clean:
                self.kind.setdefault(s, k)
                self.watch[s] = now
            self.qsubs.append(qs)
            self._rebuild_qint()
            if self._live():
                self._apply_watchlist()
        return qs

    def quote_unsubscribe(self, qs):
        with self.lock:
            if qs in self.qsubs:
                self.qsubs.remove(qs)
            self._rebuild_qint()

    def quote_touch(self, qs):
        now = time.time()
        with self.lock:
            for s in qs.syms:
                self.watch[s] = now

    def quote_batch(self, qs, only=None):
        out = {}
        now = time.time()
        for s in (only if only is not None else qs.syms):
            r = self._quote_of(s, now)
            if r is not None:
                out[s] = r
        return out

    def _pool(self):
        if self._exec is None:
            from concurrent.futures import ThreadPoolExecutor
            self._exec = ThreadPoolExecutor(max_workers=3, thread_name_prefix="bp-dq")
        return self._exec

    # ---------------------------------------------------------- abonelik (SSE)
    def subscribe(self, symbol, tf):
        if tf not in BASE_FOR:
            raise BridgeError(400, "Bu zaman dilimi desteklenmiyor: %s" % tf)
        s, k = split_symbol(symbol)
        sub = Sub(s, tf)
        with self.lock:
            self.kind.setdefault(s, k)
            self.recent[s] = time.time()
            self.subs.append(sub)
            self._rebuild_chart_syms()
            if self._live():
                self._apply_watchlist()
            cur = self.forming.get((s, tf))
            if cur is not None:
                sub.push(dict(cur, symbol=s, tf=tf, q=None))
        return sub

    def unsubscribe(self, sub):
        with self.lock:
            if sub in self.subs:
                self.subs.remove(sub)
            if not any(x.sym == sub.sym and x.tf == sub.tf for x in self.subs):
                self.forming.pop((sub.sym, sub.tf), None)
            self._rebuild_chart_syms()

    # ---------------------------------------------------------- durum
    def status(self):
        st = {"available": True, "state": "off", "message": "", "symbols": [], "ticks": self.ticks, "lastTickAge": None,
              "home": self.home, "source": "borsapy", "session": True, "delayed": not self._has_auth()}
        if self.bp is None:
            if self.err:
                st.update(state="unavailable", available=False, message=self.err)
            return st
        with self.lock:
            st["symbols"] = sorted(set(s.sym for s in self.subs) | set(self.recent))
            stream = self.stream
        if stream is None:
            st["state"] = "off"
        elif not self._live():
            st["state"] = "connecting" if time.time() - self._stream_t0 < 20 else "dead"
            if st["state"] == "dead":
                st["message"] = "TradingView bağlantısı koptu; yeniden başlatın"
        else:
            age = (time.time() - self.last_tick) if self.last_tick else None
            st["lastTickAge"] = age
            if age is not None and age < 120:
                st["state"] = "live"
            elif age is not None:
                st.update(state="idle", message="Son veri %d sn önce (piyasa kapalı olabilir)" % int(age))
            else:
                st["state"] = "connecting"
        if st["delayed"] and st["state"] in ("live", "idle", "connecting"):
            st["message"] = (st["message"] + " · " if st["message"] else "") + "BIST verisi ~15 dk gecikmeli (TradingView)"
        return st

    def _has_auth(self):
        try:
            return bool(self.bp and self.bp.get_tradingview_auth())
        except Exception:  # noqa: BLE001
            return False


BRIDGE = Bridge()

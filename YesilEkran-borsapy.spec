# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all, collect_submodules, collect_data_files

# tradingview-screener kurulu degilse (sadece borsapy'nin tarayici ozelligi icin gerekir) derleme sirasinda yer tutucu kullan
import sys, types
try:
    import tradingview_screener  # noqa: F401
except ImportError:
    _m = types.ModuleType('tradingview_screener'); _m.Query = object; _m.col = lambda *a, **k: None
    sys.modules['tradingview_screener'] = _m

datas = [('YesilEkran-borsapy.html', '.'), ('borsapy_symbols.json', '.')]
binaries = []
hiddenimports = ['borsapy_bridge', 'websocket', 'httpx', 'bs4', 'lxml', 'lxml.etree', 'pandas']

# borsapy: CLI alt paketi (typer/rich ister) haric tum modulleri DOSYA SISTEMINDEN listele (paketi import etmeden)
try:
    import importlib.util, os
    _spec = importlib.util.find_spec('borsapy')
    _root = list(_spec.submodule_search_locations)[0]
    _base = os.path.dirname(_root)
    for _d, _dirs, _files in os.walk(_root):
        if '__pycache__' in _d:
            continue
        for _f in _files:
            if _f.endswith('.py'):
                _rel = os.path.relpath(os.path.join(_d, _f[:-3]), _base).replace(os.sep, '.')
                if _rel.endswith('.__init__'):
                    _rel = _rel[:-9]
                if '.cli' not in _rel:
                    hiddenimports.append(_rel)
    datas += collect_data_files('borsapy')
except Exception as _e:
    raise SystemExit('HATA: borsapy bu Python ortaminda yok (%r). Derlemeyi build.bat ile yapin.' % (_e,))
# diger bagimliliklar (veri dosyalari / gizli icerik aktarmalari dahil)
for _pkg in ('websocket', 'httpx', 'httpcore', 'bs4', 'certifi'):
    try:
        tmp_ret = collect_all(_pkg)
        datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
    except Exception as _e:
        print('UYARI: %s toplanamadi: %r' % (_pkg, _e))

a = Analysis(
    ['pinechart_server.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # borsapy'nin CLI / opsiyonel parçaları gerekmez
    excludes=['tkinter', 'unittest', 'pydoc', 'yaml', 'typer', 'rich', 'openai', 'pymupdf4llm', 'matplotlib'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='YesilEkran-borsapy',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['YesilEkran-borsapy.ico'],
)

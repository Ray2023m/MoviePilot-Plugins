import hashlib
import hmac
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "plugins.v3" / "onepanelmonitor" / "__init__.py"
app = types.ModuleType("app")
sdk = types.ModuleType("app.sdk")
plugin = types.ModuleType("app.sdk.plugin")
logging = types.ModuleType("app.sdk.logging")
class PluginBase:
    def __init__(self):
        pass
plugin._PluginBase = PluginBase
logging.logger = types.SimpleNamespace(warning=lambda *a, **k: None)
sys.modules.update({"app": app, "app.sdk": sdk, "app.sdk.plugin": plugin, "app.sdk.logging": logging})
spec = importlib.util.spec_from_file_location("onepanelmonitor_test", SOURCE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def test_unwrap_envelope():
    assert module._unwrap({"code": 200, "data": {"ok": True}}) == {"ok": True}
    try:
        module._unwrap({"code": 500, "message": "failure", "data": None})
    except RuntimeError as exc:
        assert "failure" in str(exc)
    else:
        assert False

def test_signatures(monkeypatch):
    p = module.OnePanelMonitor()
    p.init_plugin({"enabled": True, "api_key": "secret"})
    monkeypatch.setattr(module.time, "time", lambda: 1700000000)
    assert p._headers()["1Panel-Token"] == hmac.new(b"secret", b"1panel:1700000000", hashlib.sha256).hexdigest()
    p._mode = "md5"
    assert p._headers()["1Panel-Token"] == hashlib.md5(b"1panelsecret1700000000").hexdigest()

def test_numeric_and_url_helpers():
    assert module._num("nan") == 0.0
    assert module.OnePanelMonitor._valid_url("https://10.0.0.1:9999/") == "https://10.0.0.1:9999"
    for bad in ("ftp://host", "https://user:pass@host", "https://host?token=x"):
        try:
            module.OnePanelMonitor._valid_url(bad)
        except ValueError:
            continue
        assert False, bad

def test_history_points():
    points = module.OnePanelMonitor._points(
        [{"date": ["2026-11-30T10:00:00Z"], "value": [{"cpu": 12.5}]}],
        "cpu", "CPU", "cpu")
    assert points[0]["data"][0]["y"] == 12.5

def test_dashboard_has_five_trends_and_no_gpu():
    p = module.OnePanelMonitor()
    p.init_plugin({"enabled": True})
    snapshot = {
        "base": {"hostname": "test"},
        "current": {"cpuUsedPercent": 12, "memoryUsedPercent": 33,
                    "diskData": [{"path": "/", "device": "/dev/vda1", "total": 100, "used": 50, "usedPercent": 50}]},
        "trends": {k: [] for k in ("cpu", "memory", "load", "io", "network")},
        "updated": "test"
    }
    rendered = str(p._dashboard(snapshot))
    assert rendered.count("VApexChart") == 5
    assert "GPU" not in rendered

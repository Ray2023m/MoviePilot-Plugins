"""MoviePilot V3 dashboard plugin: 1Panel v2 single-node monitor."""
from __future__ import annotations
import hashlib, hmac, json, math, ssl, time
from datetime import datetime, timezone
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from app.sdk.plugin import _PluginBase
from app.sdk.logging import logger

def _num(v):
    try:
        n=float(v)
        return n if math.isfinite(n) else 0.0
    except (TypeError,ValueError,OverflowError):
        return 0.0

def _unwrap(obj):
    if isinstance(obj,dict) and "data" in obj and ("code" in obj or "message" in obj):
        if obj.get("code") not in (None,0,200,"0","200"):
            raise RuntimeError(str(obj.get("message") or "1Panel API error"))
        return obj.get("data")
    return obj

def _node(component,text=None,props=None,content=None):
    n={"component":component}
    if text is not None: n["text"]=text
    if props: n["props"]=props
    if content is not None: n["content"]=content
    return n

def _chart(title,series,unit="%"):
    return _node("VCol",props={"cols":12,"md":6},content=[
        _node("VCard",props={"variant":"outlined","class":"pa-3 rounded-lg h-100"},content=[
            _node("div",title,{"class":"text-subtitle-2 font-weight-bold mb-2"}),
            _node("VApexChart",props={"type":"area","height":220,"series":series,"options":{
                "chart":{"type":"area","toolbar":{"show":False},"animations":{"enabled":False}},
                "dataLabels":{"enabled":False},"stroke":{"curve":"smooth","width":2},
                "xaxis":{"type":"datetime"},"yaxis":{"title":{"text":unit}},
                "noData":{"text":"暂无历史数据，请检查 1Panel 主机监控采集"}
            }})
        ])
    ])

class OnePanelMonitor(_PluginBase):
    plugin_name="1Panel 服务器监控"
    plugin_desc="在 MoviePilot V3 Dashboard 查看 1Panel v2 单节点 CPU、内存、磁盘、网络和趋势。"
    plugin_icon="https://raw.githubusercontent.com/Ray2023m/MoviePilot-Plugins/main/icons/onepanelmonitor.svg"
    plugin_version="1.0.1"
    plugin_author="Ray2023m"
    author_url="https://github.com/Ray2023m"
    plugin_config_prefix="onepanelmonitor_"
    plugin_order=51
    auth_level=1

    def __init__(self):
        super().__init__()
        self._enabled=False
        self._url=""
        self._key=""
        self._verify=True
        self._refresh=30
        self._minutes=60
        self._mode="hmac"
        self._cache=None

    def init_plugin(self,config=None):
        c=config or {}
        self._enabled=c.get("enabled") is True
        self._url=str(c.get("url") or "").strip().rstrip("/")
        self._key=str(c.get("api_key") or "").strip()
        self._verify=c.get("verify_ssl",True) is True
        self._mode="md5" if c.get("auth_mode")=="md5" else "hmac"
        try: self._refresh=max(10,min(300,int(c.get("refresh_seconds",30))))
        except (TypeError,ValueError): self._refresh=30
        try: self._minutes=max(15,min(1440,int(c.get("history_minutes",60))))
        except (TypeError,ValueError): self._minutes=60
        self._cache=None

    def get_state(self): return self._enabled
    def stop_service(self):
        self._enabled=False
        self._key=""
        self._cache=None
    @staticmethod
    def get_command(): return []
    def get_api(self): return []
    def get_form(self):
        return ([{"component":"VForm","content":[
            {"component":"VSwitch","props":{"model":"enabled","label":"启用 1Panel 监控"}},
            {"component":"VTextField","props":{"model":"url","label":"1Panel 地址","placeholder":"https://192.168.1.10:9999"}},
            {"component":"VTextField","props":{"model":"api_key","label":"API Key","type":"password"}},
            {"component":"VSelect","props":{"model":"auth_mode","label":"签名方式","items":[{"title":"HMAC-SHA256","value":"hmac"},{"title":"MD5 兼容","value":"md5"}]}},
            {"component":"VSwitch","props":{"model":"verify_ssl","label":"验证 HTTPS 证书"}},
            {"component":"VSlider","props":{"model":"refresh_seconds","label":"刷新间隔（秒）","min":10,"max":300,"step":5}},
            {"component":"VSlider","props":{"model":"history_minutes","label":"趋势时间范围（分钟）","min":15,"max":1440,"step":15}}
        ]}], {"enabled":False,"url":"","api_key":"","auth_mode":"hmac","verify_ssl":True,"refresh_seconds":30,"history_minutes":60})

    def get_dashboard_meta(self):
        return [{"key":"server","name":"1Panel 服务器监控"}] if self._enabled else []

    @staticmethod
    def _valid_url(url):
        p=urlparse(url)
        if p.scheme not in ("http","https") or not p.netloc or p.username or p.password or p.query or p.fragment:
            raise ValueError("1Panel 地址必须为不含账号、参数的 HTTP(S) 根地址")
        return url.rstrip("/")

    def _headers(self):
        ts=str(int(time.time()))
        if self._mode=="md5":
            token=hashlib.md5(("1panel"+self._key+ts).encode()).hexdigest()
        else:
            token=hmac.new(self._key.encode(),("1panel:"+ts).encode(),hashlib.sha256).hexdigest()
        return {"1Panel-Token":token,"1Panel-Timestamp":ts,"Content-Type":"application/json"}

    def _request(self,path,method="GET",body=None):
        url=self._valid_url(self._url)+path
        data=json.dumps(body).encode() if body is not None else None
        req=Request(url,data=data,headers=self._headers(),method=method)
        context=None if self._verify else ssl._create_unverified_context()
        with urlopen(req,timeout=12,context=context) as resp:
            raw=resp.read(4*1024*1024+1)
        if len(raw)>4*1024*1024: raise RuntimeError("1Panel 响应体过大")
        return _unwrap(json.loads(raw.decode("utf-8")))

    def _snapshot(self):
        now=time.time()
        if self._cache and now-self._cache[0]<self._refresh:
            return self._cache[1]
        if not self._url or not self._key: raise RuntimeError("请先配置 1Panel 地址和 API Key")
        base=self._request("/api/v2/dashboard/base/all/all")
        current=self._request("/api/v2/dashboard/current/all/all")
        options={}
        for k,p in (("io","/api/v2/hosts/monitor/iooptions"),("network","/api/v2/hosts/monitor/netoptions")):
            try: options[k]=self._request(p)
            except Exception: options[k]=[]
        end=int(now)
        start=end-self._minutes*60
        trends={}
        for key in ("cpu","memory","load","io","network"):
            body={"param":key,"date": [start,end]}
            try: trends[key]=self._request("/api/v2/hosts/monitor/search","POST",body)
            except Exception as exc:
                logger.warning("1Panel %s 趋势读取失败: %s",key,exc)
                trends[key]=[]
        snap={"base":base or {},"current":current or {},"options":options,"trends":trends,"updated":datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
        self._cache=(now,snap)
        return snap

    @staticmethod
    def _points(records,key,label,field=None):
        if isinstance(records,dict): records=[records]
        out=[]
        for r in records or []:
            if not isinstance(r,dict): continue
            dates=r.get("date") or []
            values=r.get("value") or []
            pts=[]
            for stamp,val in zip(dates,values):
                if isinstance(val,dict): val=val.get(field or key,val.get("value"))
                try:
                    if isinstance(stamp,(int,float)): x=int(stamp*1000 if stamp<10**10 else stamp)
                    else:
                        dt=datetime.fromisoformat(str(stamp).replace("Z","+00:00"))
                        if dt.tzinfo is None: dt=dt.replace(tzinfo=timezone.utc)
                        x=int(dt.timestamp()*1000)
                    y=_num(val)
                    pts.append({"x":x,"y":y})
                except (ValueError,TypeError): pass
            if pts: out.append({"name":label,"data":pts})
        return out

    def _dashboard(self,s):
        c=s.get("current") or {}
        b=s.get("base") or {}
        info=c.get("currentInfo") if isinstance(c.get("currentInfo"),dict) else c
        cpu=_num(info.get("cpuUsedPercent",info.get("cpu")))
        mem=_num(info.get("memoryUsedPercent",info.get("memory")))
        disks=info.get("diskData") or c.get("diskData") or []
        total=sum(_num(d.get("total")) for d in disks if isinstance(d,dict))
        used=sum(_num(d.get("used")) for d in disks if isinstance(d,dict))
        dp=used*100/total if total else 0
        tiles=[]
        for title,val,icon,color in (("CPU 使用率",cpu,"mdi-chip","primary"),("内存使用率",mem,"mdi-memory","success"),("磁盘使用率",dp,"mdi-harddisk","warning"),("系统负载",_num(info.get("load1",info.get("cpuLoad1"))),"mdi-gauge","info")):
            tiles.append(_node("VCol",props={"cols":6,"md":3},content=[_node("VCard",props={"variant":"tonal","class":"pa-3"},content=[
                _node("div",title,{"class":"text-caption text-medium-emphasis"}),
                _node("div",f"{val:.1f}"+("%" if "使用率" in title else ""),{"class":"text-h5 font-weight-bold"}),
                _node("VProgressLinear",props={"model-value":min(100,max(0,val)),"height":5,"color":color})
            ])]))
        charts=s.get("trends") or {}
        charts_nodes=[
            _chart("CPU 使用率",self._points(charts.get("cpu"),"cpu","CPU","cpu")),
            _chart("内存使用率",self._points(charts.get("memory"),"memory","内存","memory")),
            _chart("系统负载",self._points(charts.get("load"),"load","1 分钟负载","cpuLoad1"),""),
            _chart("网络吞吐",self._points(charts.get("network"),"network","网络","down")+self._points(charts.get("network"),"network","上传","up"),"KiB/s"),
            _chart("磁盘 I/O",self._points(charts.get("io"),"io","磁盘读取","read")+self._points(charts.get("io"),"io","磁盘写入","write"),"KiB/s")
        ]
        diskrows=[]
        for d in disks:
            if isinstance(d,dict):
                diskrows.append(_node("tr",content=[_node("td",str(d.get("path") or d.get("device") or "-")),_node("td",str(d.get("device") or "-")),_node("td",f"{_num(d.get('usedPercent')):.1f}%"),_node("td",f"{_num(d.get('used'))/1024**3:.1f} / {_num(d.get('total'))/1024**3:.1f} GiB")]))
        nodes=[_node("div",props={"class":"d-flex align-center justify-space-between mb-2"},content=[
            _node("div",str(b.get("hostname") or b.get("hostName") or "1Panel 主机"),{"class":"text-h6 font-weight-bold"}),
            _node("VChip","在线",{"color":"success","size":"small"})
        ]),_node("VRow",content=tiles)]
        if diskrows:
            nodes.append(_node("VCard",props={"variant":"outlined","class":"pa-3 mt-3"},content=[
                _node("div","磁盘与挂载点",{"class":"text-subtitle-1 font-weight-bold mb-2"}),
                _node("VTable",props={"density":"compact"},content=[_node("thead",content=[_node("tr",content=[_node("th",x) for x in ("挂载点","设备","使用率","已用 / 总量")])]),_node("tbody",content=diskrows)])
            ]))
        nodes.append(_node("div",f"历史趋势 · 最近 {self._minutes} 分钟",{"class":"text-subtitle-1 font-weight-bold mt-4 mb-2"}))
        nodes.append(_node("VRow",content=charts_nodes))
        nodes.append(_node("div","最近更新："+s.get("updated","-"),{"class":"text-caption text-medium-emphasis mt-2"}))
        return nodes

    def get_dashboard(self,key,**kwargs):
        if key!="server" or not self._enabled: return None
        try: elements=self._dashboard(self._snapshot())
        except Exception as exc:
            logger.warning("1Panel 监控失败: %s",exc)
            elements=[_node("VAlert",str(exc),{"type":"warning","variant":"tonal"})]
        return ({"cols":12,"md":12},{"title":"1Panel 服务器监控","subtitle":"单节点 · CPU / 内存 / 磁盘 / 网络","refresh":self._refresh,"border":True},elements)

    def get_page(self):
        try: return self._dashboard(self._snapshot()) if self._enabled else [_node("VAlert","请先启用插件",{"type":"info"})]
        except Exception as exc: return [_node("VAlert",str(exc),{"type":"warning"})]

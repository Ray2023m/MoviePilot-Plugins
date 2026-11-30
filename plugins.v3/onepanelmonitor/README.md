# 1Panel 服务器监控（MoviePilot V3）

MoviePilot V3 Dashboard 单节点监控插件，对接 1Panel v2 API。

## 功能

- CPU、内存、磁盘使用率和系统负载概览。
- 磁盘挂载点使用率表格。
- CPU、内存、系统负载、网络吞吐、磁盘 I/O 五类趋势图。
- 复用 1Panel 主机监控历史数据；趋势图需要 1Panel 已启用主机监控并积累数据。
- API Key 仅用于 MoviePilot 后端请求；支持 HMAC-SHA256 和 MD5 签名模式。
- 支持 HTTPS 证书校验开关、请求超时和短时缓存。

## 安装配置

1. 在 MoviePilot V3 插件市场添加仓库 `Ray2023m/MoviePilot-Plugins`，或按 MoviePilot V3 插件目录规范安装本目录。
2. 在 1Panel 用户信息/API 接口中创建 API Key，并按 1Panel 要求配置来源 IP 白名单。
3. 在插件设置中填写 1Panel 根地址（例如 `https://192.168.1.10:9999`）和 API Key。
4. 默认选择 HMAC-SHA256。如当前 1Panel v2 小版本的鉴权方式不同，再尝试 MD5 兼容模式。
5. 启用插件，在 MoviePilot Dashboard 添加「1Panel 服务器监控」。

## 涉及 API

- `GET /api/v2/dashboard/base/all/all`
- `GET /api/v2/dashboard/current/all/all`
- `GET /api/v2/hosts/monitor/iooptions`
- `GET /api/v2/hosts/monitor/netoptions`
- `POST /api/v2/hosts/monitor/search`

## 注意事项

- 监控查询为只读；趋势数据为空通常是因为 1Panel 尚未启用监控或数据尚未积累。
- 建议 MoviePilot 与 1Panel 之间使用可信的内网连接。
- 自签名 HTTPS 环境可在明确了解风险后关闭证书校验。
- 1Panel v2 不同小版本的 API 参数及返回字段可能有差异，正式使用前应在目标小版本完成联调。

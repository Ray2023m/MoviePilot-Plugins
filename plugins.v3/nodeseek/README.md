# NodeSeek签到·修改版

基于 [JinxJie/MoviePilot-Plugins](https://github.com/JinxJie/MoviePilot-Plugins) 的 NodeSeek 签到插件 3.1.0 修改，遵循 GPL-3.0，保留原作者署名。

## 修改内容（3.1.1）

- 修复 Cookie 失效后，浏览器重试撞 Cloudflare 挑战会把 `cookie_invalid` 判定覆盖掉，导致账号密码刷新永远触发不了的问题
- 账号密码刷新不再受「优先使用现有 Cookie」开关限制
- 刷新拿到新 Cookie 后仍找不到用户时，用浏览器带完整新 Cookie 再签一次
- 浏览器签到失败时不把浏览器 Cookie 写回配置，避免污染登录态
- 登录失败时显示接口返回的具体原因

插件 ID 与配置前缀与原版一致，覆盖安装保留原有配置。

## 安全审查与修复（3.1.1）

- 原版把系统代理完整 URL（含代理账号密码）明文写入日志，修改版日志/通知统一脱敏 URL userinfo
- 异常信息、登录失败原因同样脱敏，账号名日志只保留首字符
- 打码服务地址加白名单（仅 api.yescaptcha.com / api.2captcha.com），防止配置被篡改后把打码密钥发到陌生服务器
- 审查确认：Cookie 值、账号密码、打码密钥均不进日志（只记字段名）；无 eval/exec/子进程；外部请求仅 NodeSeek 与所选打码服务；前端无第三方请求
- 注意：账号密码、Cookie、打码密钥仍以明文存于 MoviePilot 插件配置，这是宿主机制，务必保护好 MoviePilot 管理员账号与配置目录

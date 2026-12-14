# Picora 插件仓库

[Picora](https://github.com/Alnitak44/Picora) 的在线插件目录。客户端读取自动生成的 [index.json](index.json)，从插件作者的 GitHub Release 下载 ZIP，并校验插件身份、版本、大小和 SHA-256。

## 插件列表

<!-- catalog:start -->
| 插件 | 作者 | 版本 | 说明 |
| --- | --- | --- | --- |
| [布灵图床](https://github.com/Alnitak44/picora-plugin-buling) | Alnitak44 | 1.1.0 | 布灵图床（buling-imgbed）适配：账号密码登录获取 JWT 后上传，直链拼接 R2 自定义域名，支持云端删除。 |
| [初春图床 OneImg](https://github.com/alnitak44/picora-plugin-oneimg) | alnitak44 | 1.0.0-beta.1 | 连接自托管图床 OneImg（初春图床），用 API Token 上传，支持单张图片云端删除。 |
| [JSimages 图床](https://github.com/Alnitak44/picora-plugin-jsimages) | Alnitak44 | 1.0.0-beta.1 | 连接自建的 JSimages（Cloudflare R2 图床）服务，支持无需认证与账号密码两种上传方式。 |
| [兔兔图床 tutu.to](https://github.com/Alnitak44/picora-plugin-tutu-to) | Alnitak44 | 2.0.1 | 兔兔图床（tutu.to）：游客免登录上传，或填 API Key 走官方 API v2 长期保存。需 Picora 1.1.0+。 |
| [Remit.ee 图床](https://github.com/Alnitak44/picora-plugin-remit-ee) | Alnitak44 | 1.0.1 | Remit.ee 免费图床（img.remit.ee）适配：无需注册，单文件最大 20MB，支持图片、PDF 与视频。 |
| [Picmo 图床](https://github.com/Alnitak44/picora-plugin-picmo) | Alnitak44 & DeepSeek | 1.1.0 | Picmo 图床（picmo.cn）适配：可选游客上传（图片保留 1 小时）或 API Token 登录上传（长期保存）。 |
| [聚合图床](https://github.com/Alnitak44/picora-plugin-superbed) | Alnitak44 | 1.0.0 | 聚合图床（Superbed）上传：新建配置时可选 API Key 或账号密码登录两种鉴权方式。 |
| [蜜蜂图床](https://github.com/ENDDREAM-ZM/picora-plugin-beeimg) | ENDDREAM | 1.1.0 | 蜜蜂图床上传：默认游客免登录，可选填写访问令牌永久保存。 |
| [虾蹬公益图床](https://github.com/Alnitak44/picora-plugin-xiadeng) | Alnitak44 & DeepSeek | 1.1.0 | 连接 ai01.teleapi.top 虾蹬公益图床，使用 Linux DO 登录后的会话 Cookie 上传。 |
| [PICUI 图床](https://github.com/Alnitak44/picora-plugin-picui) | Alnitak44 | 1.0.1 | 支持游客上传，也可使用个人 Token 上传到 PICUI 账户。 |
| [ImgBB 图床](https://github.com/ruzmariN/picora-plugin-imgbb) | 迷迭香 | 1.0.1 | 使用 ImgBB API Key 上传图片并获取直链。 |
| [Telegraph-Image](https://github.com/Alnitak44/picora-plugin-telegraph-image) | Alnitak44 | 1.1.4 | 连接 cf-pages/Telegraph-Image 自建图床 |
| [ImgLoc 图床](https://github.com/Alnitak44/picora-plugin-imgloc) | Alnitak44 | 1.1.1 | ImgLoc 图片上传，自动获取刷新上传凭证。 |
| [CloudFlare ImgBed](https://github.com/NMOTP/picora-plugin-cfimgbed) | NMOTP | 1.1.1 | 连接自建的 CloudFlare ImgBed 图床，支持 API Token 或上传密码（authCode）鉴权。 |
| [简单图床](https://github.com/Alnitak44/picora-plugin-easyimages) | Alnitak44 & DeepSeek | 1.1.0 | 连接 EasyImages2.0 自建简单图床，用 API Token 上传，支持单张图片云端删除。 |
<!-- catalog:end -->

## 投稿与更新

详细步骤见 [贡献指南](CONTRIBUTING.md)；开发者可通过[退出收录](CONTRIBUTING.md#%E9%80%80%E5%87%BA%E6%94%B6%E5%BD%95)申请移除自己的插件。

1. 按 [Picora 插件协议](docs/PLUGINS.md)制作并测试 ZIP，在自己的公开 GitHub 仓库创建 Release，上传 ZIP 附件。仓库名和插件 ID 都可自由命名，不必带 `picora-plugin-` 前缀或 GitHub 用户名。
2. Fork 本仓库，在 `registrations/<插件 ID>.json` 新增一份登记文件，然后提交 PR。[通用登记示例](examples/io.github.example.picora.demo.json)可作为起点。
3. CI 从 Release 读取 ZIP，检查 ID、运行时、请求权限和包结构，并自动生成 `index.json` 与上面的表格。维护者审核首发插件及其请求权限后合并。
4. 后续发布新版本的 ZIP 即可。仓库计划每小时检查 Release；若请求权限发生变化，需要通过 PR 更新登记文件并接受审核。

投稿时无需手填下载 URL、ZIP 大小或 SHA-256。这些值仍保留在机器生成的 `index.json` 中，供客户端安全下载。插件源码与许可证归作者维护；目录使用 [MIT](LICENSE) 协议。

## 文档

[插件开放说明](docs/%E6%8F%92%E4%BB%B6%E5%BC%80%E6%94%BE%E8%AF%B4%E6%98%8E.md) · [插件协议](docs/PLUGINS.md) · [插件提交流程](docs/%E6%8F%92%E4%BB%B6%E6%8F%90%E4%BA%A4%E6%B5%81%E7%A8%8B.md) · [贡献指南](CONTRIBUTING.md)


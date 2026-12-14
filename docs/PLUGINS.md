# 插件开发文档

Picora 原生插件使用 **ZIP 包 + 声明式 HTTP 请求**，不执行脚本。每个插件注册一个图床类型，用户可为同一类型建立多组独立配置。

[基础模板](https://github.com/Alnitak44/Picora/tree/main/plugins/template) · [Telegraph-Image 插件](https://github.com/Alnitak44/telegraph-image-host) · [插件提交流程](插件提交流程.md)

## 目录

- [协议版本](#协议版本)
- [插件包与元信息](#插件包与元信息)
- [程序入口与能力声明](#程序入口与能力声明)
- [配置字段](#配置字段)
  - [输入限制](#输入限制)
- [多登录方式](#多登录方式)
- [属性标签](#属性标签)
- [网络与文件权限](#网络与文件权限)
- [HTTP 请求与响应](#http-请求与响应)
  - [请求体](#请求体)
  - [条件 JSON 字段](#条件-json-字段)
  - [响应解析与业务判断](#响应解析与业务判断)
  - [响应 URL 模板](#响应-url-模板)
  - [重定向](#重定向)
- [前置请求与凭证](#前置请求与凭证)
  - [响应导出](#响应导出)
  - [凭证缓存](#凭证缓存)
  - [受控刷新](#受控刷新)
- [单张图片删除](#单张图片删除)
- [模板与资源](#模板与资源)
- [更新与安全边界](#更新与安全边界)
- [打包与发布](#打包与发布)

## 协议版本

| 运行时 | 程序版本 | 最低 Picora 版本 | 功能 |
| --- | --- | --- | --- |
| `http-v1` | `schemaVersion: 1` | `1.0.0` | 基础单次上传 |
| `http-v2` | `schemaVersion: 2` | `1.0.1` | 前置请求、凭证缓存、业务判断、受控刷新与单张删除 |
| `http-v2` + `conditional-json-fields` | `schemaVersion: 2` | `1.0.4` | 按配置值选择 JSON 请求字段 |
| `config[].role` | `schemaVersion: 1 / 2` | `1.0.8` | 从字段语义推导插件属性标签 |
| `http-v2` + `auth-modes` | `schemaVersion: 2` | `1.1.0` | 同一图床提供多种登录方式 |
| `config[].input` | `schemaVersion: 1 / 2` | `1.1.0` | 限制配置输入字符并给出校验提示 |
| `http-v2` + `response-url-template` | `schemaVersion: 2` | `1.1.1` | 用配置值与响应值拼接图片直链 |
| `http-v2` + `delete-credentials` | `schemaVersion: 2` | `1.1.1` | 删除请求复用登录前置请求与凭证缓存 |

`plugin.json` 的 `runtime` 必须与入口程序的 `schemaVersion` 对应。发布到插件仓库时，登记文件的 `minAppVersion` 应覆盖插件使用的全部能力：使用 `role` 时不得低于 `1.0.8`，使用 `authModes` 或 `config[].input` 时不得低于 `1.1.0`，使用响应 URL 模板或删除凭证时不得低于 `1.1.1`；旧版本会因未知字段拒绝安装。插件属性标签由字段的 `role` 推导，登记文件不需要声明。

未知程序字段、不支持的运行时或能力、越权模板引用均会在安装阶段报错，不会忽略关键字段。PicGo 的 Node.js 插件不能直接作为 Picora 原生插件安装。

### 按版本选择最低支持版本

| 插件使用的功能 | 建议 `minAppVersion` |
| --- | --- |
| 基础上传、配置字段、单次 HTTP 请求 | `1.0.0` |
| 前置请求、凭证缓存、业务条件、受控刷新、逐跳重定向、云删除 | `1.0.1` |
| 条件 JSON 字段 | `1.0.4` |
| `config[].role` 属性推导 | `1.0.8` |
| 多登录方式、配置输入限制 | `1.1.0` |
| 响应 URL 模板、删除凭证、30 天凭证缓存 | `1.1.1` |

一个插件使用多项能力时，取表中的最高版本。程序里实际使用的字段仍须在 `requires` 中声明对应能力；`role` 与 `config[].input` 属于配置字段结构，由安装器按最低版本校验。

## 插件包与元信息

```text
host.picora-plugin.zip
├── plugin.json
├── uploader.json
├── readme.md
└── assets/
    └── icon.svg
```

| 文件或目录 | 用途 |
| --- | --- |
| `plugin.json` | 插件名称、版本、作者、入口与图标等元信息 |
| `uploader.json` | 声明配置字段、权限与 HTTP 请求；文件名由 `entry` 指定 |
| `readme.md` | 面向用户的插件介绍、配置说明与使用教程，使用 UTF-8 编码 |
| `assets/` | 图标、教程配图及请求所需的静态资源；资源内容不会执行 |

这些文件放在 ZIP 根目录，不要额外套一层插件文件夹。路径区分大小写，使用 `/`；`assets/` 可以为空。

### 元信息示例

```json
{
  "packageVersion": 1,
  "runtime": "http-v2",
  "entry": "uploader.json",
  "id": "io.github.example.host",
  "name": "Example Host",
  "version": "1.0.0",
  "description": "Example 图床",
  "author": "Author",
  "repository": "https://github.com/Author/Plugin",
  "icon": "assets/icon.svg",
  "mark": "EX",
  "color": "#6377E8"
}
```

### 元信息参数

| 参数 | 类型 | 必填 | 功能与用法 |
| --- | --- | --- | --- |
| `packageVersion` | 整数 | 是 | ZIP 包格式版本，当前固定为 `1` |
| `runtime` | 字符串 | 是 | 使用 `http-v1` 或 `http-v2`，与入口程序的 `schemaVersion` 对应 |
| `entry` | 字符串 | 是 | 包内 JSON 程序路径，例如 `uploader.json`；不能指向 `plugin.json` 或 `assets/` |
| `id` | 字符串 | 是 | 插件唯一标识，使用小写反向域名格式，最长 80 字符；发布后保持稳定。只需全局唯一，不强制绑定 GitHub 用户名，也不要求与仓库名相关 |
| `name` | 字符串 | 是 | 插件与图床类型的显示名称，最长 60 字符 |
| `version` | 字符串 | 是 | 插件版本，使用 SemVer，例如 `1.0.0`，最长 30 字符 |
| `description` | 字符串 | 是 | 功能简介，最长 160 字符 |
| `author` | 字符串 | 是 | 作者或维护者名称，最长 80 字符 |
| `repository` | 字符串 | 否 | 源码仓库地址；与 `homepage` 均须为 HTTP/HTTPS URL，不能含账号密码 |
| `homepage` | 字符串 | 否 | 项目主页地址；应用的 GitHub 入口仅识别 `https://github.com/…`，优先使用 `repository` |
| `icon` | 字符串 | 否 | 指向 `assets/` 中的 PNG、JPEG、WebP、GIF 或 SVG，例如 `assets/icon.svg` |
| `mark` | 字符串 | 否 | 无图片图标时的文字标识，1–3 字符，默认 `P`，会转为大写 |
| `color` | 字符串 | 否 | 标识颜色，格式为 `#RRGGBB`，默认 `#6377E8` |

插件仓库构建时会从 ZIP 中提取 `icon`，单独生成在线图标缓存，客户端无需下载完整插件包即可在仓库列表展示图标。图标不能超过 128 KB；建议使用正方形 SVG 或透明 PNG。图标缺失或加载失败时回退到 `mark`。

## 程序入口与能力声明

入口程序负责描述请求，名称、版本和作者等元信息由 `plugin.json` 提供。

| 参数 | 类型 | 必填 | 用途 |
| --- | --- | --- | --- |
| `schemaVersion` | 整数 | 是 | `http-v1` 使用 `1`，`http-v2` 使用 `2` |
| `permissions` | 对象 | 是 | 声明网络目标与文件权限 |
| `config` | 数组 | 是 | 用户可填写的配置字段；无需配置时使用 `[]` |
| `upload` | 对象 | 是 | 上传请求及图片链接解析规则；使用 `authModes` 时由每种方式分别声明 |
| `delete` | 对象 | 否 | 单张云端图片的删除请求；可放到 `authModes` 中按方式声明 |
| `prepare` | 数组 | 否，v2 | 上传前按顺序执行的请求，最多 4 步 |
| `requires` | 字符串数组 | 否，v2 | 声明依赖的运行时能力；未知能力拒绝安装 |
| `authModes` | 数组 | 否，v2 | 多登录方式，1–8 项；与 `auth-modes` 能力同时声明 |

### 能力名称

| 能力 | 用途 | 最低 Picora 版本 |
| --- | --- | --- |
| `prepare` | 有序前置请求与响应变量导出 | `1.0.1` |
| `credential-cache` | 按配置组隔离凭证缓存 | `1.0.1` |
| `response-conditions` | 判断业务成功条件并提取错误信息 | `1.0.1` |
| `credential-refresh` | 明确凭证失效后刷新，并最多重试一次 | `1.0.1` |
| `safe-redirects` | 逐跳校验重定向目标和权限 | `1.0.1` |
| `scoped-delete` | 绑定原配置及单张图片的删除操作 | `1.0.1` |
| `conditional-json-fields` | 按文本配置选择前置 JSON 请求的字段；使用时必须声明 | `1.0.4` |
| `auth-modes` | 同一图床的多种登录方式及各自的请求链 | `1.1.0` |
| `response-url-template` | `response.urlTemplate` / `thumbnailTemplate` 用配置与响应值拼接链接 | `1.1.1` |
| `delete-credentials` | `delete.credentials.steps` 复用前置请求与凭证缓存 | `1.1.1` |

例如，需要前置认证和条件字段时，在程序根部设置 `"requires": ["prepare", "conditional-json-fields"]`。

## 配置字段

`config` 最多包含 30 个字段。字段的 `key` 在本插件中唯一，模板通过 `${config.<key>}` 读取当前配置组的值。

| 参数 | 类型 | 必填 | 功能与用法 |
| --- | --- | --- | --- |
| `key` | 字符串 | 是 | 字段键，匹配 `[A-Za-z][A-Za-z0-9_]{0,39}`；更新插件时保持稳定 |
| `label` | 字符串 | 是 | 配置表单中的名称，最长 50 字符 |
| `type` | 字符串 | 否 | `text` 文本、`secret` 密码或 Token、`toggle` 开关、`select` 选项；默认 `text` |
| `hint` | 字符串 | 否 | 输入提示 |
| `required` | 布尔值 | 否 | 是否必须填写，默认 `false` |
| `default` | 字符串、数字或布尔值 | 否 | 初始值；`toggle` 默认 `false` |
| `options` | 字符串数组 | `select` 必填 | 可选值列表，不能为空 |
| `role` | 字符串 | 否 | 字段语义，用于生成插件属性标签；未知值会被忽略 |
| `input` | 对象 | 否 | 输入限制，仅支持 `text` / `secret` 字段；用于过滤字符并显示校验提示 |

### 输入限制

插件可按字段限制用户输入。`input.allow` 必须是单个字符集 `[...]`，客户端用 `FilteringTextInputFormatter.allow` 过滤字符，并在已有值不符合规则时显示提示。

```json
{
  "key": "path",
  "label": "目录",
  "type": "text",
  "input": {
    "allow": "[A-Za-z0-9._/-]",
    "message": "只能使用字母、数字、点、斜杠、下划线和连字符"
  }
}
```

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `allow` | 字符串 | 是 | 允许字符集，1–200 字符，必须写成 `[...]` 形式，例如 `[a-z0-9-]`；不支持量词或锚点 |
| `message` | 字符串 | 否 | 校验失败提示，最长 80 字符；省略时显示通用提示 |

常用字符集：

| 场景 | `allow` |
| --- | --- |
| 数字 | `[0-9]` |
| 字母、数字、下划线和连字符 | `[A-Za-z0-9_-]` |
| 目录或对象前缀 | `[A-Za-z0-9._/-]` |
| 十六进制色值 | `[0-9a-fA-F#]` |

行为约定：

- 输入时实时过滤，不合法字符不会进入输入框；粘贴的多余字符同样会被剔除。
- 空值不触发格式错误，`required: true` 时由必填校验单独提示。
- 校验在必填之后执行；旧配置或粘贴的已有值不合规时，保存会被阻止并在字段下方显示 `message`。
- 只影响配置表单，不改变请求模板和 `${config.<key>}` 的取值方式。
- 多个字段可以分别声明各自的规则，需与 `authModes[].config` 中的字段一致。

该功能为可选项，无需声明 `requires` 能力；使用后请把登记文件的 `minAppVersion` 提到 `1.1.0`，否则旧客户端会在安装阶段因未知字段拒绝该插件。

## 多登录方式

同一图床支持游客、Token、账号密码等多种鉴权方式时，用 `authModes` 合并为一个插件。用户新建配置时先选择登录方式，表单只显示公共字段和该方式的字段。

```json
{
  "schemaVersion": 2,
  "requires": ["auth-modes", "prepare", "credential-cache"],
  "permissions": {
    "network": ["api.example.com"],
    "readSelectedFile": true
  },
  "config": [
    { "key": "baseUrl", "label": "服务地址", "role": "endpoint" }
  ],
  "authModes": [
    {
      "id": "guest",
      "label": "游客",
      "config": [],
      "upload": {
        "method": "POST",
        "url": "https://api.example.com/upload",
        "body": { "type": "multipart", "fileField": "image" },
        "response": { "url": "data.url" }
      }
    },
    {
      "id": "token",
      "label": "API Token",
      "config": [
        { "key": "token", "label": "Token", "type": "secret", "role": "token", "required": true }
      ],
      "upload": {
        "method": "POST",
        "url": "https://api.example.com/upload",
        "headers": { "Authorization": "Bearer ${config.token}" },
        "body": { "type": "multipart", "fileField": "image" },
        "response": { "url": "data.url" }
      }
    },
    {
      "id": "password",
      "label": "账号密码",
      "config": [
        { "key": "account", "label": "账号", "role": "account", "required": true },
        { "key": "password", "label": "密码", "type": "secret", "required": true }
      ],
      "prepare": [
        {
          "id": "login",
          "method": "POST",
          "url": "https://api.example.com/login",
          "body": {
            "type": "json",
            "fields": {
              "account": "${config.account}",
              "password": "${config.password}"
            }
          },
          "response": {
            "success": { "path": "ok", "equals": true },
            "exports": {
              "token": { "path": "data.token", "type": "string", "secret": true }
            }
          },
          "cache": { "ttlSeconds": 3600 }
        }
      ],
      "upload": {
        "method": "POST",
        "url": "https://api.example.com/upload",
        "headers": { "Authorization": "Bearer ${steps.login.token}" },
        "body": { "type": "multipart", "fileField": "image" },
        "response": { "url": "data.url" }
      }
    }
  ]
}
```

| 参数 | 类型 | 必填 | 功能与用法 |
| --- | --- | --- | --- |
| `id` | 字符串 | 是 | 方式标识，匹配 `[a-z][a-z0-9-]{0,31}`，在本插件内唯一；发布后保持稳定 |
| `label` | 字符串 | 是 | 登录方式名称，显示在下拉菜单中，最长 40 字符 |
| `config` | 数组 | 是 | 该方式独有的字段，最多 20 个；无独有字段时使用 `[]` |
| `prepare` | 数组 | 否 | 该方式的前置请求，最多 4 步 |
| `upload` | 对象 | 是 | 该方式的上传请求 |
| `delete` | 对象 | 否 | 该方式是否支持单张云端图片删除 |

规则：

- 根级 `config` 与 `prepare` 对所有方式生效；方式的 `prepare` 可读取根级前置请求导出的变量。
- 方式字段的 `key` 不能重复，也不能与根级字段或其他方式的字段重名。
- 方式字段与根级字段使用同一套字段参数，同样支持 `role`、`input` 等可选配置。
- 只能读取当前方式的字段和前置步骤；引用其他方式的数据会在安装阶段被拒绝。
- 客户端保存配置时写入内部字段 `authMode` 记录所选方式，插件不得声明名为 `authMode` 的配置字段。
- 只校验当前方式必填字段；未选方式的字段不会发送，也不会参与模板替换。
- 凭证缓存按插件、配置组、完整配置值和方式隔离；切换方式不会复用旧方式的凭证。
- 方式的 `delete` 独立生效；当前方式未声明 `delete` 时，客户端不提供云端删除。
- 未声明 `authModes` 的插件保持原有行为，无需修改。

使用 `auth-modes` 会把插件的最低版本要求提到 Picora `1.1.0`。

## 属性标签

插件在列表里显示的「需认证 / Token / 账号 / 自定义地址 / 云删除 / 测试版」不是单独填写的，而是从配置字段、请求声明和版本号推导出来的：

| 来源 | 标签 | 说明 |
| --- | --- | --- |
| `role: token` | Token | API Key、AccessKey |
| `role: account` | 账号 | 用户名、邮箱 |
| `role: endpoint` | 自定义地址 | 自建服务地址、S3 Endpoint |
| 根级或任一 `authModes[].delete` | 云删除 | 支持删除已上传到图床的图片 |
| 版本号带预发布后缀 | 测试版 | 例如 `1.2.0-beta.1` |

```json
"config": [
  { "key": "baseUrl", "label": "服务地址", "type": "text", "role": "endpoint", "required": true },
  { "key": "token", "label": "访问令牌", "type": "secret", "role": "token", "required": true }
]
```

判定规则：存在 `required` 为 `true` 的 `secret` 字段，或存在 `token` / `account` 角色时，显示「需认证」，否则「无需认证」；多登录方式会合并全部方式的字段共同判断。普通参数（存储桶、路径、开关）不需要 `role`。

「云删除」不来自 `role`，而来自程序是否声明了 `delete` 请求：根级或任一登录方式有 `delete` 就显示。相册里的「删除云端图片」按钮还会检查当前配置的登录方式是否支持删除。

「测试版」同样自动判断：`plugin.json` 的 `version` 带预发布后缀（如 `1.2.0-beta.1`）就显示，发布正式版本后自动消失；构建元数据 `1.2.0+build.5` 不算测试版。

`role` 只影响展示，不影响表单、请求或权限。未知角色会被客户端忽略，字段照常显示，因此以后新增角色不会让旧客户端安装失败，也不会把「需认证」误判成「无需认证」——认证状态来自字段本身，不来自角色列表。

## 网络与文件权限

```json
{
  "network": ["api.example.com", "config.baseUrl"],
  "readSelectedFile": true,
  "allowInsecureHttp": false,
  "deleteUploadedFile": false
}
```

| 参数 | 类型 | 默认值与约束 |
| --- | --- | --- |
| `network` | 字符串数组 | 必填，1–16 项。v2 使用明确主机名或 `config.<key>`；不能使用通配主机 |
| `readSelectedFile` | 布尔值 | 必须为 `true`；仅上传请求可读取用户选中的图片 |
| `allowInsecureHttp` | 布尔值 | 默认 `false`；每次请求及每一跳重定向均检查 |
| `deleteUploadedFile` | 布尔值 | 仅 v2，默认 `false`；声明删除请求时必须设为 `true` |

`config.<key>` 须引用当前插件的非密码配置字段，并绑定用户填写 URL 的**协议、主机和端口**。v1 保留通配主机权限，新插件应使用明确端点。

删除上传记录时同步删除云端图片，需要用户在插件详情单独开启；安装和覆盖更新后，该授权默认关闭。图片详情中的“删除云端图片”需单独确认，只授权本次操作，不改变同步删除开关。

## HTTP 请求与响应

`upload`、`prepare[]` 和 `delete` 使用共同的请求字段。方法、文件访问及模板范围按操作类型限制。

| 参数 | 类型 | 功能与约束 |
| --- | --- | --- |
| `method` | 字符串 | 上传：`POST`/`PUT`/`PATCH`；前置：`GET`/`HEAD`/`POST`；删除：`GET`/`POST`/`DELETE`。默认前置 `GET`，其余 `POST` |
| `url` | 字符串 | 必填，HTTP/HTTPS URL，支持模板；不能含账号密码或锚点 |
| `headers` | 对象 | 请求头，最多 64 项；禁止 `Host`、`Content-Length`、代理与连接控制头 |
| `query` | 对象 | 查询参数，最多 64 项，支持模板 |
| `body` | 对象 | 上传必填；前置和删除省略时不发送请求体 |
| `response` | 对象 | 上传必填图片链接路径；前置和删除不要求图片链接 |
| `timeoutSeconds` | 整数 | 包含重定向的总期限，5–300 秒，默认 `60` |
| `followRedirects` | 布尔值 | 是否允许重定向，默认 `false` |
| `maxRedirects` | 整数 | 仅 v2，最多允许的跳转次数，0–5，默认 `5` |
| `errors` | 对象 | HTTP 状态码到错误提示的映射，例如 `{"401": "Token 无效"}`，最多 64 项 |
| `refreshCredentials` | 对象 | 仅 v2 上传可用，见[受控刷新](#受控刷新) |
| `credentials` | 对象 | 仅 v2 删除可用，`steps` 列出删除要复用的前置步骤，见[单张图片删除](#单张图片删除) |

### 请求体

| `body` 参数 | 类型 | 功能与用法 |
| --- | --- | --- |
| `type` | 字符串 | 请求体格式，默认 `multipart`；可选类型见下表 |
| `fileField` | 字符串 | `multipart` 的图片文件字段，默认 `file`；不能与 `fields` 重名 |
| `fields` | 对象 | 固定请求参数，默认 `{}`；支持递归对象、数组和模板 |
| `conditionalFields` | 数组 | 按条件加入的 JSON 字段，1–32 项；仅 v2 前置 JSON 请求可用 |

| `type` | 请求内容 | 适用操作 |
| --- | --- | --- |
| `multipart` | 图片文件与 `fields` 中的附加参数 | 上传 |
| `json` | `fields` 构成的 JSON 对象；前置请求可追加条件字段 | 上传、前置、删除 |
| `form` | 将 `fields` 编码为表单 | 上传、前置、删除 |
| `binary` | 选中图片的原始字节 | 上传 |
| `none` | 不发送请求体 | 上传、前置、删除 |

`GET` 和 `HEAD` 必须不带请求体。前置和删除操作不能发送文件。

### 条件 JSON 字段

**最低版本：Picora `1.0.4`；必需能力：`conditional-json-fields`。**

条件字段不改变 `fields` 的行为。条件不成立时，字段**完全不加入请求体**；不会发送 `null` 或空字符串，也不会渲染该字段的 `value`。

| `conditionalFields[]` 参数 | 类型 | 功能与约束 |
| --- | --- | --- |
| `key` | 字符串 | 要加入的 JSON 键，1–128 字符，不含控制字符；不能与固定字段或其他条件字段重名 |
| `value` | JSON 值 | 条件成立时发送的值，支持模板、对象、数组和标量 |
| `when.config` | 字符串 | 当前插件中已声明的 `text` 配置键，例如 `account`；不能引用密码、开关或选项字段 |
| `when.contains` | 字符串 | 配置文本包含此字符串时成立，区分大小写 |
| `when.notContains` | 字符串 | 配置文本不包含此字符串时成立，区分大小写 |

`contains` 与 `notContains` 必须二选一，匹配字符串长度为 1–256 字符。此能力只支持 `prepare[].body` 且 `type: "json"`。

以下请求体演示聚合图床登录：`account` 为 `text`，`password` 为 `secret`。

```json
{
  "type": "json",
  "fields": {
    "password": "${config.password}",
    "remember_me": false
  },
  "conditionalFields": [
    {
      "key": "email",
      "value": "${config.account}",
      "when": {"config": "account", "contains": "@"}
    },
    {
      "key": "username",
      "value": "${config.account}",
      "when": {"config": "account", "notContains": "@"}
    }
  ]
}
```

将这个 `body` 用于 `POST https://www.superbed.cn/api/v1/auth/login`，在程序根部声明所需 `requires`，并按接口的实际响应设置 `response` 和导出变量。

| `account` 示例 | 发出的 JSON |
| --- | --- |
| `alice@example.com` | `{"email":"alice@example.com","password":"…","remember_me":false}`，不含 `username` |
| `alice` | `{"username":"alice","password":"…","remember_me":false}`，不含 `email` |

### 响应解析与业务判断

响应路径支持 `data.url`、`items[0].url`、`[0].src`，不支持完整 JSONPath。相对图片链接按最终请求 URL 解析。

```json
{
  "successStatuses": [200],
  "success": {"path": "ok", "equals": true},
  "errorMessage": "message",
  "errorCode": "code",
  "url": "data.url",
  "deleteKey": "data.deleteKey"
}
```

| `response` 参数 | 适用操作 | 用途与默认值 |
| --- | --- | --- |
| `successStatuses` | 全部 | 可接受的 HTTP 状态码，只能为 2xx；上传默认 `[200, 201]`，前置和删除默认全部 2xx |
| `success` | 全部，v2 | 业务成功条件；与 HTTP 状态条件须同时成立 |
| `errorMessage` | 全部，v2 | 响应中的错误消息路径，提取后脱敏 |
| `errorCode` | 全部，v2 | 响应中的错误码路径 |
| `url` | 上传，必填 | 图片链接路径 |
| `thumbnail` | 上传 | 缩略图链接路径 |
| `urlTemplate` | 上传，v2 | 图片直链模板，在 `url` 取值后渲染；需 `response-url-template` |
| `thumbnailTemplate` | 上传，v2 | 缩略图模板，在 `thumbnail` 取值后渲染；需同时声明 `thumbnail` |
| `deleteKey` | 上传 | 单张图片的删除凭证路径，不能返回列表或对象 |
| `deleteUrl` | 上传，v2 | 单张图片的删除 URL 路径 |
| `exports` | 前置，v2 | 显式导出供后续请求使用的变量，见[响应导出](#响应导出) |

`success` 包含一个 `path`，并从以下操作中选择一个：

| 操作 | 值类型 | 判定方式 |
| --- | --- | --- |
| `equals` | 字符串、数字、布尔值或 `null` | 按原始类型比较，不做字符串或数字转换 |
| `exists` | 布尔值 | `true` 要求路径对应值非 `null`；`false` 要求为空或不存在 |
| `containsAny` | 字符串数组 | 匹配其中任一关键词，忽略大小写；1–8 项，每项 2–80 字符 |

### 响应 URL 模板

只返回文件名、对象键或哈希的图床，可用 `urlTemplate` 在解析出的值之后再拼一次。模板先取 `url` 路径，再渲染模板，最后仍按最终请求 URL 解析相对链接。

```json
{
  "successStatuses": [200],
  "url": "data.filename",
  "urlTemplate": "${normalizeBaseUrl(config.cdnBase)}/${response.url}"
}
```

模板可用 `${value}` 或 `${response.url}` 代表 `url` 刚解析出的值，用 `${response.<路径>}` 读取完整上传响应的其它字段，并可与 `${config.*}`、`${steps.*}` 组合。模板只能引用已声明的配置字段、前置导出与响应本身，不能读取 `file.*`、`upload.*` 或包内资源。

`thumbnailTemplate` 用法相同，只能引用 `${value}` 与 `${response.*}`，且必须同时声明 `thumbnail` 路径。渲染结果为空或超长时停止上传，不写入记录。

### 重定向

重定向默认关闭，启用后每一跳仍检查网络权限和 HTTP 权限。请求不继承全局 Cookie、请求头或查询参数。

- **跨来源跳转**：仅允许无请求体的 `GET`/`HEAD`；移除全部自定义头和原查询参数，拒绝在 `Location` 中携带已知凭证。
- **同来源跳转**：`303`，以及 `POST` 的 `301`/`302`，转为无请求体 `GET`；其它要求重发请求体的跳转停止。
- **文件发送**：不允许跨来源重发文件，也不通过重定向重发上传请求体。

## 前置请求与凭证

`prepare` 最多 4 步，按顺序执行。每步须有唯一的 `id`，格式与配置字段键相同，并至少声明一个响应导出变量。

前置请求只能读取当前配置、包内资源和更早步骤的显式导出，不能读取图片。

```json
{
  "id": "auth",
  "method": "GET",
  "url": "https://api.example.com/token",
  "response": {
    "successStatuses": [200],
    "success": {"path": "ok", "equals": true},
    "errorMessage": "message",
    "exports": {
      "token": {"path": "token", "type": "string", "secret": true}
    }
  },
  "cache": {
    "ttlFrom": "ttl",
    "refreshBeforeSeconds": 30,
    "maxTtlSeconds": 3600
  }
}
```

后续请求通过 `${steps.auth.token}` 使用导出的凭证。

### 响应导出

`response.exports` 最多 16 项，键为导出变量名，格式与配置字段键相同。每项参数如下：

| 参数 | 类型 | 默认值与约束 |
| --- | --- | --- |
| `path` | 字符串 | 必填；JSON 字段路径或响应头名称，最长 120 字符 |
| `type` | 字符串 | `string`、`number` 或 `boolean`，默认 `string`；字符串值最多 4096 字符 |
| `source` | 字符串 | `json` 或 `header`，默认 `json` |
| `required` | 布尔值 | 默认 `true`；缺失必填值时停止上传 |
| `secret` | 布尔值 | 默认 `true`；将导出值视为凭证并用于错误脱敏 |

类型不符或前置请求业务失败时，停止上传，不缓存失败响应。

用于公开 CDN 域名、用户名展示等非敏感值时，可声明 `"secret": false`，避免错误信息中的公开值被替换为 `***`。非 secret 值不能写入认证类请求头；认证请求头只能引用 secret 导出。

### 凭证缓存

`cache` 可选；不声明时，每次上传都执行该前置请求。

| 参数 | 类型 | 默认值与约束 |
| --- | --- | --- |
| `scope` | 字符串 | 仅支持 `configuration`，也是默认值 |
| `ttlFrom` | 字符串 | 从响应 JSON 数值路径读取 TTL，单位为秒；与 `ttlSeconds` 二选一 |
| `ttlSeconds` | 整数 | 固定 TTL，1–2592000 秒（30 天）；与 `ttlFrom` 二选一 |
| `refreshBeforeSeconds` | 整数 | 提前刷新量，0–300 秒，默认 `30`；实际提前量不超过 TTL 一半 |
| `maxTtlSeconds` | 整数 | TTL 上限，1–2592000 秒，默认 `3600` |

响应 TTL 为 `0` 时不缓存；负数或非数值报错。缓存只存于内存，按插件程序与资源、配置组、配置值及前序导出隔离。

`1.1.1` 之前仅支持最长 86400 秒；使用更长 TTL 时请把 `minAppVersion` 提到 `1.1.1`，否则旧客户端会拒绝安装。

并发上传合并同一凭证获取请求。修改配置，或安装、更新、停用、卸载插件时，会清空缓存。

### 受控刷新

在 `upload.refreshCredentials` 中声明明确的凭证失效响应：

```json
{
  "steps": ["auth"],
  "statuses": [403],
  "condition": {"path": "message", "containsAny": ["凭证", "token"]},
  "maxAttempts": 1
}
```

| 参数 | 类型 | 功能与约束 |
| --- | --- | --- |
| `steps` | 字符串数组 | 必填，1–4 个前置步骤 ID；引用步骤必须有缓存 |
| `statuses` | 整数数组 | 默认 `[401]`，最多 8 项；仅支持 `200`、`201`、`400`、`401`、`403`、`409`、`410`、`422` |
| `condition` | 对象 | 使用响应条件语法；匹配明确错误码或凭证错误关键词，不能以 `ok == false` 作为重传条件 |
| `maxAttempts` | 整数 | 固定为 `1`，也是默认值 |

只有 `401` 可仅按状态判断，其它状态必须同时匹配凭证失效条件。规则应依据目标服务的实际响应设置。

> **重试边界：**刷新后最多重试一次，第二次失败即停止。已返回图片 URL、超时、断线和 5xx 不自动重传；前置和删除操作不自动重试。并发旧凭证失败不会撤销已经获取的新凭证。

## 单张图片删除

v2 删除由用户在图片详情中单独确认，或在已开启同步删除授权时从相册删除记录触发。单独删除云端图片会保留上传记录和本地文件；成功状态会保存，后续删除记录不再重复请求云端接口。

- 模板使用 `${upload.deleteKey}` 或 `${upload.deleteUrl}`，也可读取 `${upload.url}`；默认不提供 `config`、`steps`、`file` 或 `assets`。
- 上传记录须匹配插件、原配置组及配置修订；配置修改后停止删除，网络端点仍依据原配置校验。
- 缺失删除凭证或原配置时停止并保留记录，不使用其它配置作为后备。
- 插件不接收相册列表、目录或其它图床凭证；删除须同时通过 HTTP 与业务判断。

需要登录态才能删除的接口，在删除请求里用 `credentials.steps` 复用前置请求：

```json
{
  "method": "DELETE",
  "url": "${normalizeBaseUrl(config.baseUrl)}/image/delete",
  "headers": {"Authorization": "Bearer ${steps.login.token}"},
  "body": {"type": "json", "fields": {"files": ["${upload.deleteKey}"]}},
  "credentials": {"steps": ["login"]}
}
```

| 参数 | 类型 | 功能与约束 |
| --- | --- | --- |
| `credentials.steps` | 字符串数组 | 1–4 个前置步骤 ID，须在 `prepare` 或当前登录方式中定义；需 `delete-credentials` |

声明后，删除可读取 `${config.*}` 与 `${steps.*}`，但仅限列出的步骤。删除按声明顺序执行这些步骤，复用与上传相同的凭证缓存；缓存缺失或过期时重新登录。未列出的步骤变量在安装阶段即被拒绝。前置步骤之间存在依赖时，须把被依赖的步骤一并列出。

不写 `credentials` 时保持原有规则：删除请求不得读取 `config`、`steps`、`file` 或 `assets`。

## 模板与资源

| 表达式 | 值或用途 |
| --- | --- |
| `${config.key}` | 当前配置组中声明的字段 |
| `${steps.auth.token}` | 前序步骤显式导出的值，v2 |
| `${file.name}`、`${file.mime}`、`${file.bytes}`、`${file.base64}` | 选中图片的文件名、MIME 类型、字节或 Base64；`${file.path}` 仅 v1 可用 |
| `${upload.url}`、`${upload.deleteKey}`、`${upload.deleteUrl}` | 单张上传记录，供删除请求使用 |
| `${value}`、`${response.url}`、`${response.data.filename}` | 响应 URL 模板中刚解析出的值与完整上传响应，仅 `urlTemplate` / `thumbnailTemplate` 可用 |
| `${uuid}`、`${time.millis}`、`${time.unix}` | UUID、毫秒时间戳、秒时间戳 |
| `${base64(file.bytes)}`、`${sha256(file.bytes)}` | Base64 编码、SHA-256 摘要 |
| `${hmacSha256(config.secret,file.bytes)}` | HMAC-SHA256 |
| `${basicAuth(config.username,config.password)}` | Basic 认证；两项均空时返回空串，用于请求头时省略该头；只填一项则报错 |
| `${normalizeBaseUrl(config.baseUrl)}` | 规范化基础 URL |
| `${urlEncode(config.key)}` | URL 参数编码 |
| `${assets/data.bin}`、`${assetText(assets/template.txt)}` | 包内资源的字节或 UTF-8 文本 |

整串表达式保留原始类型；嵌入文本时转为字符串，字节转为 Base64。函数参数为变量，不支持脚本、嵌套函数、循环或动态文件路径。

`icon` 用于插件与图床列表。教程配图使用 `![图示](assets/example.png)`，不会自动加载远程图片；SVG 应包含自身需要的全部资源。

## 更新与安全边界

### 覆盖更新

同 ID 更新会替换程序、教程和资源，保留配置与启用状态。允许同版本重装，拒绝降级；插件版本遵循 SemVer，`id` 和 `config.key` 应保持稳定。更新后，云端删除权限需要用户重新开启。

`role` 只影响列表展示，不改变表单、请求或权限，因此调整它不需要重新审核权限；但首次使用 `role` 需要把 `minAppVersion` 提到 `1.0.8`，首次使用 `authModes` 需要提到 `1.1.0`。

### 资源限制

| 对象 | 上限 |
| --- | --- |
| 程序结构 | 5000 个节点、16 层嵌套；单个字符串 16384 字符 |
| ZIP 文件 | 10 MB；解压合计 20 MB；最多 128 个条目 |
| 包内文件 | 单文件 2 MB；元信息与程序各 1 MB；`readme.md` 512 KB |
| 上传图片 | 100 MB |
| HTTP 响应 | 1 MB |
| 凭证缓存与并发凭证请求 | 各最多 128 项 |

安装器拒绝路径穿越、链接文件、加密、CRC 错误与不支持的压缩方式。

### 权限边界

插件不能执行系统命令、枚举文件、读取其它配置组或直接删除本地文件。诊断记录插件、配置组、步骤、HTTP 状态及失败类型，不写入响应正文、请求头或凭证。

网络权限限制请求目标，但不能证明服务端接口没有破坏性副作用。插件仍能使用交给它的当前配置凭证；应审核来源，使用仅上传或单对象权限的凭证，不向第三方插件提供管理员密钥。ZIP 摘要用于完整性检查，不是作者身份签名；同 ID 更新也应核对来源。

凭证缓存按插件 ID、程序版本、程序与资源摘要、配置组及配置值共同隔离。不同插件即使使用相同的配置组 ID、前置步骤名或导出名，也不会复用彼此的凭证；更新插件、修改配置或清空缓存后，旧凭证立即失效。请求只携带当前插件当前操作声明的凭证。

`response.exports[].secret` 默认为 `true`。当导出值只用于拼接公开地址时可设为 `false`，但非 secret 导出不得出现在 `Authorization`、`Cookie`、`Token`、`API-Key` 等认证类请求头中；这类用途必须保留 `secret: true`。模板只能读取当前插件已声明的配置字段、当前操作可见的前置导出和响应路径，不能跨插件或跨配置组取变量。

### 目录审核边界

插件仓库会在每次构建时重新校验包结构与权限，但名称、简介、作者、图标和 `readme.md` 会随新版本自动同步，不需要重新审核。因此目录额外做两项检查：文案不得含引流诈骗类用语、`readme.md` 与 `homepage` 的链接只允许 GitHub 平台、插件自身已批准的请求主机或登记文件 `allowedLinks` 中的域名。插件名称在首次收录时由维护者人工审核；`network` 含 `*` 的插件会在构建时告警，这类插件可以改写请求目标，安装前应确认来源。

## 打包与发布

在项目根目录执行：

```powershell
.\tools\package-plugin.ps1 -SourceDirectory '.\plugins\my-host' -OutputPath '.\releases\plugins\my-host-1.0.0.picora-plugin.zip'
```

用户可从插件仓库、本地 ZIP 或下载 URL 安装插件；错误详情位于“设置 → 诊断日志”。

投稿登记与发布更新见[插件提交流程](插件提交流程.md)。

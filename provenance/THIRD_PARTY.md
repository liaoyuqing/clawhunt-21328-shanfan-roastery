# 第三方组件与许可证清单

运行时只依赖本机 Python 与 Node 运行时、SQLite 文件库及其标准库；无外部账号、无在线服务、无生产数据。

## Python（API 运行与测试）

| 组件 | 版本 | 许可证 | 用途 |
| --- | --- | --- | --- |
| fastapi | 0.115.6 | MIT | HTTP 路由与校验 |
| pydantic | 2.9.x（随 fastapi 0.115.6 解析） | MIT | 请求模型与字段约束 |
| starlette | 随 fastapi | BSD-3-Clause | ASGI 基础 |
| uvicorn | 0.32.1 | BSD-3-Clause | 本地 ASGI 服务 |
| tzdata | 2024.2 | Apache-2.0 | Windows 上的 IANA 时区数据 |
| pytest | 8.3.4 | MIT | 旧回归与独立 verifier（仅测试） |
| httpx | 0.28.1 | BSD-3-Clause | verifier HTTP 客户端（仅测试） |

## Node / 前端

| 组件 | 版本 | 许可证 | 用途 |
| --- | --- | --- | --- |
| react / react-dom | 18.3.1 | MIT | 界面 |
| react-router-dom | 6.28.0 | MIT | 路由 |
| @fontsource/inter | 5.1.0 | OFL-1.1（字体） / MIT（打包脚本） | 自托管 Inter 字体与 CSS |
| vite | 6.0.5 | MIT | 开发服务器与构建 |
| @vitejs/plugin-react | 4.3.4 | MIT | React 插件 |
| typescript | 5.7.2 | Apache-2.0 | 类型检查 |
| playwright | 1.66.0 | Apache-2.0 | 独立 verifier 的浏览器断言（仅测试） |

字体许可证原文见 `LICENSE-OFL-1.1.txt`（来自 `@fontsource/inter` 安装包内的 `LICENSE`），Inter 项目地址与版权声明保留在原文首行。
前端依赖树与精确版本以 `workspace/shanfan-roastery/web/package-lock.json`、`verifier/ui/package-lock.json` 为准；Python 精确版本见各 `requirements*.txt`。

## 原创声明

题面、三轮工单、契约、种子数据、界面文案、初始缺陷代码、参考修复与 verifier 均为本题包原创撰写；未复制任何既有客户项目、真实品牌、生产数据或第三方业务代码。

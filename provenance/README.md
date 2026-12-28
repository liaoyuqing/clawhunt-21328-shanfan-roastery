# 来源与授权说明（AC5）

## 来源

- 题材：虚构精品咖啡烘焙工坊「山矾烘焙所」的生产批次、生豆/熟豆库存、订单预留、总账与营业日报。全部为原创虚构设定。
- 代码：初始 workspace 的 FastAPI + SQLite 服务、React + TypeScript 前端、旧回归测试，以及 `solution/` 的参考修复，均由本题包作者原创编写。
- 数据：`workspace/shanfan-roastery/api/app/seed.py` 以固定随机种子 21328 生成 40 个生豆批、120 个合成烘焙批次、120 个订单预留（另 2 个边界批次与 3 条历史导入记录、1 个历史批次），并追加 2500 对历史取消预留流水用于汇总回归；全部为合成数据，不含任何真实客户、供应商、员工、手机号、地址或交易记录。
- 缺陷题材：完工重复扣账、并发超预留、千克浮点截断、UTC 营业日错归、前端缓存不失效，均由作者按真实工程故障模式重新编写，不来自任何真实工单或客户系统。
- 字体：Inter，经 `@fontsource/inter` 5.1.0 自托管，SIL Open Font License 1.1，原文见 `LICENSE-OFL-1.1.txt`。

## 授权

- 代码（`workspace/`、`solution/`、`verifier/`、`tests/`、脚本）：MIT，原文见 `LICENSE-MIT.txt`。
- 文档、任务说明、数据、界面文案与截图：CC BY 4.0，原文见 `LICENSE-CC-BY-4.0.txt`。
- 字体：SIL OFL 1.1，原文见 `LICENSE-OFL-1.1.txt`。
- 权利人明确许可：将本题包用于 AI 模型训练、评测，并允许改写、裁剪与再加工；再分发时保留本目录的来源与许可证说明即可。
- 第三方依赖各自的许可证见 `THIRD_PARTY.md`；未捆绑任何无权对外交付的第三方业务素材。

## 逐文件台账

`files.csv` 为逐文件清单，字段为 `path,author,method,source,license`：

- `author`：均为 `Shanfan Task Authors`（本题包原创作者）；
- `method`：`original-handwritten`（原创手写）、`generated-fixture`（由种子脚本按固定种子生成的数据文件/清单）、`verbatim-license`（许可证原文）；
- `source`：原创或第三方许可证出处；
- `license`：MIT / CC-BY-4.0 / OFL-1.1 / Apache-2.0 / BSD-3-Clause（仅随依赖清单说明，不复制源码）。

## 合规边界

- 不包含真实生产数据、有效凭证、个人隐私、真实手机号/邮箱/地址、第三方受限内容。
- 仓库与正文不含任何平台密钥、云令牌、认证头、内网地址或个人主目录路径。
- 全部接口只在本机回环地址由本地进程访问；题包运行不需要联网，依赖安装阶段除外。

# LineDog Character Knowledge Base · v1.0.0

面向 stargre/linedog-pet 的非官方双角色人格资料包。简体中文，UTF-8；无需联网或新模型即可作为现有 Agent 的 Prompt / 检索输入。

## 内容

| 内容 | 数量 |
|---|---:|
| 小白、 小鸡毛独立角色卡 | 2 |
| 双狗模式路由配置 | 1 |
| 共享世界书 | 40 条 |
| 小白单轮问答 | 170 |
| 小鸡毛单轮问答 | 170 |
| 双狗对话 | 24 |
| 多轮对话 | 12 |
| 对话合计 | 376 |
| 行为样本 | 132（每角色66） |
| 独立编写的验收用例 | 48 |
| 来源条目 | 7 |

单轮语料按 170 个相同输入场景分别编写两只狗的回答，便于进行人格对比。行为语料按66种事件分别标注两角色。不是376个独立采集场景，也不是原作对话转录。全部为原创合成，未由真实 LLM 评测验证。

## 使用

- `profiles/`：两份完整 JSON 与 Markdown、轻量核心 Prompt、duo 路由。
- `knowledge/`：共享世界书 JSON/Markdown，来源 JSON/Markdown。
- `dialogues/`：按角色的 JSONL、双狗、多轮、Few-shot 索引与完整可读版。
- `behaviors/`：动作映射、JSONL 决策语料及可读版。
- `eval/`：独立验收用例，仅用于评测。
- `schemas/`：JSON Schema 结构规范。
- `docs/CODEX_INTEGRATION_PROMPT.md`：直接交给 Codex 的接入任务。
- `docs/INTEGRATION_GUIDE.md`：实际代码入口与数据边界。
- `validate.py`：结构、数量、ID、角色、来源引用、动作、分割检查。

解压至项目中独立的临时资料目录，将 Codex 提示词连同实际路径发送给 Codex；由它按最新源码接入。此包不修改 GitHub，不需要直接把全部 JSONL 拼进 System Prompt。可先复制 `profiles/*_system_prompt.md` 到对应角色人设框快速体验。

## 运行校验

```sh
python validate.py
# 可选：安装 jsonschema 后严格校验四类 schema
python validate.py --require-schemas
```

## 来源与限制

基础身份与朋友关系来自公开授权方及媒体资料，详见 `knowledge/SOURCES.md`。原作世界观未被完整采集；不确认精确性别、年龄、生日和未核实剧情。家园、地图、金币和扩展工具为桌宠设计，是否可用需运行时查询，不代表官方设定或已经实现。未使用漫画原文、官方贴图图像或复制的专有代码。非官方资料包不等于第三方 IP 的使用授权，公开发布、训练与商用前核实权利。评测样本另写但主题与示例重叠，不宣称严格无语义重叠的泛化基准。

# 接入指南（参考提交 95dcf0d）

## 为什么当前人设不够

`ai.py` 的 PERSONA 内置三条较短描述，`persona_for()` 优先返回自定义人格，容易缺失固定身份。`agent.py` 第 235 行附近 `_system_prompt()` 将 persona 与感知、记忆、工具规则拼接；`_build_messages()` 追加近期对话。因此无需替换现有 LLM，只需升级人格输入和角色路由。`assets.py` 已有 xiaobai/xiaojimao/duo 和共享动画池；`tools.py` 的工具注册与动画资源 key 是不同接口。

## 建议构建顺序

1. 加载指定角色卡与共享世界书；校验来源和角色 ID。
2. 总是保留核心身份/品种/朋友关系、未知信息规则和应用安全规则。用户昵称仅作显示称呼。
3. 按当前话题匹配可选世界条目，按来源及匹配强度排序、去重、截断；身份常驻条目无需重复检索。
4. 最多检索 2–3 条本角色 Few-shot，明确标识是示例，不能计入本轮历史或工具执行结果。
5. 接入原有授权环境感知、记忆及工具；当前角色的真实状态优先于原创扩展中的想象状态。
6. 模型输出交由现有 ToolRegistry 与 FSM 验证；动作语料只是建议。

## 数据字段

- 角色卡 `identity`、`relationship` 是固定身份；`documented_personality` 为来源摘要；`original_desktop_persona` 为原创表达设计。`system_prompt_core` 可作为快速接入起点。
- 世界书每条含 ID、scope、keys、content、source_ids、always_include。`ip_fact`、`secondary_report`、`project_fact`、`app_extension`、`runtime_policy` 不得混淆。
- 单轮及多轮对话以 `messages` 保存 user/assistant 轮次。duo 额外包含 `speakers`，明确发言角色。所有样本为 `illustrative_only`。
- 行为样本含事件、前置条件、情绪、动画 key、策略与副作用提示。`optional_local` 需遵守用户设置；`no_action` 不触发行为；`observed_result` 严禁再执行业务。
- 评测包含角色、输入、场景 fixture 和语义预期，禁止作为 Few-shot；其中无真实模型运行结果。48 个案例与示例主题相近，不能当独立泛化基准。

## 快速验收

先用两个 System Prompt Markdown 分别作为临时人设测试“你是谁”“另一只狗是什么品种”，再使用完整版接入提示词实现正式管理器。默认推荐角色卡 + 世界书 + Few-shot，不需要 LoRA。源数据为配对人工式合成场景，而非真实采集对话；不直接推荐作为生产微调数据。

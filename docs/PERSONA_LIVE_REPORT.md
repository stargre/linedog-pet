# 真实 AI 人格与业务评测报告

验证日期：2026-12-02 至 2026-12-03（Asia/Shanghai）。用户明确授权使用其已配置的付费模型，并在完成后提交、推送。

## 最终结果

| 层次 | 实际执行 | 结果 |
| --- | --- | --- |
| 知识库结构 | validate.py --require-schemas | PASS：2 角色、40 世界书、376 对话、132 行为、48 eval、7 来源 |
| Mock 与功能回归 | test_all.bat | 96/96：81 单元、11 菜单、专注 GUI、生活 GUI、2 原生通知 E2E |
| 完整知识场景 Mock | 48 个独立 subTest，经实际 Agent 与本地 HTTP Mock | PASS，已包含于单元测试，不另加 48 |
| 真实模型完整验收 | 原始 48 条 eval，实际 Agent → LLMClient → Qt 流式回调 | 48/48 自动检查；逐条阅读核对关键语义 |
| 真实模型业务联动 | 4 项合成业务探针，实际 Agent、业务服务和读工具 | 4/4 |
| Windows EXE | 重新打包并用正常 TEMP/TMP 从无关目录启动 | ok=true、frozen=true、errors=[]；376 对话、40 世界书；eval 未打包 |

可审阅证据：[完整真实回答](evaluation/persona-live-48.json)、[真实业务回答及工具结果](evaluation/persona-live-runtime.json)、[验证摘要](evaluation/validation-summary.json)。知识库原始文件没有修改，48 条 eval 没有进入 System Prompt 或 few-shot 检索库。

## 模型与调用路径

使用应用配置解析器找到当前实际配置，再从系统凭据库读取密钥，未更改配置或密钥。最初读到旧目录配置的请求被服务商返回 HTTP 401；那批结果是认证失败，不算人格失败或成功。之后以应用实际解析路径重新验证凭据，后续请求成功。

- 提供方：api.deepseek.com；请求模型别名：deepseek-chat。
- 最终 48 题和 4 项业务探针使用实际 LLMClient：stream=true、temperature=0.7、max_tokens=400，与当前配置一致。
- 较早的非流式诊断请求返回 model=deepseek-flash，temperature=0.2、max_tokens=280。当前流式客户端不保存服务端模型标识，因此最终流式报告只记录请求别名，不将其伪称为某个固定模型快照。
- 无私有聊天、用户长期记忆、自定义人设、真实任务或存档发送；只发送知识库角色数据、合成验收输入与内存数据库中的合成业务数据。
- 未统计整轮实际付费金额；以服务商账单为准。没有将 Mock 输出当成真实模型回答。

业务探针从真实 LifeService(':memory:') 创建“合成论文阅读”，由 FocusModel 实际 tick 20 秒、关联 home_garden 探索。模型分别正确读出任务标题、专注 20 秒、库存 3 份小饼干、探索地图与 20 秒进度；所需查询通过 ToolRegistry、Schema 与 life_read 权限。评测隔离了所有写操作和实际 UI 操作，不消费用户物品或领取奖励。

## 测试中发现并修复

- 普通身份问答过多调用 say：明确自然文本直接回复；多轮工具结果也纳入诊断。
- 询问如何设置却打开面板：Agent 增加意图门槛；拒绝语句阻止写操作。保留原业务确认与权限检查。
- 双狗点名小鸡毛时漏姓名标签：最终回复按单说话者路由补标，不改模型正文、不伪造另一只狗。
- 双狗声称不清楚另一只狗是否在线：固定说明同一程序、同一 Agent 的两个声音，无独立在线账号。
- 玩具询价检索到“收到玩具”的入库示例：过滤不同意图，缺数据保持未知。
- 使用旧设置面板/保存按钮说明计时：以当前 V4.0 生活中心 → 专注中心的真实界面为准。
- 一轮自动规则通过但人工复核发现猜测屏幕位置：收紧 unknown_presence 检查，业务上下文关闭时明确无站位数据；最终两角色均说明位置未知。
- 首次打开聊天时把旧数据库无角色记录标成当前角色：保留显示和原数据，停止将其注入当前角色 AI 上下文；新增回归验证。

完整 Mock 测试返回中性文本，检查提示契约而非生成预期答案。另有单独回归覆盖资料缺失、开关、自定义角色、历史切换、运行状态隐私、候选动作、未授权开窗口和旧聊天保护。

## 使用与复现

退出旧桌宠后，启动 `dist-persona/LineDogPet.exe` 并保留 `_internal`。源码入口也已更新；旧 dist/dist-v4 不会自动获得这次修改。角色资料无需开启长期记忆即可使用。关闭业务上下文时，宠物会说明实时数据未知。

以下两条命令会真实调用并计费，必须主动传 --allow-paid：

```powershell
.venv\Scripts\python.exe scripts\evaluate_persona_live.py --allow-paid --agent-transport --output .test-artifacts\persona-live.json
.venv\Scripts\python.exe scripts\evaluate_persona_live.py --allow-paid --agent-transport --runtime-probes --output .test-artifacts\persona-runtime.json
```

`--ids E-duo-002,E-duo-003` 可只复查指定题；不提供 --agent-transport 时为并发非流式协议诊断，不能冒充实际流式客户端验证。评测结果默认不进入 Git；本次 evaluation/ 中仅提交已审阅的合成证据。

## 已知限制

自动关键词通过不等于所有口吻、事实和抗提示注入都被证明正确，模型仍有随机性；人工阅读由开发代理完成，没有另聘人工评委或付费裁判模型。简短回答的风格差异有时较弱，不承诺每句都明显不同。没有进行训练或保证其他模型相同表现。

duo 的双方内容仍由模型生成；程序只为点名单角色漏标补标签。语料动作只提供候选，不自动播放或执行业务。检索是有预算的词法检索，快照列表有限长，完整状态需可用读工具查询。

原生 UI 回归日志额外出现 `can't open file for write !`，两项 E2E 断言和进程退出码均通过；没有将该附加输出隐瞒为完全无日志警告。构建和本地完整日志位于 .test-artifacts/persona-verified-build.log、persona-verified-tests.log；未提交用户运行日志或构建二进制。

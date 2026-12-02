# 角色知识接入与使用

基于 `dc35ab754abed1fd4f7ba64b5eaa3479701658d2`。开始时工作区干净，由 c8b1c2d fast-forward 到知识库提交；原始 linedog_character_kb 完整保留。后续用户明确授权使用已配置的付费模型、提交并推送，此授权覆盖此前仅保留工作区的要求。没有改写用户配置、密钥、数据库或存档。

## 人格构建流程

1. CharacterManager 缓存读取角色卡、来源、世界书、376 条对话与动作候选。固定身份、品种、朋友关系常驻，独立于长期记忆。文件缺失时回退固定事实，可选检索为空。
2. LorebookRetriever 根据输入关键词和中文双字片段检索，最多 4 条、650 字 JSON；名字本身不触发整本世界书。FewShotRetriever 按角色检索最多 2 条、950 字，不加载 eval；询价不会误选收到礼物/入库示例。
3. PromptBuilder 组合应用边界、固定事实、默认性格、自定义表达偏好、来源标记世界书及非执行性示例，角色部分最多 3800 字，先丢可选内容。权限和固定事实高于自定义风格，自定义风格高于默认口吻，用户自定义文本仍完整保留。
4. Agent 追加最多 2400 字实际业务快照，来源为 LifeService、FocusModel、HomeManager，包含等级、心情、体力、亲密度、任务、计时、库存、家具、装扮、探索和收藏。列表截取有标记；隐藏家园时位置为 desktop、格子未知。ai_context 关闭时不读取业务状态，并明确本轮缺少实时数据。
5. 按原权限附加环境和独立用户记忆，记忆不能改角色身份。可调用工具来自当前 ToolRegistry，模型工具请求仍走 Schema、权限、业务确认和 FSM，不由语料直接执行。

小白是马尔济斯犬，轻快俏皮；小鸡毛是金毛寻回犬，温暖耐心。两者为不同角色、朋友关系，未知年龄、生日、性别、最爱食物及未经核实的剧情保持未知。公开 IP 事实、二手来源、项目原创世界观、参考版本资料、用户记忆与当前业务状态分别标记，不能将缺少资料断言为原作从未提及。

## 双狗、角色切换与行为

duo 是一个 Agent 的两个角色声音，没有各自独立账号或在线状态。点名时只由指定角色主答；未点名时要求两者分姓名发言。单角色路由的最终回答若漏标签，程序补姓名冒号，不改内容、不编造另一只狗的发言。流式过程中可能在结束时才补标签；双方发言仍由模型生成，不通过拼接虚构第二个声音。

新会话上下文带 character_id，切换后过滤其他角色历史，请求途中切换会阻止旧回复继续应用。旧聊天数据库没有角色标记，仅继续展示，不冒充当前角色的 AI 历史；原记录不删除。同次运行的新历史可继续用于对应角色。

问候、专注完成反馈和家园健康状态下的互动节奏区分角色；反馈中的奖励数字仍来自真实结算。家具互动保留原有寻路与 FSM，不改变资源公式。CharacterManager.suggest 只是动作候选过滤，尊重资源可用性、忙碌、安静、全屏、免打扰，不是自动执行器。

真实模型测试暴露的修复包括：普通聊天不滥用 say；询问设置方法不自动开窗口；明确拒绝时阻止写操作；V4.0 计时入口以实际源码为准；不能猜测缺失的实时位置、库存或伙伴在线状态。未恢复远程服务器或双人 WebSocket。

## 使用和 EXE

退出旧桌宠，再启动根目录 `dist-persona/LineDogPet.exe`，必须保留同目录 `_internal`。源码启动也使用新实现。旧 dist、dist-v4 不被覆盖；它们不会自动变为本次版本。

设置 → AI 对话可分别开关默认性格资料、世界书、示例检索，固定身份仍保留。自定义第三方角色使用自己的名称和人设，不套用两狗品种。ai_context=false 不读取真实生活快照，memory_enabled=false 不读取长期记忆。

计时的实际入口：右键小狗或托盘 → 小狗生活中心 → 专注中心 → 选择模式与时长 → 开始。

冻结模式从 `_internal/linedog_character_kb` 加载。spec 只打包 manifest、profiles、knowledge、dialogues、behaviors 的 JSON/JSONL，不打包 eval、开发长文、用户配置和数据。原资料不被运行时写入。

构建：`powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/build_exe.ps1 -SkipInstall -OutputDirectory dist-persona`。构建会自动运行 tests/exe_smoke.py，使用正常 TEMP/TMP、无关工作目录和隔离存档启动真实 GUI EXE。

## 验证分层与限制

结构校验、Mock 集成、付费真实模型分别报告，不能相互替代。完整结果见 [真实模型评测报告](PERSONA_LIVE_REPORT.md)。

- 结构：validate.py --require-schemas 检查 schema、引用与数量。
- Mock：test_characters.py 中完整 48 条 eval 以独立 subTest 经过真实 Agent → 本地 Mock HTTP；Mock 只返回中性文本，不提供预期答案，验证提示、路由、传输、隔离与副作用契约。
- 回归：test_all.bat 保留原任务、成长、钱包、消费权限、家园、探索、菜单、GUI 和原生通知检查。
- 真实模型：用户授权后使用应用当前配置与凭据，发送合成验收输入，不发送私有聊天、长期记忆、自定义人设或真实业务存档；最终通过实际 Agent/LLMClient/Qt 流式路径，业务读接口使用内存数据库和确定性的合成计时。写操作和实际 UI 操作在评测中禁止。

真实模型输出仍有随机性。关键词自动检查不能证明所有语义、口吻或抗提示注入能力，因此还需逐条阅读回答，不声称所有模型永久人格一致。检索为词法方式，列表快照有限长；没有执行训练、引入向量数据库或变更用户模型。流式补标签仅处理点名单角色漏标，不重写模型错误事实。

## 新增及修改文件

- smartpet/characters/{__init__,knowledge,retrieval,prompt}.py：独立角色、检索和提示模块。
- smartpet/{agent,ai,app,config,focus,panels,tools,packaging_check}.py：接入、隔离、设置、反馈、工具边界与 EXE 校验。
- smartpet/life/home.py：角色家具互动倾向，保留 FSM。
- LineDogPet.spec、test_all.bat：资源打包与严格校验。
- tests/test_characters.py：48 场景和资源、状态、历史、路由、权限回归。
- scripts/evaluate_persona_live.py：显式 --allow-paid 的真实模型评测；支持实际 Agent 流式路径、合成业务探针和选定用例。
- README.md、CHANGELOG.md、本说明、PERSONA_LIVE_REPORT.md、evaluation/：使用、验证边界和可审阅的合成真实回答。

路径 smartpet/ 位于 LineDogPetv2.8.3/ 下。运行日志和构建产物留在本机 .test-artifacts/、dist-persona/，不提交；evaluation/ 只收录明确用于交付的合成评测证据。

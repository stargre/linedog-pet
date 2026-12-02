# 新增 Agent 工具

沿用 agent.py → ToolRegistry → life 业务层，JSON Schema 拒绝额外参数、错误类型和伪造时长。没有改余额、发经验、设置奖励或任意 SQL 工具。

购买必须有当前真实用户轮次的购买意图，再弹出本地 QMessageBox 确认；模型无法传入 confirmed 代替用户。否定和询价被拦截。取消专注和探索也使用确认。life_read 查询受 ai_context 控制；任务及统计不会自动加入系统上下文。

常用流程：start_focus(minutes=25)；create_task(title=阅读论文, estimated_minutes=120)；get_wallet_balance；list_shop_items → purchase_item(item_id=bed) → place_furniture；enter_home → pet_interact_furniture(action=sleep)；start_exploration(map_id=forest,minutes=25)；get_collection_status(map_id=forest)。等级和库存由真实业务判断，工具失败不会伪装成功。

复杂返回值按结构缩短，不截断成非法 JSON。Mock LLM 只使用本地测试 HTTP 服务，没有调用真实付费服务。

## 实际注册名称

- `start_focus`
- `pause_focus`
- `resume_focus`
- `cancel_focus`
- `get_focus_status`
- `start_break`
- `get_focus_statistics`
- `create_task`
- `list_tasks`
- `update_task`
- `complete_task`
- `get_task_progress`
- `get_growth_status`
- `get_wallet_balance`
- `get_inventory`
- `list_shop_items`
- `purchase_item`
- `use_item`
- `equip_outfit`
- `enter_home`
- `return_to_desktop`
- `get_home_status`
- `list_home_furniture`
- `place_furniture`
- `move_furniture`
- `remove_furniture`
- `pet_interact_furniture`
- `list_exploration_maps`
- `get_map_unlock_status`
- `start_exploration`
- `get_exploration_status`
- `cancel_exploration`
- `claim_exploration_reward`
- `get_collection_status`

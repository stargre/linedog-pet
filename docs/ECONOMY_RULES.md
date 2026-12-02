# 经济规则与价格

所有基础数值见 resources/catalogs/rules.json；商品见 items.json。每有效 60 秒 1 爪爪币、每 30 秒 1 XP、每 1500 秒一份零食，余数保留。倒计时必须完成整轮，正计时确认保存且至少 60 秒才结算。25 次有效 1 分钟与一次 25 分钟的基础资源一致。休息、补录旧历史、未完成倒计时不发基础奖励。

任务累计真实专注至少 300 秒且明确完成可得 5 币，同一任务终身去重。每日目标奖励 5 币、长期成就 20 币，领取幂等。消费不能负余额，双击/重试以 request_id 去重，库存写入失败会回滚扣款。GUI 和 Agent 没有余额设置接口。

食品消耗一份增加 15 XP/3 亲密度并恢复属性；家园互动增益冷却 60 秒、桌面亲密互动冷却 30 秒。初始赠送三份零食及已放置基础家居不等于现金奖励。

| ID | 商品 | 分类 | 价格 | 等级 |
|---|---|---|---:|---:|
| snack | 小饼干 | food | 10 | 1 |
| bone | 骨头 | food | 15 | 1 |
| milk | 牛奶 | food | 12 | 1 |
| fruit | 水果 | food | 8 | 1 |
| food_pack | 零食礼包 | food | 45 | 1 |
| ball | 小球 | toy | 50 | 1 |
| doll | 玩偶 | toy | 60 | 1 |
| yarn | 毛线球 | toy | 40 | 1 |
| scarf | 围巾 | outfit | 200 | 5 |
| bow | 蝴蝶结 | outfit | 120 | 1 |
| hat | 小帽子 | outfit | 180 | 5 |
| backpack | 小背包 | outfit | 200 | 5 |
| bed | 宠物床 | furniture | 300 | 1 |
| bowl | 食盆 | furniture | 40 | 1 |
| sofa | 沙发 | furniture | 500 | 1 |
| rug | 地毯 | furniture | 80 | 1 |
| desk | 工作桌 | furniture | 240 | 1 |
| lamp | 台灯 | furniture | 90 | 1 |
| plant | 花盆 | furniture | 70 | 1 |
| toybox | 玩具箱 | furniture | 120 | 1 |
| shelf | 书架 | furniture | 260 | 5 |
| bench | 花园长椅 | furniture | 220 | 10 |
| lantern | 庭院灯 | furniture | 300 | 20 |
| supply | 探索补给 | supply | 25 | 1 |

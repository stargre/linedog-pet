# LineDogPet V4.0 实现与交付

入口：右键桌宠或托盘 → 小狗生活中心。专注与成长的旧入口转入同一中心。十页导航涵盖首页、专注、任务、成长、商店、背包、家园、世界、收藏及统计。

## 代码结构

`smartpet/life/database.py` 建表和事务；`service.py` 统一任务、档案、钱包、库存、迁移、探索和目标业务；`timer.py` 为原 FocusModel 的兼容实现。只有原 FocusController 的一个秒定时器推动有效专注，未再增加独立计时器。

`maps.py` 实现地图定义、A* 和 HomeManager 布置规则；`home.py` 实现 QGraphicsScene、QMovie 角色、自主行为、地块点击和家具交互；`ui.py` 组织统一页面；`tools.py` 适配既有 Agent；`audio.py` 提供可关闭的本地音频。`validation.py` 是必须指定隔离 profile 才由打包诊断使用的流程验证，不是生产余额修改入口。

资源位于 resources/maps、catalogs、furniture、audio。地图、规则和商品均为 JSON；原创 SVG 及 WAV 可通过 scripts/generate_life_assets.py 重建。原桌面 GIF、通知、日记、记忆、插件、特效和 PawLiveWall 保留。原三份数据库没有合并、删除或清空。

## 已接通的闭环

任务表单 → 关联倒计时/正计时/循环 → 单次事务完成记录与奖励 → 库存消费、购买 → 独立宠物成长 → 家具布置和路径互动 → 五区域自由漫游与专注派遣 → 宝箱、收藏和目标领取。

## 当前边界

- 家园装扮只在小白/小鸡毛指定 idle 动画上按透明边界定位；其他动作暂时隐藏。没有宣称全部 GIF 或桌面共享素材都适配。
- 地图和家具是本次原创程序化原型美术；五区域均可进入和移动，但没有季节、天气、制造系统或复杂剧情。
- 历史列表最多显示最近 1000 条；全局累计统计使用数据库聚合。没有提供任意篡改历史或补录奖励的界面。
- 未对每款第三方通知应用版本重新做真实来信兼容性认证；合成窗口测试与真实应用兼容性是不同范围。
- 锁屏暂停接入 Windows 会话通知；本次没有实际锁屏或休眠电脑，相关计时逻辑用可控时钟验证。
- 无商业反作弊、充值、联网地图或多人系统。所有常规功能离线可用，LLM 仅处理用户发起的复杂语义工具调用。

没有自动提交、推送，也没有对正式用户存档执行迁移。新构建位于 dist-v4，与旧 dist 分开。

## 实际数据表

schema_version, settings, migration_records, pet_profiles, tasks, focus_sessions, focus_segments, wallets, events, resource_ledger, inventory, equipped_outfits, furniture_instances, exploration_sessions, collection_records, claims, cooldowns。

地图定义、商品和场景模板使用版本化 JSON；循环快照及配置存在 settings；每日/成就领取由 claims/events 保存，未创建职责重复的空表。

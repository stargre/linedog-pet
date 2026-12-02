# 数据库与迁移

新业务使用独立 life.db；原 config.json、chat_history.db、memory.db、diary.db 继续保留。数据库使用 WAL、外键、唯一约束、索引及 BEGIN IMMEDIATE 事务。架构表见 LIFE_ARCHITECTURE.md 与 life/database.py 的 SCHEMA。

首次启动在写入业务数据之前，将原 focus_growth 和当前角色备份至 focus_growth-v3-backup.json。迁移在一个事务内导入经验、亲密度、喂食数、零食和已有历史；旧共享成长只归当前角色，其他宠物独立初始值。旧历史已被裁剪的部分只保留累计时间与次数，不虚构日期。旧 phase/duration/elapsed/minutes 保留为暂停的可恢复会话。

migration_records 的 v3-focus 标志保证不重复导入，原 focus_growth 不被清空。导入不增加爪爪币，不重复发经验、零食或旧成就奖励；历史达成的阈值可记为已知但不发币。出错时事务回滚，关闭连接并保留原存档与备份，修复后可重试。

本次迁移报告仅来自合成隔离存档：经验 650、零食 11、亲密度 42、累计 9000 秒等保留；归属小鸡毛，切回小白经验为 0；重启不重复导入；注入迁移失败后可重试。没有迁移正式用户存档。

可在退出程序后整体备份用户数据目录。不要在运行时只复制 SQLite 主文件而漏掉 WAL。若需回到旧版本，先备份整个目录并使用保留的旧 focus_growth/备份；V4 新业务不会自动反向写回 V3 计时存档。

# 地图与家具格式

每张 resources/maps/*.json 包含 map_id/name/theme/width/height/tile_size；layers.ground 是地块矩阵，layers.collision 是同尺寸 0/1 矩阵，layers.decoration 是含 x/y/kind 的固定图元数组。spawn_points 定义合法出生点；portals 定义网格位置和 target_map；gathering 定义采集点 ID、坐标、物品及类别。

当前五张地图均为 24×18、每格 32 像素。map_unlocked 使用配置的 unlock_level；派遣所需时间绑定所选实际专注目标。world 是导航入口，不作为可进入的物理地图加载。

家具实例存在 SQLite furniture_instances，包含 instance_id/item_id/map_id/grid_x/grid_y/rotation/placed_at。尺寸、是否阻挡、互动类型、资源文件从商品 JSON 读取。非阻挡地毯可和阻挡家具分层重叠，同层非法重叠拒绝。

HomeManager 验证边界、墙面、出生点、出入口、各家具至少一个互动点，以及宠物到入口的可达性。旋转仅接受 0/90/180/270。A* 使用 Manhattan 启发、四邻接单位代价、堆队列和访问成本表；不可达返回空路径，界面明确提示。

# 资源与装扮

地图、家具图形、音频均由 scripts/generate_life_assets.py 在本次开发中原创生成，不来自 PixPet。原有角色 GIF 沿用项目素材，仍受原项目及美术授权约束，不宣称重新取得商业许可。

furniture/*.svg 使用 96×64 画布，运行时按占地缩放和旋转。可以替换原创 SVG 并保留商品 asset_id。地面、墙窗、树木、岩石、花朵和道路由 QPainter 绘制。white/rain/brown.wav 使用固定随机种子和标准库离线合成，可随时关闭和调节音量。

家园选取小白 emm.gif / 小鸡毛 emm_2.gif 作为固定 idle 适配源。围巾/蝴蝶结按当前帧 alpha mask 的实际边界定位，保留透明背景；帽子和背包也有对应覆盖绘制。其他动作或角色暂时隐藏装扮，避免漂浮和遮挡。原桌面 GIF 的所有动作没有进行全覆盖适配，当前不显示这些新覆盖层。

素材与 JSON/WAV 由 LineDogPet.spec 收集到 _internal/resources。真实 EXE 诊断检查 SVG 可加载、GIF 可播放、穿戴前后像素不同、地图可移动及家具可互动。详细截图在 .test-artifacts/v4。

# jslife_parking — 捷停车月卡

Home Assistant 自定义集成（HACS），查询捷停车（jslife.com.cn）停车月卡信息，替代 Node-RED「停车费」流程。

**特性**

- 支持**多张月卡 / 多个车牌**，一个集成实例统一管理，车牌号在 UI 配置（不写死在代码里，可留空自动获取）
- 每张卡一个设备，4 个实体：月卡剩余天数 / 停车场 / 月卡到期日 / 立即刷新按钮
- 每小时自动轮询，单卡失败不影响其他卡
- 全程 UI 配置，无需改 configuration.yaml

## 安装（HACS）

1. HACS → 右上角 → 自定义存储库
2. 仓库：`https://github.com/jiuyaozhuce/jslife_parking`，类别：**集成 (Integration)**
3. 安装后重启 HA
4. 设置 → 设备与服务 → 添加集成 → 搜索「捷停车月卡」

## 配置

添加集成时填写从捷停车 H5 抓包得到的 `cardId` / `userId` / `channelCode`，车牌可留空自动获取。之后可通过「配置 → 添加车牌 / 删除车牌」管理多张卡。

详细说明见 [custom_components/jslife_parking/README.md](custom_components/jslife_parking/README.md)。

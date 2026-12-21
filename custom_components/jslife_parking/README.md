# 捷停车月卡 (jslife_parking)

Home Assistant 自定义集成：查询捷停车（jslife.com.cn）停车月卡信息，替代 Node-RED 里的「停车费」流程。

支持**多张月卡 / 多个车牌**，每张卡独立设备，车牌号在 UI 配置（**不写死在代码里**，可留空自动从接口获取）。

## 功能

- **一个集成实例管理多张卡**：添加集成时填第一张卡，之后「配置 → 添加车牌 / 删除车牌」增删。
- **每张卡一个设备**（`捷停车月卡 <车牌>`），设备下 4 个实体：
  - **月卡剩余天数**（`sensor`，单位「天」，属性含车牌 / 是否逾期 / 车位数 / 到期日 / 距到期天数）
  - **停车场**（`sensor`，抓取到的车场名称）
  - **月卡到期日**（`sensor`，`date` 类型，可直接做日历 / 倒计时）
  - **立即刷新**（`button`，手动触发查询，替代 Node-RED 刷新按钮）
- 每小时自动轮询；单卡失败不影响其他卡（失败卡显示不可用，错误记日志）。
- UI 全程配置，**无需改 configuration.yaml**。

## 安装

### HACS（推荐）

1. HACS → 右上角 → 自定义存储库
2. 仓库：`https://github.com/jiuyaozhuce/jslife_parking`，类别：**集成 (Integration)**
3. 安装后重启 HA
4. 设置 → 设备与服务 → 添加集成 → 搜索「捷停车月卡」

### 手动

```bash
cd config/custom_components
git clone https://github.com/jiuyaozhuce/jslife_parking.git
# 把 clone 里的 custom_components/jslife_parking 拷到 config/custom_components/
# 重启 HA
```

## 配置参数获取

1. 手机打开捷停车 H5 月卡页面（微信内）
2. 抓包 `POST https://sytgate.jslife.com.cn/core-gateway/carddelay/v2/queryCardDetail`
3. 请求体里取 `cardId` / `userId` / `channelCode` 填入配置（车牌可留空）

## 添加多张卡

1. 设置 → 设备与服务 → 捷停车月卡 → **配置**
2. **添加车牌**：填新卡的 cardId / userId / channelCode（重复卡会被拒绝）
3. **删除车牌**：从卡列表选择要删除的车牌（至少保留一张；想全删直接删集成）

## 自动化示例（替代 Node-RED 的 ≤10 天告警）

> 告警逻辑不写死在集成里，由 HA 自动化调用你的通知服务（`notify.meow` / `notify.wework` 按需修改）。

```yaml
automation:
  - alias: 停车月卡余额告警
    trigger:
      - platform: numeric_state
        entity_id: sensor.jie_ting_che_yue_qia_yue_qia_sheng_yu_tian_shu
        below: 10
    action:
      - service: notify.meow
        data:
          title: 停车月卡
          message: "月卡仅剩 {{ states('sensor.jie_ting_che_yue_qia_yue_qia_sheng_yu_tian_shu') }} 天，请及时充值。"
      - service: notify.wework
        data:
          title: 停车月卡
          message: "月卡仅剩 {{ states('sensor.jie_ting_che_yue_qia_yue_qia_sheng_yu_tian_shu') }} 天，请及时充值。"
```

> 实体 ID 因车牌而异，实际以 HA 里生成的为准（`月卡剩余天数` 的 entity_id）。

## 从 Node-RED 迁移

1. 安装本集成并配置成功、传感器显示正常
2. 停用 / 删除 Node-RED「停车费」tab

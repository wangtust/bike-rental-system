# 数据库设计：城市公共自行车租赁管理系统

## 1. 需求范围

- 用户实名购卡，用户 1:N 射频卡。
- 每卡任一时刻仅可有一个未结束租赁订单，每辆车同一时刻仅能被一张卡租借。
- 归还时按租赁时长计费并扣卡内余额，历史记录永久保留。
- 射频卡可在不同充值终端充值，保留完整充值流水。
- 扩展业务：卡片挂失、车辆维护、运营看板、异常请求拒绝。

## 2. E-R 图（Mermaid）

```mermaid
erDiagram
    USERS ||--o{ RFID_CARDS : owns
    RFID_CARDS ||--o{ RENTAL_RECORDS : creates
    BICYCLES ||--o{ RENTAL_RECORDS : belongs_to
    RFID_CARDS ||--o{ RECHARGE_RECORDS : recharged_on
    RECHARGE_TERMINALS ||--o{ RECHARGE_RECORDS : processes
    USERS {
      int id PK
      string username UK
      string full_name
      string phone UK
      string password_hash
      string role
    }
    RFID_CARDS {
      int id PK
      string card_no UK
      int user_id FK
      decimal balance
      string status
    }
    BICYCLES {
      int id PK
      string bike_no UK
      string model
      string location
      string status
    }
    RENTAL_RECORDS {
      int id PK
      int card_id FK
      int bicycle_id FK
      datetime rented_at
      datetime returned_at
      decimal amount
      string status
    }
    RECHARGE_TERMINALS {
      int id PK
      string terminal_no UK
      string name
      string location
      string status
    }
    RECHARGE_RECORDS {
      int id PK
      int card_id FK
      int terminal_id FK
      decimal amount
      decimal balance_before
      decimal balance_after
      datetime created_at
    }
```

## 3. 关系模式 / 候选键 / 外键

1. `users(id, username, full_name, phone, password_hash, role, created_at)`；主键 `id`；候选键 `id`、`username`、`phone`。
2. `rfid_cards(id, card_no, user_id, balance, status, created_at)`；主键 `id`；候选键 `id`、`card_no`；外键 `user_id → users.id`。
3. `bicycles(id, bike_no, model, location, status, created_at)`；主键 `id`；候选键 `id`、`bike_no`。
4. `rental_records(id, card_id, bicycle_id, rented_at, returned_at, amount, status)`；主键/候选键 `id`；外键 `card_id → rfid_cards.id`, `bicycle_id → bicycles.id`。
5. `recharge_terminals(id, terminal_no, name, location, status)`；主键 `id`；候选键 `id`、`terminal_no`。
6. `recharge_records(id, card_id, terminal_id, amount, balance_before, balance_after, created_at)`；主键/候选键 `id`；外键 `card_id → rfid_cards.id`, `terminal_id → recharge_terminals.id`。

**业务约束**：同一卡及同一车辆同时最多一个正在租赁的订单。通过 OceanBase 事务中的 `SELECT ... FOR UPDATE` 对卡、车辆加行锁，加上状态和活跃记录检查实现。SQLite 预览模式不支持这种行级锁语义，不用于证明并发一致性。

**计费规则（自行设计）**：前 30 分钟免费，之后每开始 30 分钟收费 1 元；余额不足不允许结算。

## 4. 索引

- `rfid_cards.user_id`：加速按用户查询卡片。
- `rental_records(card_id, rented_at)`：加速根据卡片查询租赁历史；可通过 `FORCE INDEX / IGNORE INDEX` 做实验。
- `rental_records(bicycle_id, status)`：支持车辆活跃订单相关查找。
- `recharge_records(card_id, created_at)`：支持卡片充值历史按时间查询。
- 主键及唯一约束隐含支持等值查找；建索引需解释查询选择性与写入成本。

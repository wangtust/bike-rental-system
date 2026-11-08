# 城市公共自行车租赁管理系统设计与实现
《数据库前沿技术》小作业实验报告

姓名：王帅　学号：3126351080　选课序号：21

实验日期：2026-11-08；需求编号：1（按序号21计算：21 % 10 = 1）。

本报告按照《数据库前沿技术》小作业要求，完成需求说明1的数据库设计、OceanBase实验及数据库核心算法实现与测试。

## 1 用户需求分析
城市公共自行车业务需要把用户、租车卡、车辆、充值终端和历史交易关联起来。用户可以购买多张卡，每张卡只属于一名实名登记用户；射频卡和车辆编号均唯一。一张卡在任意时刻最多有一笔未结束租赁，一辆车也只能存在一笔未结束租赁。归还时计算租期、扣除余额、释放车辆并保留历史。充值由有效终端办理，余额增加和充值流水写入须在同一事务中完成。

管理人员负责用户、卡片、车辆、终端及业务操作；普通用户具备登录与读取权限，当前租还车写接口由管理员办理。实名认证在本项目中体现为姓名和手机号登记，没有接入外部身份核验服务。

异常处理包括余额不足、卡片挂失、车辆维护、重复租车、重复还车及删除有历史交易的卡。可测试的约束是：余额不为负；充值金额大于0且不超过10000元；失败事务不留下半完成订单。为落实按租用时间扣费，计费规则设定为：前30分钟免费，之后每开始30分钟1元；余额不足时充值后再结算。

## 2 E-R设计与关系模式
![E-R图](figures/er_diagram.png)

用户与卡为1:N；卡与租赁、车辆与租赁均为1:N；卡与充值、终端与充值均为1:N。租赁与充值是带有时间、金额属性的业务实体，分别记录卡与车辆、卡与终端之间的历史联系。每个实体转换为一张表；1:N联系在多方加入外键；交易实体用独立id区分同一参与方的多次交易。图中1与N标注历史记录的联系基数，同一卡、同一车辆当前最多一笔未结束租赁的限制由业务事务维护。

1. `users(id, username, full_name, phone, password_hash, role, created_at)`；主键 `id`；候选键 `id`、`username`、`phone`。
2. `rfid_cards(id, card_no, user_id, balance, status, created_at)`；主键 `id`；候选键 `id`、`card_no`；外键 `user_id → users.id`。
3. `bicycles(id, bike_no, model, location, status, created_at)`；主键 `id`；候选键 `id`、`bike_no`。
4. `rental_records(id, card_id, bicycle_id, rented_at, returned_at, amount, status)`；主键/候选键 `id`；外键 `card_id → rfid_cards.id`, `bicycle_id → bicycles.id`。
5. `recharge_terminals(id, terminal_no, name, location, status)`；主键 `id`；候选键 `id`、`terminal_no`。
6. `recharge_records(id, card_id, terminal_id, amount, balance_before, balance_after, created_at)`；主键/候选键 `id`；外键 `card_id → rfid_cards.id`, `terminal_id → recharge_terminals.id`。

**业务约束**：同一卡及同一车辆同时最多一个正在租赁的订单。通过 OceanBase 事务中的 `SELECT ... FOR UPDATE` 对卡、车辆加行锁，加上状态和活跃记录检查实现。

**计费规则（自行设计）**：前 30 分钟免费，之后每开始 30 分钟收费 1 元；余额不足不允许结算。

候选键要求唯一且非空，模型对用户名、手机号和业务编号设置 UNIQUE 与 NOT NULL。交易表以 id 为候选键，没有把时间戳误当成唯一标识。按当前建模假设，非键属性描述本行对应实体或交易；充值后的余额是为审计保留的快照，需要业务事务维护其与金额的关系。并发唯一租赁属于跨行约束，由卡与车辆行锁和状态检查维护。

## 3 实验环境与建表

| 项目 | 实测值 |
| --- | --- |
| 数据库 | 5.7.25-OceanBase_CE-v4.4.2.1 |
| 部署 | One OceanBase CE container, MODE=mini, memory_limit=6G; not a multi-node cluster |
| 连接 | 127.0.0.1:2883；test租户；bike_rental_course库 |
| 系统 | Linux-7.0.0-42-generic-x86_64-with-glibc2.43 |
| Python | 3.14.9 |
| 逻辑CPU | 8 |
| 事务隔离级别 | READ-COMMITTED |

实验采用本机单节点 OceanBase Database，完成数据库设计、业务操作和性能对比。

```text
               total        used        free      shared  buff/cache   available
Mem:            14Gi        11Gi       1.6Gi       2.9Gi       5.3Gi       3.7Gi
Swap:          4.0Gi       445Mi       3.6Gi

```

### bicycles 建表SQL
```sql
CREATE TABLE `bicycles` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `bike_no` varchar(32) NOT NULL,
  `model` varchar(80) NOT NULL,
  `location` varchar(120) NOT NULL,
  `status` varchar(16) NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `bike_no` (`bike_no`) BLOCK_SIZE 16384 LOCAL
) ORGANIZATION INDEX AUTO_INCREMENT = 100083 AUTO_INCREMENT_MODE = 'ORDER' DEFAULT CHARSET = utf8mb4 ROW_FORMAT = DYNAMIC COMPRESSION = 'zstd_1.3.8' REPLICA_NUM = 1 BLOCK_SIZE = 16384 USE_BLOOM_FILTER = FALSE ENABLE_MACRO_BLOCK_BLOOM_FILTER = FALSE TABLET_SIZE = 134217728 PCTFREE = 0
```

### recharge_records 建表SQL
```sql
CREATE TABLE `recharge_records` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `card_id` int(11) NOT NULL,
  `terminal_id` int(11) NOT NULL,
  `amount` decimal(12,2) NOT NULL,
  `balance_before` decimal(12,2) NOT NULL,
  `balance_after` decimal(12,2) NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `recharge_records_OBFK_1794148857345412` FOREIGN KEY (`terminal_id`) REFERENCES `bike_rental_course`.`recharge_terminals`(`id`) ON UPDATE RESTRICT ON DELETE RESTRICT ,
  CONSTRAINT `recharge_records_OBFK_1794148857345377` FOREIGN KEY (`card_id`) REFERENCES `bike_rental_course`.`rfid_cards`(`id`) ON UPDATE RESTRICT ON DELETE RESTRICT ,
  KEY `ix_recharge_card_created` (`card_id`, `created_at`) BLOCK_SIZE 16384 LOCAL
) ORGANIZATION INDEX AUTO_INCREMENT = 100041 AUTO_INCREMENT_MODE = 'ORDER' DEFAULT CHARSET = utf8mb4 ROW_FORMAT = DYNAMIC COMPRESSION = 'zstd_1.3.8' REPLICA_NUM = 1 BLOCK_SIZE = 16384 USE_BLOOM_FILTER = FALSE ENABLE_MACRO_BLOCK_BLOOM_FILTER = FALSE TABLET_SIZE = 134217728 PCTFREE = 0
```

### recharge_terminals 建表SQL
```sql
CREATE TABLE `recharge_terminals` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `terminal_no` varchar(32) NOT NULL,
  `name` varchar(80) NOT NULL,
  `location` varchar(120) NOT NULL,
  `status` varchar(16) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `terminal_no` (`terminal_no`) BLOCK_SIZE 16384 LOCAL
) ORGANIZATION INDEX AUTO_INCREMENT = 100034 AUTO_INCREMENT_MODE = 'ORDER' DEFAULT CHARSET = utf8mb4 ROW_FORMAT = DYNAMIC COMPRESSION = 'zstd_1.3.8' REPLICA_NUM = 1 BLOCK_SIZE = 16384 USE_BLOOM_FILTER = FALSE ENABLE_MACRO_BLOCK_BLOOM_FILTER = FALSE TABLET_SIZE = 134217728 PCTFREE = 0
```

### rental_records 建表SQL
```sql
CREATE TABLE `rental_records` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `card_id` int(11) NOT NULL,
  `bicycle_id` int(11) NOT NULL,
  `rented_at` datetime NOT NULL,
  `returned_at` datetime DEFAULT NULL,
  `amount` decimal(12,2) NOT NULL,
  `status` varchar(16) NOT NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `rental_records_OBFK_1794148856626930` FOREIGN KEY (`bicycle_id`) REFERENCES `bike_rental_course`.`bicycles`(`id`) ON UPDATE RESTRICT ON DELETE RESTRICT ,
  CONSTRAINT `rental_records_OBFK_1794148856614634` FOREIGN KEY (`card_id`) REFERENCES `bike_rental_course`.`rfid_cards`(`id`) ON UPDATE RESTRICT ON DELETE RESTRICT ,
  KEY `ix_rental_card_started` (`card_id`, `rented_at`) BLOCK_SIZE 16384 LOCAL,
  KEY `ix_rental_bike_status` (`bicycle_id`, `status`) BLOCK_SIZE 16384 LOCAL
) ORGANIZATION INDEX AUTO_INCREMENT = 100786 AUTO_INCREMENT_MODE = 'ORDER' DEFAULT CHARSET = utf8mb4 ROW_FORMAT = DYNAMIC COMPRESSION = 'zstd_1.3.8' REPLICA_NUM = 1 BLOCK_SIZE = 16384 USE_BLOOM_FILTER = FALSE ENABLE_MACRO_BLOCK_BLOOM_FILTER = FALSE TABLET_SIZE = 134217728 PCTFREE = 0
```

### rfid_cards 建表SQL
```sql
CREATE TABLE `rfid_cards` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `card_no` varchar(32) NOT NULL,
  `user_id` int(11) NOT NULL,
  `balance` decimal(12,2) NOT NULL,
  `status` varchar(16) NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  CONSTRAINT `rfid_cards_OBFK_1794148855827384` FOREIGN KEY (`user_id`) REFERENCES `bike_rental_course`.`users`(`id`) ON UPDATE RESTRICT ON DELETE RESTRICT ,
  UNIQUE KEY `card_no` (`card_no`) BLOCK_SIZE 16384 LOCAL,
  KEY `ix_rfid_cards_user_id` (`user_id`) BLOCK_SIZE 16384 LOCAL,
  CONSTRAINT `ck_card_nonnegative` CHECK ((`balance` >= 0))
) ORGANIZATION INDEX AUTO_INCREMENT = 101267 AUTO_INCREMENT_MODE = 'ORDER' DEFAULT CHARSET = utf8mb4 ROW_FORMAT = DYNAMIC COMPRESSION = 'zstd_1.3.8' REPLICA_NUM = 1 BLOCK_SIZE = 16384 USE_BLOOM_FILTER = FALSE ENABLE_MACRO_BLOCK_BLOOM_FILTER = FALSE TABLET_SIZE = 134217728 PCTFREE = 0
```

### users 建表SQL
```sql
CREATE TABLE `users` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `username` varchar(40) NOT NULL,
  `full_name` varchar(60) NOT NULL,
  `phone` varchar(24) NOT NULL,
  `password_hash` varchar(180) NOT NULL,
  `role` varchar(16) NOT NULL,
  `created_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`) BLOCK_SIZE 16384 LOCAL,
  UNIQUE KEY `phone` (`phone`) BLOCK_SIZE 16384 LOCAL
) ORGANIZATION INDEX AUTO_INCREMENT = 100071 AUTO_INCREMENT_MODE = 'ORDER' DEFAULT CHARSET = utf8mb4 ROW_FORMAT = DYNAMIC COMPRESSION = 'zstd_1.3.8' REPLICA_NUM = 1 BLOCK_SIZE = 16384 USE_BLOOM_FILTER = FALSE ENABLE_MACRO_BLOCK_BLOOM_FILTER = FALSE TABLET_SIZE = 134217728 PCTFREE = 0
```

## 4 CRUD测试与多方关联业务

每表插入10条、更新1条、删除1条；按先交易表、再卡片与车辆终端、最后用户的顺序删除以满足外键约束。测试结束后清理临时数据。

```text
INSERT users: expected=10 actual=10
INSERT rfid_cards: expected=10 actual=10
INSERT bicycles: expected=10 actual=10
INSERT recharge_terminals: expected=10 actual=10
INSERT rental_records: expected=10 actual=10
INSERT recharge_records: expected=10 actual=10
INSERT: 6 tables × 10 rows = 60 inserted records
UPDATE users: full_name=更新后的用户, verified
UPDATE rfid_cards: status=blocked, verified
UPDATE bicycles: location=新站点, verified
UPDATE recharge_terminals: name=新终端, verified
UPDATE rental_records: amount=3.00, verified
UPDATE recharge_records: amount=30.00, verified
UPDATE: 1 record in each of 6 tables
DELETE users: id=100042, remaining=0
DELETE rfid_cards: id=100464, remaining=0
DELETE bicycles: id=100053, remaining=0
DELETE recharge_terminals: id=100024, remaining=0
DELETE rental_records: id=100404, remaining=0
DELETE recharge_records: id=100031, remaining=0
DELETE: 1 record in each of 6 tables (dependent rows first)
Cleanup complete. Please capture terminal output as report evidence.

```

| 业务用例 | 预期HTTP | 实际HTTP |
| --- | --- | --- |
| 实名用户创建 | 200 | 200 |
| 唯一用户名冲突 | 409 | 409 |
| 同一用户第一张卡 | 200 | 200 |
| 同一用户第二张卡 | 200 | 200 |
| 车辆一 | 200 | 200 |
| 车辆二 | 200 | 200 |
| 充值终端创建 | 200 | 200 |
| 零余额拒绝租车 | 400 | 400 |
| 拒绝零元充值 | 422 | 422 |
| 充值与流水 | 200 | 200 |
| 租车成功 | 200 | 200 |
| 同一卡禁止同时租第二辆 | 409 | 409 |
| 同一车禁止再次租出 | 409 | 409 |
| 模拟61分钟归还自动扣费 | 200 | 200 |
| 拒绝重复归还 | 409 | 409 |
| 历史流水保护禁止删除卡 | 409 | 409 |
| 挂失 | 200 | 200 |
| 挂失后禁止租车 | 400 | 400 |
| 挂失后禁止充值 | 400 | 400 |
| 车辆维护 | 200 | 200 |
| 维护中不可租 | 409 | 409 |

所有上表请求均通过 FastAPI TestClient 调用实际业务代码并连接 OceanBase；它们是进程内HTTP集成测试。计费测试将临时租赁起点调整到60分10秒之前，使向上取整租期为61分钟，归还扣2元，20元余额变为18元。测试数据执行后清理，不影响演示用户。

![业务页面](figures/dashboard.png)

![租赁管理](figures/rentals.png)

## 5 大规模数据生成
使用SQLAlchemy批量INSERT，每1000行提交一次。六张关联表各新增100000条，用户、卡、车辆、终端之间使用真实生成的主键关联，租赁和充值的外键均指向已存在记录。压测记录是人工合成数据，不代表真实营业收入。

本次生成耗时：132.90秒。各表计数如下：

| 表 | 实测行数 |
| --- | --- |
| users | 100013 |
| rfid_cards | 100012 |
| bicycles | 100024 |
| recharge_terminals | 100012 |
| rental_records | 100030 |
| recharge_records | 100019 |

| 数据完整性检查 | 违规记录数 |
| --- | --- |
| cards_missing_users | 0 |
| rentals_missing_cards | 0 |
| rentals_missing_bikes | 0 |
| recharges_missing_cards | 0 |
| recharges_missing_terminals | 0 |
| negative_card_balances | 0 |
| invalid_rental_intervals | 0 |
| invalid_recharge_arithmetic | 0 |

每张表均达到10万条，总量约60万条，未将其表述为百万条。合成数据每张卡对应一条历史租赁，适合索引选择性实验，但不代表真实用户活跃度长尾分布；结论受该数据分布限制。

## 6 索引实验与复杂JOIN优化

租赁表的(card_id, rented_at)复合索引用于按卡检索历史。比较IGNORE INDEX和FORCE INDEX，在相同谓词、相同数据上控制访问路径。先预热一次，再记录单表查询30次、三表JOIN查询5次的全部耗时，以中位数比较。JOIN优化把(r.card_id + 0)=c.id改写为r.card_id=c.id，并采用关联键索引；该整数列非空，加0与直接比较语义一致。JOIN实验是SQL写法与索引策略的组合优化，单表实验则单独控制索引因素。耗时覆盖客户端执行及取回结果，包含本机通信开销。

| 实验 | 次数 | 中位耗时/ms | 结果摘要 |
| --- | --- | --- | --- |
| JOIN优化前 | 5 | 8.7578 | e701d5eee8e546bd4ef515e4ea095d1affb05509171d5c4553b7795977b0e75e |
| JOIN优化后 | 5 | 0.7085 | e701d5eee8e546bd4ef515e4ea095d1affb05509171d5c4553b7795977b0e75e |
| 单表忽略索引 | 30 | 7.6299 | 080a9ed428559ef602668b4c00f114f1a11c3f6b02a435f0bdc154578e4d7f22 |
| 单表使用索引 | 30 | 0.2047 | 080a9ed428559ef602668b4c00f114f1a11c3f6b02a435f0bdc154578e4d7f22 |

三表JOIN优化前/后中位耗时比为 12.36 倍。结果均非空且逐行规范化摘要一致；索引实验的COUNT结果也一致。强制访问路径是用于隔离索引效果的实验控制，不表示默认优化器一定会选择低效计划。

### JOIN优化前
```sql
SELECT u.id, u.full_name, COUNT(r.id) AS total_rides, SUM(r.amount) AS total_spend
FROM users u JOIN rfid_cards c ON c.user_id=u.id
JOIN rental_records r IGNORE INDEX (ix_rental_card_started, ix_rental_bike_status) ON (r.card_id + 0)=c.id
WHERE c.card_no IN ('RFID-PERF-0000001','RFID-PERF-0001000','RFID-PERF-0010000')
AND r.status='finished'
GROUP BY u.id,u.full_name ORDER BY u.id
```

```text
=============================================================
|ID|OPERATOR               |NAME      |EST.ROWS|EST.TIME(us)|
-------------------------------------------------------------
|0 |SORT                   |          |3       |20445       |
|1 |└─HASH GROUP BY        |          |3       |20444       |
|2 |  └─HASH JOIN          |          |9       |20442       |
|3 |    ├─NESTED-LOOP JOIN |          |4       |76          |
|4 |    │ ├─TABLE GET      |c(card_no)|3       |28          |
|5 |    │ └─TABLE GET      |u         |1       |16          |
|6 |    └─TABLE FULL SCAN  |r         |100030  |11240       |
=============================================================
Outputs & filters:
-------------------------------------
  0 - output([u.id], [u.full_name], [T_FUN_COUNT(r.id)], [T_FUN_SUM(r.amount)]), filter(nil), rowset=256
      sort_keys([u.id, ASC])
  1 - output([u.id], [u.full_name], [T_FUN_COUNT(r.id)], [T_FUN_SUM(r.amount)]), filter(nil), rowset=256
      group([u.id]), agg_func([T_FUN_COUNT(r.id)], [T_FUN_SUM(r.amount)])
  2 - output([u.id], [u.full_name], [r.id], [r.amount]), filter(nil), rowset=256
      equal_conds([r.card_id + 0 = c.id]), other_conds(nil)
  3 - output([u.id], [u.full_name], [c.id]), filter(nil), rowset=256
      conds(nil), nl_params_([c.user_id(:1)]), use_batch=true
  4 - output([c.id], [c.user_id]), filter(nil), rowset=256
      access([c.id], [c.user_id]), partitions(p0)
      is_index_back=true, is_global_index=false, 
      range_key([c.card_no], [c.shadow_pk_0]), range[RFID-PERF-0000001,NULL ; RFID-PERF-0000001,NULL], [RFID-PERF-0001000,NULL ; RFID-PERF-0001000,NULL],
       [RFID-PERF-0010000,NULL ; RFID-PERF-0010000,NULL], 
      range_cond([c.card_no IN ('RFID-PERF-0000001', 'RFID-PERF-0001000', 'RFID-PERF-0010000')])
  5 - output([u.id], [u.full_name]), filter(nil), rowset=256
      access([GROUP_ID], [u.id], [u.full_name]), partitions(p0)
      is_index_back=false, is_global_index=false, 
      range_key([u.id]), range(MIN ; MAX), 
      range_cond([:1 = u.id])
  6 - output([r.id], [r.card_id], [r.amount]), filter([r.status = 'finished']), rowset=256
      access([r.id], [r.card_id], [r.status], [r.amount]), partitions(p0)
      is_index_back=false, is_global_index=false, filter_before_indexback[false], 
      range_key([r.id]), range(MIN ; MAX)always true
```
逐次耗时/ms：[9.0251, 8.7234, 8.7578, 8.6695, 8.8346]

### JOIN优化后
```sql
SELECT u.id, u.full_name, COUNT(r.id) AS total_rides, SUM(r.amount) AS total_spend
FROM users u JOIN rfid_cards c ON c.user_id=u.id
JOIN rental_records r FORCE INDEX (ix_rental_card_started) ON r.card_id=c.id
WHERE c.card_no IN ('RFID-PERF-0000001','RFID-PERF-0001000','RFID-PERF-0010000')
AND r.status='finished'
GROUP BY u.id,u.full_name ORDER BY u.id
```

```text
=============================================================================
|ID|OPERATOR                |NAME                     |EST.ROWS|EST.TIME(us)|
-----------------------------------------------------------------------------
|0 |SORT                    |                         |3       |556         |
|1 |└─HASH GROUP BY         |                         |3       |555         |
|2 |  └─NESTED-LOOP JOIN    |                         |9       |553         |
|3 |    ├─NESTED-LOOP JOIN  |                         |7       |453         |
|4 |    │ ├─TABLE GET       |c(card_no)               |3       |28          |
|5 |    │ └─TABLE RANGE SCAN|r(ix_rental_card_started)|353     |133         |
|6 |    └─TABLE GET         |u                        |1       |16          |
=============================================================================
Outputs & filters:
-------------------------------------
  0 - output([u.id], [u.full_name], [T_FUN_COUNT(r.id)], [T_FUN_SUM(r.amount)]), filter(nil), rowset=16
      sort_keys([u.id, ASC])
  1 - output([u.id], [u.full_name], [T_FUN_COUNT(r.id)], [T_FUN_SUM(r.amount)]), filter(nil), rowset=16
      group([u.id]), agg_func([T_FUN_COUNT(r.id)], [T_FUN_SUM(r.amount)])
  2 - output([u.id], [u.full_name], [r.id], [r.amount]), filter(nil), rowset=16
      conds(nil), nl_params_([c.user_id(:1)]), use_batch=true
  3 - output([c.user_id], [r.id], [r.amount]), filter(nil), rowset=16
      conds(nil), nl_params_([c.id(:2)]), use_batch=true
  4 - output([c.id], [c.user_id]), filter(nil), rowset=16
      access([c.id], [c.user_id]), partitions(p0)
      is_index_back=true, is_global_index=false, 
      range_key([c.card_no], [c.shadow_pk_0]), range[RFID-PERF-0000001,NULL ; RFID-PERF-0000001,NULL], [RFID-PERF-0001000,NULL ; RFID-PERF-0001000,NULL],
       [RFID-PERF-0010000,NULL ; RFID-PERF-0010000,NULL], 
      range_cond([c.card_no IN ('RFID-PERF-0000001', 'RFID-PERF-0001000', 'RFID-PERF-0010000')])
  5 - output([r.id], [r.amount]), filter([r.status = 'finished']), rowset=16
      access([GROUP_ID], [r.id], [r.status], [r.amount]), partitions(p0)
      is_index_back=true, is_global_index=false, filter_before_indexback[false], 
      range_key([r.card_id], [r.rented_at], [r.id]), range(MIN ; MAX), 
      range_cond([r.card_id = :2])
  6 - output([u.id], [u.full_name]), filter(nil), rowset=16
      access([GROUP_ID], [u.id], [u.full_name]), partitions(p0)
      is_index_back=false, is_global_index=false, 
      range_key([u.id]), range(MIN ; MAX), 
      range_cond([:1 = u.id])
```
逐次耗时/ms：[0.7297, 0.7085, 0.7613, 0.6238, 0.4894]

### 单表忽略索引
```sql
SELECT COUNT(*) FROM rental_records IGNORE INDEX (ix_rental_card_started, ix_rental_bike_status) WHERE card_id = (SELECT id FROM rfid_cards WHERE card_no='RFID-PERF-0001000')
```

```text
==================================================================
|ID|OPERATOR           |NAME               |EST.ROWS|EST.TIME(us)|
------------------------------------------------------------------
|0 |SCALAR GROUP BY    |                   |1       |3719        |
|1 |└─NESTED-LOOP JOIN |                   |3       |3719        |
|2 |  ├─TABLE GET      |rfid_cards(card_no)|1       |5           |
|3 |  └─TABLE FULL SCAN|rental_records     |100030  |2601        |
==================================================================
Outputs & filters:
-------------------------------------
  0 - output([T_FUN_COUNT(*)]), filter(nil), rowset=256
      group(nil), agg_func([T_FUN_COUNT(*)])
  1 - output(nil), filter(nil), rowset=256
      conds([rental_records.card_id = rfid_cards.id]), nl_params_(nil), use_batch=false
  2 - output([rfid_cards.id]), filter(nil), rowset=256
      access([rfid_cards.id]), partitions(p0)
      is_index_back=false, is_global_index=false, 
      range_key([rfid_cards.card_no], [rfid_cards.shadow_pk_0]), range[RFID-PERF-0001000,NULL ; RFID-PERF-0001000,NULL], 
      range_cond([rfid_cards.card_no = 'RFID-PERF-0001000'])
  3 - output([rental_records.card_id]), filter(nil), rowset=256
      access([rental_records.card_id]), partitions(p0)
      is_index_back=false, is_global_index=false, 
      range_key([rental_records.id]), range(MIN ; MAX)always true
```
逐次耗时/ms：[7.4864, 12.8904, 7.4161, 13.9365, 7.5655, 7.394, 7.7833, 7.2916, 7.8432, 7.6949, 8.1305, 7.3859, 7.4211, 9.8928, 8.4884, 7.679, 7.491, 7.3439, 8.2111, 7.6959, 7.4975, 7.45, 7.1922, 7.495, 7.5807, 8.2323, 7.7493, 8.0643, 7.5509, 7.9805]

### 单表使用索引
```sql
SELECT COUNT(*) FROM rental_records FORCE INDEX (ix_rental_card_started) WHERE card_id = (SELECT id FROM rfid_cards WHERE card_no='RFID-PERF-0001000')
```

```text
======================================================================================
|ID|OPERATOR            |NAME                                  |EST.ROWS|EST.TIME(us)|
--------------------------------------------------------------------------------------
|0 |SCALAR GROUP BY     |                                      |1       |21          |
|1 |└─NESTED-LOOP JOIN  |                                      |3       |21          |
|2 |  ├─TABLE GET       |rfid_cards(card_no)                   |1       |5           |
|3 |  └─TABLE RANGE SCAN|rental_records(ix_rental_card_started)|2       |16          |
======================================================================================
Outputs & filters:
-------------------------------------
  0 - output([T_FUN_COUNT(*)]), filter(nil), rowset=16
      group(nil), agg_func([T_FUN_COUNT(*)])
  1 - output(nil), filter(nil), rowset=16
      conds(nil), nl_params_([rfid_cards.id(:1)]), use_batch=true
  2 - output([rfid_cards.id]), filter(nil), rowset=16
      access([rfid_cards.id]), partitions(p0)
      is_index_back=false, is_global_index=false, 
      range_key([rfid_cards.card_no], [rfid_cards.shadow_pk_0]), range[RFID-PERF-0001000,NULL ; RFID-PERF-0001000,NULL], 
      range_cond([rfid_cards.card_no = 'RFID-PERF-0001000'])
  3 - output(nil), filter(nil), rowset=16
      access([GROUP_ID]), partitions(p0)
      is_index_back=false, is_global_index=false, 
      range_key([rental_records.card_id], [rental_records.rented_at], [rental_records.id]), range(MIN ; MAX), 
      range_cond([rental_records.card_id = :1])
```
逐次耗时/ms：[0.4109, 0.2763, 0.2279, 0.2027, 0.1966, 0.315, 0.2497, 0.2004, 0.1693, 0.2005, 0.1767, 0.1658, 0.1695, 0.1946, 0.2009, 0.2347, 0.1793, 0.1735, 0.1835, 0.1672, 0.185, 0.2275, 0.2582, 0.2434, 0.2338, 0.2322, 0.2199, 0.2133, 0.2067, 0.231]

![查询耗时](figures/query_comparison.png)

索引的收益来自减少扫描的记录数。索引也增加写入维护与存储成本，低选择性条件未必获益。OceanBase存储引擎涉及LSM体系，本报告将Python自实现B+树作为算法教学，不把它等同于OceanBase的物理存储实现；相关概念参考官方存储架构文档。

### 顺序扫描、B+树和散列算法比较
```text
linear_scan: 69.450ms / 1000 exact searches
bplus_tree: 0.602ms / 1000 exact searches
hash_index: 0.461ms / 1000 exact searches
B+ tree additionally supports ordered range queries; hash table does not.

```
这里比较10000条内存记录上的1000次等值查找。散列索引使用整数键乘法散列，以桶内链表处理冲突；装载因子超过0.75时桶数翻倍并重新散列，支持插入、更新、检索和删除。平均等值查找为O(1)，大量冲突时可退化为O(n)。B+树支持额外的有序范围查询；此结果不代表数据库端支持USING HASH二级索引，也不能与数据库SQL计时直接横向比较。

散列表核心代码：

```python
"""Integer-key hash index using separate chaining and load-factor resizing.

This teaching implementation is independent of OceanBase's storage engine.
"""
class HashIndex:
    def __init__(self, capacity=8):
        if capacity < 1 or capacity & (capacity - 1):
            raise ValueError('capacity must be a positive power of two')
        self.buckets = [[] for _ in range(capacity)]
        self.size = 0

    def _slot(self, key):
        if not isinstance(key, int):
            raise TypeError('integer keys required')
        return (key * 2654435761) % len(self.buckets)

    def insert(self, key, value):
        bucket = self.buckets[self._slot(key)]
        for i, (stored, _) in enumerate(bucket):
            if stored == key:
                bucket[i] = (key, value)
                return
        bucket.append((key, value))
        self.size += 1
        if self.size > len(self.buckets) * 0.75:
            old = self.buckets
            self.buckets = [[] for _ in range(len(old) * 2)]
            self.size = 0
            for chain in old:
                for stored, item in chain:
                    self.insert(stored, item)

    def get(self, key):
        for stored, value in self.buckets[self._slot(key)]:
            if stored == key:
                return value
        return None

    def delete(self, key):
        bucket = self.buckets[self._slot(key)]
        for i, (stored, _) in enumerate(bucket):
            if stored == key:
                bucket.pop(i)
                self.size -= 1
                return True
        return False

    def __len__(self):
        return self.size
```

测试覆盖同桶冲突、重复键更新、删除、查找失败和扩容后的数据保持。

![散列表实际终端测试截图](figures/terminal_hash.png)

## 7 并发一致性问题与修复

原代码的独立100客户端复现中，成功16次、未结束订单16笔。诊断发现驱动请求autocommit=False，但未保护连接服务器端@@autocommit=1，行锁没有保持到整个业务事务结束。修复在连接池checkout事件显式关闭自动提交，修复后@@autocommit=0。回归验证插入flush后rollback，新会话中剩余0条。失败证据保存在concurrency_failure.json；下表为修复后复测。

```python
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=1200,
    connect_args={'check_same_thread': False} if IS_SQLITE else {},
    echo=os.getenv('SQL_ECHO', '0') == '1')

def enforce_transaction_mode(target_engine):
    """Ensure pooled MySQL connections really have autocommit disabled.

    Some compatible servers report autocommit enabled after driver/dialect
    initialization despite the driver's requested default. SQLAlchemy sessions
    rely on DBAPI transaction mode for SELECT FOR UPDATE and rollback semantics.
    Check on checkout, after dialect initialization and when a pool reuses a
    connection whose session settings may have changed.
    """
    if target_engine.dialect.name == 'sqlite':
        return target_engine

    @event.listens_for(target_engine, 'checkout')
    def disable_autocommit(connection, _record, _proxy):
        connection.autocommit(False)
        if connection.get_autocommit():
            raise RuntimeError('Database connection must disable autocommit')

    return target_engine
```

无锁版本采用“读取车辆可用状态→写入租赁”的分离检查；屏障强制所有客户端先看到可用状态，再允许写入，稳定重现竞态。它仅对带RACE前缀的临时车辆和卡执行，不接入业务API。这个调度是有意构造的最坏交错，不是现实发生概率估计。

修复版直接调用生产rent_bike：同一事务先锁卡、再锁车，检查车辆状态与该卡活跃订单，然后更新车辆并写入订单，失败回滚。对1、10、100客户端各做三轮；1为基准，10/100体现业务量扩大10倍、100倍。业务冲突和数据库异常分开统计；吞吐是包含被拒绝请求的尝试吞吐，不能称为成功租车吞吐。

| 并发 | 版本 | 轮次 | 成功 | 业务冲突 | 数据库异常 | 未结束订单 | 平均延迟/ms | P95/ms | 尝试/秒 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | unsafe | 1 | 1 | 0 | 0 | 1 | 28.90 | 28.90 | 31.12 |
| 1 | unsafe | 2 | 1 | 0 | 0 | 1 | 19.37 | 19.37 | 49.78 |
| 1 | unsafe | 3 | 1 | 0 | 0 | 1 | 26.70 | 26.70 | 36.52 |
| 1 | safe | 1 | 1 | 0 | 0 | 1 | 31.52 | 31.52 | 31.17 |
| 1 | safe | 2 | 1 | 0 | 0 | 1 | 32.86 | 32.86 | 29.92 |
| 1 | safe | 3 | 1 | 0 | 0 | 1 | 38.89 | 38.89 | 25.33 |
| 10 | unsafe | 1 | 10 | 0 | 0 | 10 | 112.48 | 141.91 | 65.65 |
| 10 | unsafe | 2 | 10 | 0 | 0 | 10 | 110.18 | 145.32 | 66.53 |
| 10 | unsafe | 3 | 10 | 0 | 0 | 10 | 86.50 | 118.20 | 79.02 |
| 10 | safe | 1 | 1 | 9 | 0 | 1 | 63.88 | 69.58 | 140.15 |
| 10 | safe | 2 | 1 | 9 | 0 | 1 | 65.79 | 69.99 | 138.96 |
| 10 | safe | 3 | 1 | 9 | 0 | 1 | 69.27 | 76.21 | 126.85 |
| 100 | unsafe | 1 | 100 | 0 | 0 | 100 | 679.43 | 798.02 | 104.55 |
| 100 | unsafe | 2 | 100 | 0 | 0 | 100 | 765.65 | 928.98 | 94.45 |
| 100 | unsafe | 3 | 100 | 0 | 0 | 100 | 741.47 | 936.87 | 93.19 |
| 100 | safe | 1 | 1 | 99 | 0 | 1 | 604.88 | 698.60 | 138.08 |
| 100 | safe | 2 | 1 | 99 | 0 | 1 | 686.90 | 754.66 | 128.29 |
| 100 | safe | 3 | 1 | 99 | 0 | 1 | 706.42 | 770.92 | 125.37 |

![并发对照](figures/concurrency.png)

无锁实验在多客户端下出现同一车辆多笔未结束订单；加锁版各轮均只有1次成功、1笔未结束订单，其他为业务冲突，证明此竞争场景下互斥约束得到维护。安全版延迟包含锁等待和调度；拒绝得快不意味着能完成更多成功租赁。该实验验证直接数据库访问下的租车竞争，没有覆盖所有混合读写、网络故障与多节点负载。

修复核心代码：
```python
def rent_bike(db: Session, card_id: int, bike_id: int) -> Rental:
    """Lock card then bike. All paths modifying these rows follow this lock order."""
    try:
        card = db.execute(select(Card).where(Card.id == card_id).with_for_update()).scalar_one_or_none()
        if not card: bad('射频卡不存在', 404)
        if card.status != 'active': bad('射频卡已停用')
        if card.balance <= 0: bad('余额不足，请先充值')
        bike = db.execute(select(Bicycle).where(Bicycle.id == bike_id).with_for_update()).scalar_one_or_none()
        if not bike: bad('自行车不存在', 404)
        if bike.status != 'available': bad('自行车当前不可租借', 409)
        active = db.scalar(select(Rental.id).where(Rental.card_id == card_id, Rental.status == 'renting').limit(1))
        if active: bad('该卡有尚未归还的自行车', 409)
        bike.status = 'rented'
        record = Rental(card_id=card_id, bicycle_id=bike_id, status='renting')
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
    except Exception:
        db.rollback()
        raise

```

## 8 数据结构变更、校验与恢复

在批量造数前，用小规模演示数据执行完整流程：导出六表所有映射字段，恢复到独立OceanBase数据库，再按主键排序逐行规范化并计算SHA-256，同时比较行数。源库不删除、不覆盖。恢复目标：`bike_rental_course_restore_20261108064111`。

| 表 | 源行数 | 恢复行数 | 逐字段摘要一致 |
| --- | --- | --- | --- |
| users | 13 | 13 | True |
| rfid_cards | 12 | 12 | True |
| bicycles | 24 | 24 | True |
| recharge_terminals | 12 | 12 | True |
| rental_records | 30 | 30 | True |
| recharge_records | 19 | 19 | True |

```sql
ALTER TABLE bicycles ADD COLUMN maintenance_note VARCHAR(255) NULL;
SHOW COLUMNS FROM bicycles;
SELECT COUNT(*) FROM rental_records r LEFT JOIN bicycles b ON b.id=r.bicycle_id WHERE b.id IS NULL;
ALTER TABLE bicycles DROP COLUMN maintenance_note;
```

增加可空字段后，原有全部映射字段的摘要保持一致，孤立租赁记录数为0；实验最后删除新增字段，恢复原结构。这里验证的是逻辑快照及结构变更前后数据完整性；没有模拟物理灾难、时间点恢复或持续流量下的在线DDL延迟，且不是60万条数据的全量恢复实验。

## 9 B+树实现与测试

内部结点保存分隔键与子结点，叶结点保存键值并通过链表支持范围检索。插入溢出时分裂叶结点并向父结点传播；删除不足时向相邻结点借位或合并，必要时收缩根。check验证有序性、容量约束、层高与叶链一致性。测试包括重复键更新、范围查询，以及不同阶数下500个键随机插入和逐个删除后检查不变量。

```python
class BPlusTree:
    def __init__(self, order: int = 4):
        if order < 3:
            raise ValueError('order must be >= 3')
        self.order = order
        self.root = Node(leaf=True)

    @staticmethod
    def _min_key(node: Node) -> int:
        while not node.leaf:
            node = node.children[0]
        return node.keys[0]

    def _refresh(self, node: Node):
        if not node.leaf:
            node.keys = [self._min_key(child) for child in node.children[1:]]

    def _leaf(self, key: int) -> Node:
        node = self.root
        while not node.leaf:
            node = node.children[bisect_right(node.keys, key)]
        return node

    def get(self, key: int):
        leaf = self._leaf(key)
        i = bisect_left(leaf.keys, key)
        return leaf.values[i] if i < len(leaf.keys) and leaf.keys[i] == key else None

    def insert(self, key: int, value):
        right = self._insert(self.root, key, value)
        if right:
            self.root = Node(leaf=False, children=[self.root, right])
            self._refresh(self.root)

    def _insert(self, node: Node, key: int, value):
        if node.leaf:
            i = bisect_left(node.keys, key)
            if i < len(node.keys) and node.keys[i] == key:
                node.values[i] = value
                return None
            node.keys.insert(i, key)
            node.values.insert(i, value)
            if len(node.keys) <= self.order - 1: return None
            mid = (len(node.keys) + 1) // 2
            right = Node(True, keys=node.keys[mid:], values=node.values[mid:], next=node.next)
            node.keys, node.values, node.next = node.keys[:mid], node.values[:mid], right
            return right
        index = bisect_right(node.keys, key)
        right = self._insert(node.children[index], key, value)
        if right: node.children.insert(index + 1, right)
        self._refresh(node)
        if len(node.children) <= self.order: return None
        mid = (len(node.children) + 1) // 2
        sibling = Node(False, children=node.children[mid:])
        node.children = node.children[:mid]
        self._refresh(node)
        self._refresh(sibling)
        return sibling

    def delete(self, key: int) -> bool:
        removed = self._delete(self.root, key)
        if not self.root.leaf and len(self.root.children) == 1:
            self.root = self.root.children[0]
        return removed

    def _underflow(self, node: Node) -> bool:
        if node.leaf:
            return len(node.keys) < ceil((self.order - 1) / 2)
        return len(node.children) < ceil(self.order / 2)

    def _can_lend(self, node: Node) -> bool:
        if node.leaf:
            return len(node.keys) > ceil((self.order - 1) / 2)
        return len(node.children) > ceil(self.order / 2)

    def _delete(self, node: Node, key: int) -> bool:
        if node.leaf:
            i = bisect_left(node.keys, key)
            if i >= len(node.keys) or node.keys[i] != key: return False
            node.keys.pop(i)
            node.values.pop(i)
            return True
        i = bisect_right(node.keys, key)
        deleted = self._delete(node.children[i], key)
        if not deleted: return False
        child = node.children[i]
        if self._underflow(child):
            left = node.children[i-1] if i > 0 else None
            right = node.children[i+1] if i+1 < len(node.children) else None
            if left and self._can_lend(left):
                if child.leaf:
                    child.keys.insert(0, left.keys.pop())
                    child.values.insert(0, left.values.pop())
                else:
                    child.children.insert(0, left.children.pop())
                    self._refresh(left)
                    self._refresh(child)
            elif right and self._can_lend(right):
                if child.leaf:
                    child.keys.append(right.keys.pop(0))
                    child.values.append(right.values.pop(0))
                else:
                    child.children.append(right.children.pop(0))
                    self._refresh(right)
                    self._refresh(child)
            elif left:
                if child.leaf:
                    left.keys.extend(child.keys)
                    left.values.extend(child.values)
                    left.next = child.next
                else:
                    left.children.extend(child.children)
                    self._refresh(left)
                node.children.pop(i)
            elif right:
                if child.leaf:
                    child.keys.extend(right.keys)
                    child.values.extend(right.values)
                    child.next = right.next
                else:
                    child.children.extend(right.children)
                    self._refresh(child)
                node.children.pop(i+1)
        self._refresh(node)
        return True

    def range_query(self, low: int, high: int) -> list[tuple[int, object]]:
        node = self._leaf(low)
        results = []
        while node:
            for key, value in zip(node.keys, node.values):
                if key > high: return results
                if key >= low: results.append((key, value))
            node = node.next
        return results
```

B+树测试实例输出：
```json
{
  "lookup_7": "7",
  "range_3_5": [
    [
      3,
      "3"
    ],
    [
      4,
      "4"
    ],
    [
      5,
      "5"
    ]
  ],
  "all_deleted_empty": true
}
```

![B+树实际终端测试截图](figures/terminal_bplus.png)

## 10 冲突可串行性判别

同一数据项被不同事务访问，且至少一个为写操作时，按调度先后在事务前驱图中添加有向边；拓扑排序能访问全部事务则无环，可得到串行等价顺序；否则不可冲突串行化。读读不产生冲突边。

```python
"""Conflict serializability by precedence graph and topological sort.
Each operation is (transaction_id, operation ['R'|'W'], data_item).
"""
from collections import defaultdict, deque

def analyze(schedule: list[tuple[str,str,str]]) -> dict:
    transactions = list(dict.fromkeys(op[0] for op in schedule))
    graph = {t:set() for t in transactions}
    conflicts = []
    for i, (t1, mode1, item1) in enumerate(schedule):
        if mode1 not in ('R','W'): raise ValueError('operation must be R or W')
        for t2, mode2, item2 in schedule[i+1:]:
            if t1 != t2 and item1 == item2 and (mode1=='W' or mode2=='W'):
                graph[t1].add(t2)
                conflicts.append((t1,t2,item1))
    indegree = {t:0 for t in transactions}
    for neighbors in graph.values():
        for target in neighbors: indegree[target] += 1
    queue = deque(t for t in transactions if indegree[t] == 0)
    order = []
    while queue:
        t = queue.popleft()
        order.append(t)
        for next_t in sorted(graph[t]):
            indegree[next_t] -= 1
            if indegree[next_t] == 0: queue.append(next_t)
    return {'serializable': len(order)==len(transactions),
            'serial_order': order if len(order)==len(transactions) else None,
            'edges': {t:sorted(v) for t,v in graph.items()}, 'conflicts': conflicts}

if __name__ == '__main__':
    ok = [('T1','R','A'),('T1','W','A'),('T2','R','A'),('T2','W','B')]
    cycle = [('T1','W','A'),('T2','W','A'),('T2','W','B'),('T1','W','B')]
    print('可串行化案例:',analyze(ok))
    print('不可串行化案例:',analyze(cycle))
```

实测案例：
```json
{
  "无环": {
    "serializable": true,
    "serial_order": [
      "T1",
      "T2"
    ],
    "edges": {
      "T1": [
        "T2"
      ],
      "T2": []
    },
    "conflicts": [
      [
        "T1",
        "T2",
        "A"
      ]
    ]
  },
  "有环": {
    "serializable": false,
    "serial_order": null,
    "edges": {
      "T1": [
        "T2"
      ],
      "T2": [
        "T1"
      ]
    },
    "conflicts": [
      [
        "T1",
        "T2",
        "A"
      ],
      [
        "T2",
        "T1",
        "B"
      ]
    ]
  }
}
```

![冲突可串行性实际终端测试截图](figures/terminal_serializability.png)

## 11 Paxos协议实现与测试

采用单值Paxos模拟。提议者发送Prepare，接受者承诺不再接受更小编号；收到多数Promise后，继承其中编号最高的已接受值；Accept获得多数票则选定。5个接受者中1个离线仍有多数；已有A被选定后，高编号提议B必须继承A；仅2个在线时不能选定，恢复在线后可重试。

```python
"""Single-Decree Paxos classroom simulation.
No network, persistence, elections, or log replication; NOT production consensus.
"""
from dataclasses import dataclass
from typing import Any

@dataclass
class Acceptor:
    name: str
    online: bool = True
    promised: int = -1
    accepted_n: int = -1
    accepted_value: Any = None

    def prepare(self, ballot: int):
        if not self.online or ballot <= self.promised: return None
        self.promised = ballot
        return (self.accepted_n, self.accepted_value)

    def accept(self, ballot: int, value):
        if not self.online or ballot < self.promised: return False
        self.promised = ballot
        self.accepted_n = ballot
        self.accepted_value = value
        return True

class Paxos:
    def __init__(self, count=5):
        if count < 3 or count%2==0: raise ValueError('Use odd count >= 3')
        self.acceptors = [Acceptor(f'A{i}') for i in range(count)]
        self.chosen = None
        self.logs = []

    def propose(self, ballot: int, value):
        majority = len(self.acceptors)//2 + 1
        promises = []
        for a in self.acceptors:
            answer = a.prepare(ballot)
            if answer is not None: promises.append((a,answer))
        self.logs.append(f'Prepare ballot={ballot}, Promises={len(promises)}/{len(self.acceptors)}')
        if len(promises)<majority:
            self.logs.append('No majority: proposal rejected')
            return False, None
        # Paxos safety rule: carry forward highest accepted proposal value.
        accepted = [v for _, (n, v) in promises if n >= 0]
        if accepted:
            n, chosen_value = max((n,v) for _, (n,v) in promises if n >= 0)
            value = chosen_value
        votes = sum(a.accept(ballot,value) for a,_ in promises)
        success = votes>=majority
        if success: self.chosen = value
        self.logs.append(f'Accept ballot={ballot}, votes={votes}, chosen={value if success else None}')
        return success, value if success else None

if __name__ == '__main__':
    p = Paxos(5)
    p.acceptors[-1].online=False
    print('提案 100:',p.propose(100,'租车成功'))
    print('更高提案 200:',p.propose(200,'租车失败（不能覆盖已选值）'))
    print('\n'.join(p.logs))
```

```json
{
  "first": [
    true,
    "A"
  ],
  "higher_ballot": [
    true,
    "A"
  ],
  "no_majority": [
    false,
    null
  ],
  "recovery": [
    true,
    "X"
  ],
  "logs": [
    "Prepare ballot=10, Promises=4/5",
    "Accept ballot=10, votes=4, chosen=A",
    "Prepare ballot=20, Promises=4/5",
    "Accept ballot=20, votes=4, chosen=A",
    "Prepare ballot=1, Promises=2/5",
    "No majority: proposal rejected",
    "Prepare ballot=2, Promises=5/5",
    "Accept ballot=2, votes=5, chosen=X"
  ]
}
```

这是进程内、无网络与持久化的单值协议教学实现，没有实现Multi-Paxos、日志复制和节点重启持久恢复，也没有把它作为OceanBase底层共识的实验证据。

![Paxos实际终端测试截图](figures/terminal_paxos.png)

## 12 核心算法测试结果

```text
============================= test session starts ==============================
platform linux -- Python 3.14.9, pytest-9.2.0, pluggy-1.7.0 -- /home/wangs/Desktop/bike-rental-system/backend/.venv/bin/python
cachedir: .pytest_cache
rootdir: /home/wangs/Desktop/bike-rental-system
configfile: pytest.ini
plugins: anyio-4.16.0
collecting ... collected 11 items

algorithms/bplus_tree/test_bplus_tree.py::test_basic PASSED              [  9%]
algorithms/bplus_tree/test_bplus_tree.py::test_randomized PASSED         [ 18%]
algorithms/paxos/test_paxos.py::test_majority_and_safety PASSED          [ 27%]
algorithms/paxos/test_paxos.py::test_no_majority PASSED                  [ 36%]
algorithms/serializability/test_serializability.py::test_serializable PASSED [ 45%]
algorithms/serializability/test_serializability.py::test_cycle PASSED    [ 54%]
algorithms/serializability/test_serializability.py::test_read_read_not_conflict PASSED [ 63%]
algorithms/test_hash_index.py::test_collision_update_and_delete PASSED   [ 72%]
algorithms/test_hash_index.py::test_resize_preserves_all_values PASSED   [ 81%]
algorithms/test_hash_index.py::test_invalid_capacity_and_key PASSED      [ 90%]
backend/tests/test_api.py::test_rent_recharge_and_return PASSED          [100%]


```

算法测试覆盖B+树操作、散列表冲突与扩容、冲突可串行性判别和Paxos协议；各算法配图为Xterm终端实际执行示例与测试程序后的窗口截图，展示输入、输出和测试结果。接口测试为辅助验证，不作为OceanBase性能实验依据。

![CRUD测试输出](figures/evidence_crud.png)

图片由实际测试日志排版生成，原始记录保存在results/course/。

![并发测试输出](figures/evidence_concurrency.png)

图片由实际测试日志排版生成，原始记录保存在results/course/。

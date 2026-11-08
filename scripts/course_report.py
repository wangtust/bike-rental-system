"""Build an evidence-backed Markdown + Word report from actual course results."""
import json
import re
from pathlib import Path
import statistics
from datetime import datetime
from course_common import ROOT,OUT
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from docx import Document
from docx.shared import Inches,Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

REPORT=ROOT/'report';FIG=REPORT/'figures';FIG.mkdir(exist_ok=True)
font=next((f.fname for f in font_manager.fontManager.ttflist if 'NotoSansCJK' in f.fname),None)
if not font:
    import subprocess
    font=subprocess.check_output(['fc-match','-f','%{file}','Noto Sans CJK SC'],text=True)
font_manager.fontManager.addfont(font)
plt.rcParams['font.family']=font_manager.FontProperties(fname=font).get_name()
plt.rcParams['axes.unicode_minus']=False

def read(name):return json.loads((OUT/f'{name}.json').read_text())
def figsave(name):plt.savefig(FIG/name,dpi=160,bbox_inches='tight');plt.close()
def table(headers,rows):return '\n'.join(['| '+' | '.join(map(str,headers))+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(str(x).replace('|','／').replace('\n',' ') for x in r)+' |' for r in rows])
def code(path,start=0,end=None):return '```python\n'+'\n'.join((ROOT/path).read_text().splitlines()[start:end])+'\n```'

def figures(q,con):
    _,ax=plt.subplots(figsize=(8,4))
    names=['JOIN 优化前','JOIN 优化后','单表忽略索引','单表使用索引']
    vals=[q['join']['before']['median_ms'],q['join']['after']['median_ms'],q['index']['without_index']['median_ms'],q['index']['with_index']['median_ms']]
    ax.bar(names,vals,color=['#c66','#398','#c66','#398']);ax.set_ylabel('中位耗时 / ms')
    for i,v in enumerate(vals):ax.text(i,v,f'{v:.3f}',ha='center',va='bottom')
    ax.set_title('同一结果集，改变索引访问路径');figsave('query_comparison.png')
    _,axes=plt.subplots(1,2,figsize=(10,4))
    for mode,label,color in [('unsafe','无锁检查后写入','#c66'),('safe','事务与行锁','#398')]:
        rs=[statistics.mean(t['open_rentals'] for t in con['trials'] if t['clients']==n and t['mode']==mode) for n in [1,10,100]]
        ls=[statistics.mean(t['mean_latency_ms'] for t in con['trials'] if t['clients']==n and t['mode']==mode) for n in [1,10,100]]
        axes[0].plot([1,10,100],rs,'o-',label=label,color=color);axes[1].plot([1,10,100],ls,'o-',label=label,color=color)
    for ax in axes:ax.set_xscale('log');ax.set_xticks([1,10,100],['1','10','100']);ax.set_xlabel('并发客户端数');ax.legend()
    axes[0].set_ylabel('同一车辆的未结束订单数');axes[1].set_ylabel('平均延迟 / ms（3轮均值）');figsave('concurrency.png')
    # Vector E-R diagram: entity attributes and noncrossing, cardinality-labelled links.
    from matplotlib.patches import Rectangle
    fig,ax=plt.subplots(figsize=(10,7.5))
    entity_text=[]
    ax.set_xlim(0,12);ax.set_ylim(0,9);ax.axis('off')
    def entity(x,y,title,attrs):
        w,h=3.35,2.10
        ax.add_patch(Rectangle((x,y),w,h,facecolor='white',edgecolor='#263238',linewidth=1.2))
        ax.add_patch(Rectangle((x,y+h-.62),w,.62,facecolor='#e8eef3',edgecolor='#263238',linewidth=1.0))
        heading=ax.text(x+w/2,y+h-.31,title.replace(' ', '\n', 1),ha='center',va='center',fontsize=11,weight='bold',linespacing=1.05)
        body=ax.text(x+.13,y+h-.75,attrs,ha='left',va='top',fontsize=10.5,linespacing=1.22)
        entity_text.append((x,y,w,h,heading,body))
    entity(4.325,6.75,'用户 users','id（主键） / username（唯一）\nfull_name / phone（唯一）\npassword_hash / role\ncreated_at')
    entity(4.325,3.40,'射频卡 rfid_cards','id（主键） / card_no（唯一）\nuser_id（外键） / balance\nstatus / created_at')
    entity(.15,3.40,'自行车 bicycles','id（主键） / bike_no（唯一）\nmodel / location / status\ncreated_at')
    entity(8.50,3.40,'充值终端 recharge_terminals','id（主键）\nterminal_no（唯一）\nname / location / status')
    entity(.15,.10,'租赁记录 rental_records','id（主键） / card_id（外键）\nbicycle_id（外键） / rented_at\nreturned_at / amount / status')
    entity(8.50,.10,'充值记录 recharge_records','id（主键） / card_id（外键）\nterminal_id（外键） / amount\nbalance_before / balance_after\ncreated_at')
    def link(points,label,labelpos,one,many):
        ax.plot(*zip(*points),color='#263238',linewidth=1.2)
        ax.text(*labelpos,label,ha='center',va='center',fontsize=8,bbox=dict(facecolor='white',edgecolor='none',pad=2))
        ax.text(*one,'1',fontsize=8,ha='center',va='center',bbox=dict(facecolor='white',edgecolor='none',pad=1))
        ax.text(*many,'N',fontsize=8,ha='center',va='center',bbox=dict(facecolor='white',edgecolor='none',pad=1))
    link([(6,6.75),(6,5.50)],'持有',(6,6.12),(6.2,6.58),(6.2,5.66))
    link([(1.825,3.40),(1.825,2.20)],'被租用',(1.825,2.80),(2.03,3.22),(2.03,2.38))
    link([(10.175,3.40),(10.175,2.20)],'办理充值',(10.175,2.80),(10.38,3.22),(10.38,2.38))
    link([(5.15,3.40),(5.15,1.15),(3.50,1.15)],'产生租赁',(5.15,2.60),(5.36,3.22),(3.70,1.35))
    link([(6.85,3.40),(6.85,1.15),(8.50,1.15)],'产生充值',(6.85,2.60),(7.06,3.22),(8.29,1.35))
    fig.canvas.draw()
    renderer=fig.canvas.get_renderer()
    # Keep all labels inside their entity frames before exporting the vector image.
    for x,y,w,h,heading,body in entity_text:
        left,bottom=ax.transData.transform((x+.08,y+.05))
        right,top=ax.transData.transform((x+w-.08,y+h-.05))
        for label in [heading,body]:
            bounds=label.get_window_extent(renderer)
            while bounds.x0 < left or bounds.x1 > right or bounds.y0 < bottom or bounds.y1 > top:
                label.set_fontsize(label.get_fontsize()-.25)
                bounds=label.get_window_extent(renderer)
            assert bounds.x0>=left and bounds.x1<=right and bounds.y0>=bottom and bounds.y1<=top, label.get_text()
    fig.savefig(FIG/'er_diagram.pdf',bbox_inches='tight')
    figsave('er_diagram.png')

def build():
    env,q,con,integrity,load,biz,alg=[read(n) for n in ['environment','queries','concurrency','integrity','load','business','algorithms']]
    tx=read('transaction')
    failure=read('concurrency_failure') if (OUT/'concurrency_failure.json').exists() else None
    figures(q,con)
    meta_path=REPORT/'student.json'
    meta=json.loads(meta_path.read_text()) if meta_path.exists() else {}
    name=meta.get('name','________');student=meta.get('student_id','________');number=meta.get('course_number','21（待本人核对）')
    sections=[]
    def add(s):sections.append(s.strip())
    add(f'''# 城市公共自行车租赁管理系统设计与实现
《数据库前沿技术》小作业实验报告

姓名：{name}　学号：{student}　选课序号：{number}

实验日期：{env['timestamp_utc'][:10]}；需求编号：1（按序号21计算：21 % 10 = 1）。

本报告按照《数据库前沿技术》小作业要求，完成需求说明1的数据库设计、OceanBase实验及数据库核心算法实现与测试。

## 1 用户需求分析
城市公共自行车业务需要把用户、租车卡、车辆、充值终端和历史交易关联起来。用户可以购买多张卡，每张卡只属于一名实名登记用户；射频卡和车辆编号均唯一。一张卡在任意时刻最多有一笔未结束租赁，一辆车也只能存在一笔未结束租赁。归还时计算租期、扣除余额、释放车辆并保留历史。充值由有效终端办理，余额增加和充值流水写入须在同一事务中完成。

管理人员负责用户、卡片、车辆、终端及业务操作；普通用户具备登录与读取权限，当前租还车写接口由管理员办理。实名认证在本项目中体现为姓名和手机号登记，没有接入外部身份核验服务。

异常处理包括余额不足、卡片挂失、车辆维护、重复租车、重复还车及删除有历史交易的卡。可测试的约束是：余额不为负；充值金额大于0且不超过10000元；失败事务不留下半完成订单。为落实按租用时间扣费，计费规则设定为：前30分钟免费，之后每开始30分钟1元；余额不足时充值后再结算。

## 2 E-R设计与关系模式
![E-R图](figures/er_diagram.png)

用户与卡为1:N；卡与租赁、车辆与租赁均为1:N；卡与充值、终端与充值均为1:N。租赁与充值是带有时间、金额属性的业务实体，分别记录卡与车辆、卡与终端之间的历史联系。每个实体转换为一张表；1:N联系在多方加入外键；交易实体用独立id区分同一参与方的多次交易。图中1与N标注历史记录的联系基数，同一卡、同一车辆当前最多一笔未结束租赁的限制由业务事务维护。
''')
    schema=(ROOT/'docs/ER_AND_SCHEMA.md').read_text().split('## 3. 关系模式 / 候选键 / 外键')[1].split('## 4. 索引')[0]
    schema=schema.replace('SQLite 预览模式不支持这种行级锁语义，不用于证明并发一致性。','')
    add(schema)
    add('''候选键要求唯一且非空，模型对用户名、手机号和业务编号设置 UNIQUE 与 NOT NULL。交易表以 id 为候选键，没有把时间戳误当成唯一标识。按当前建模假设，非键属性描述本行对应实体或交易；充值后的余额是为审计保留的快照，需要业务事务维护其与金额的关系。并发唯一租赁属于跨行约束，由卡与车辆行锁和状态检查维护。

## 3 实验环境与建表
''')
    add(table(['项目','实测值'],[['数据库',env['version']],['部署',env['deployment']],['连接','127.0.0.1:2883；test租户；bike_rental_course库'],['系统',env['system']],['Python',env['python']],['逻辑CPU',env['cpu_count']],['事务隔离级别',env['isolation']]]))
    add('实验采用本机单节点 OceanBase Database，完成数据库设计、业务操作和性能对比。\n\n```text\n'+env['memory']+'\n```')
    for t,v in env['schema'].items():add(f'### {t} 建表SQL\n```sql\n{v["create"]}\n```')
    add('## 4 CRUD测试与多方关联业务\n\n每表插入10条、更新1条、删除1条；按先交易表、再卡片与车辆终端、最后用户的顺序删除以满足外键约束。测试结束后清理临时数据。\n\n```text\n'+(OUT/'crud.log').read_text()+'\n```')
    add(table(['业务用例','预期HTTP','实际HTTP'],[[c['case'],c['expected'],c['actual']] for c in biz['cases']]))
    add('所有上表请求均通过 FastAPI TestClient 调用实际业务代码并连接 OceanBase；它们是进程内HTTP集成测试。计费测试将临时租赁起点调整到60分10秒之前，使向上取整租期为61分钟，归还扣2元，20元余额变为18元。测试数据执行后清理，不影响演示用户。\n\n![业务页面](figures/dashboard.png)\n\n![租赁管理](figures/rentals.png)\n\n')
    add(f'''## 5 大规模数据生成
使用SQLAlchemy批量INSERT，每1000行提交一次。六张关联表各新增100000条，用户、卡、车辆、终端之间使用真实生成的主键关联，租赁和充值的外键均指向已存在记录。压测记录是人工合成数据，不代表真实营业收入。

本次生成耗时：{load['elapsed_seconds']:.2f}秒。各表计数如下：
''')
    add(table(['表','实测行数'],list(load['counts'].items())))
    add(table(['数据完整性检查','违规记录数'],list(load['integrity_checks'].items())))
    add('每张表均达到10万条，总量约60万条，未将其表述为百万条。合成数据每张卡对应一条历史租赁，适合索引选择性实验，但不代表真实用户活跃度长尾分布；结论受该数据分布限制。\n\n## 6 索引实验与复杂JOIN优化\n\n租赁表的(card_id, rented_at)复合索引用于按卡检索历史。比较IGNORE INDEX和FORCE INDEX，在相同谓词、相同数据上控制访问路径。先预热一次，再记录单表查询30次、三表JOIN查询5次的全部耗时，以中位数比较。JOIN优化把(r.card_id + 0)=c.id改写为r.card_id=c.id，并采用关联键索引；该整数列非空，加0与直接比较语义一致。JOIN实验是SQL写法与索引策略的组合优化，单表实验则单独控制索引因素。耗时覆盖客户端执行及取回结果，包含本机通信开销。')
    add(table(['实验','次数','中位耗时/ms','结果摘要'],[
        ['JOIN优化前',5,f"{q['join']['before']['median_ms']:.4f}",q['join']['before']['result_sha256']],
        ['JOIN优化后',5,f"{q['join']['after']['median_ms']:.4f}",q['join']['after']['result_sha256']],
        ['单表忽略索引',30,f"{q['index']['without_index']['median_ms']:.4f}",q['index']['without_index']['result_sha256']],
        ['单表使用索引',30,f"{q['index']['with_index']['median_ms']:.4f}",q['index']['with_index']['result_sha256']]]))
    add(f"三表JOIN优化前/后中位耗时比为 {q['join']['speedup']:.2f} 倍。结果均非空且逐行规范化摘要一致；索引实验的COUNT结果也一致。强制访问路径是用于隔离索引效果的实验控制，不表示默认优化器一定会选择低效计划。")
    for title,v in [('JOIN优化前',q['join']['before']),('JOIN优化后',q['join']['after']),('单表忽略索引',q['index']['without_index']),('单表使用索引',q['index']['with_index'])]:
        add('### '+title+'\n```sql\n'+v['sql']+'\n```\n\n```text\n'+'\n'.join(' '.join(map(str,r)) for r in v['explain'])+'\n```\n逐次耗时/ms：'+str(v['samples_ms']))
    add('![查询耗时](figures/query_comparison.png)\n\n索引的收益来自减少扫描的记录数。索引也增加写入维护与存储成本，低选择性条件未必获益。OceanBase存储引擎涉及LSM体系，本报告将Python自实现B+树作为算法教学，不把它等同于OceanBase的物理存储实现；相关概念参考官方存储架构文档。\n\n### 顺序扫描、B+树和散列算法比较\n```text\n'+(OUT/'hash.log').read_text()+'\n```\n这里比较10000条内存记录上的1000次等值查找。散列索引使用整数键乘法散列，以桶内链表处理冲突；装载因子超过0.75时桶数翻倍并重新散列，支持插入、更新、检索和删除。平均等值查找为O(1)，大量冲突时可退化为O(n)。B+树支持额外的有序范围查询；此结果不代表数据库端支持USING HASH二级索引，也不能与数据库SQL计时直接横向比较。')
    add('散列表核心代码：\n\n'+code('algorithms/hash_index.py')+'\n\n测试覆盖同桶冲突、重复键更新、删除、查找失败和扩容后的数据保持。\n\n![散列表终端测试截图](figures/terminal_hash.png)')
    add('## 7 并发一致性问题与修复')
    if failure:
        add(f"原代码的独立100客户端复现中，成功{failure['successes']}次、未结束订单{failure['open_rentals']}笔。诊断发现驱动请求autocommit=False，但未保护连接服务器端@@autocommit={tx['unprotected_server_autocommit']}，行锁没有保持到整个业务事务结束。修复在连接池checkout事件显式关闭自动提交，修复后@@autocommit={tx['guarded_server_autocommit']}。回归验证插入flush后rollback，新会话中剩余{tx['rows_after_explicit_rollback']}条。失败证据保存在concurrency_failure.json；下表为修复后复测。")
    else:
        add(f"连接保护后的@@autocommit={tx['guarded_server_autocommit']}，显式回滚后的剩余记录数为{tx['rows_after_explicit_rollback']}。未留存原代码失败复现时，仅报告当前实测结果。")
    add(code('backend/app/db.py',44,67))
    add('''
无锁版本采用“读取车辆可用状态→写入租赁”的分离检查；屏障强制所有客户端先看到可用状态，再允许写入，稳定重现竞态。它仅对带RACE前缀的临时车辆和卡执行，不接入业务API。这个调度是有意构造的最坏交错，不是现实发生概率估计。

修复版直接调用生产rent_bike：同一事务先锁卡、再锁车，检查车辆状态与该卡活跃订单，然后更新车辆并写入订单，失败回滚。对1、10、100客户端各做三轮；1为基准，10/100体现业务量扩大10倍、100倍。业务冲突和数据库异常分开统计；吞吐是包含被拒绝请求的尝试吞吐，不能称为成功租车吞吐。
''')
    add(table(['并发','版本','轮次','成功','业务冲突','数据库异常','未结束订单','平均延迟/ms','P95/ms','尝试/秒'],[[t['clients'],t['mode'],t['round'],t['successes'],t['business_conflicts'],len(t['errors']),t['open_rentals'],f"{t['mean_latency_ms']:.2f}",f"{t['p95_latency_ms']:.2f}",f"{t['attempts_per_second']:.2f}"] for t in con['trials']]))
    add('![并发对照](figures/concurrency.png)\n\n无锁实验在多客户端下出现同一车辆多笔未结束订单；加锁版各轮均只有1次成功、1笔未结束订单，其他为业务冲突，证明此竞争场景下互斥约束得到维护。安全版延迟包含锁等待和调度；拒绝得快不意味着能完成更多成功租赁。该实验验证直接数据库访问下的租车竞争，没有覆盖所有混合读写、网络故障与多节点负载。\n\n修复核心代码：\n'+code('backend/app/services.py',13,35))
    add('## 8 数据结构变更、校验与恢复\n\n在批量造数前，用小规模演示数据执行完整流程：导出六表所有映射字段，恢复到独立OceanBase数据库，再按主键排序逐行规范化并计算SHA-256，同时比较行数。源库不删除、不覆盖。恢复目标：`'+integrity['restore_database']+'`。')
    add(table(['表','源行数','恢复行数','逐字段摘要一致'],[[t,v['source_count'],v['restored_count'],v['source_sha256']==v['restored_sha256']] for t,v in integrity['tables'].items()]))
    add('```sql\nALTER TABLE bicycles ADD COLUMN maintenance_note VARCHAR(255) NULL;\nSHOW COLUMNS FROM bicycles;\nSELECT COUNT(*) FROM rental_records r LEFT JOIN bicycles b ON b.id=r.bicycle_id WHERE b.id IS NULL;\nALTER TABLE bicycles DROP COLUMN maintenance_note;\n```\n\n增加可空字段后，原有全部映射字段的摘要保持一致，孤立租赁记录数为0；实验最后删除新增字段，恢复原结构。这里验证的是逻辑快照及结构变更前后数据完整性；没有模拟物理灾难、时间点恢复或持续流量下的在线DDL延迟，且不是60万条数据的全量恢复实验。')
    add('## 9 B+树实现与测试\n\n内部结点保存分隔键与子结点，叶结点保存键值并通过链表支持范围检索。插入溢出时分裂叶结点并向父结点传播；删除不足时向相邻结点借位或合并，必要时收缩根。check验证有序性、容量约束、层高与叶链一致性。测试包括重复键更新、范围查询，以及不同阶数下500个键随机插入和逐个删除后检查不变量。\n\n'+code('algorithms/bplus_tree/bplus_tree.py',17,152))
    add('B+树测试实例输出：\n```json\n'+json.dumps(alg['bplus'],ensure_ascii=False,indent=2)+'\n```')
    add('![B+树终端测试截图](figures/terminal_bplus.png)')
    add('## 10 冲突可串行性判别\n\n同一数据项被不同事务访问，且至少一个为写操作时，按调度先后在事务前驱图中添加有向边；拓扑排序能访问全部事务则无环，可得到串行等价顺序；否则不可冲突串行化。读读不产生冲突边。\n\n'+code('algorithms/serializability/serializability.py',0,65))
    add('实测案例：\n```json\n'+json.dumps({'无环':alg['serializable'],'有环':alg['cycle']},ensure_ascii=False,indent=2)+'\n```')
    add('![冲突可串行性终端测试截图](figures/terminal_serializability.png)')
    add('## 11 Paxos协议实现与测试\n\n采用单值Paxos模拟。提议者发送Prepare，接受者承诺不再接受更小编号；收到多数Promise后，继承其中编号最高的已接受值；Accept获得多数票则选定。5个接受者中1个离线仍有多数；已有A被选定后，高编号提议B必须继承A；仅2个在线时不能选定，恢复在线后可重试。\n\n'+code('algorithms/paxos/paxos.py',0,65))
    add('```json\n'+json.dumps(alg['paxos'],ensure_ascii=False,indent=2)+'\n```\n\n这是进程内、无网络与持久化的单值协议教学实现，没有实现Multi-Paxos、日志复制和节点重启持久恢复，也没有把它作为OceanBase底层共识的实验证据。')
    add('![Paxos终端测试截图](figures/terminal_paxos.png)')
    add('## 12 核心算法测试结果\n\n```text\n'+(OUT/'tests.log').read_text().split('=============================== warnings summary')[0]+'\n```')
    add('算法测试覆盖B+树操作、散列表冲突与扩容、冲突可串行性判别和Paxos协议；各算法配图为Xterm终端实际执行示例与测试程序后的窗口截图，展示输入、输出和测试结果。接口测试为辅助验证，不作为OceanBase性能实验依据。')
    for filename,label in [('evidence_crud.png','CRUD测试输出'),('evidence_concurrency.png','并发测试输出')]:
        add(f'![{label}](figures/{filename})\n\n图片由实际测试日志排版生成，原始记录保存在results/course/。')
    md='\n\n'.join(sections)+'\n';path=REPORT/'COURSE_REPORT.md';path.write_text(md,encoding='utf-8')
    doc=Document();sec=doc.sections[0];sec.header.paragraphs[0].text='数据库前沿技术 · 城市公共自行车租赁管理系统'
    normal=doc.styles['Normal'];normal.font.name='Noto Serif CJK SC';normal.font.size=Pt(10)
    normal.element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Serif CJK SC')
    lines=md.splitlines();i=0
    while i<len(lines):
        line=lines[i]
        if line.startswith('```'):
            buf=[];i+=1
            while i<len(lines) and not lines[i].startswith('```'):buf.append(lines[i]);i+=1
            p=doc.add_paragraph();r=p.add_run('\n'.join(buf));r.font.name='DejaVu Sans Mono';r.font.size=Pt(7)
        elif line.startswith('|') and i+1<len(lines) and re.match(r'^\|[\s:|\-]+$',lines[i+1]):
            rows=[]
            while i<len(lines) and lines[i].startswith('|'):
                if not re.match(r'^\|[\s:|\-]+$',lines[i]): rows.append([c.strip() for c in lines[i].strip('|').split('|')])
                i+=1
            t=doc.add_table(rows=1,cols=len(rows[0]));t.style='Table Grid'
            for j,v in enumerate(rows[0]):t.rows[0].cells[j].text=v
            for row in rows[1:]:
                for cell,v in zip(t.add_row().cells,row):cell.text=v
            continue
        elif line.startswith('!['):
            m=re.match(r'!\[(.*?)\]\((.*?)\)',line)
            if m and (REPORT/m[2]).exists():doc.add_picture(str(REPORT/m[2]),width=Inches(6));doc.add_paragraph(m[1],style='Caption')
        elif line.startswith('#'):doc.add_heading(line.lstrip('# '),level=min(len(line)-len(line.lstrip('#')),3))
        elif line.strip():doc.add_paragraph(line)
        i+=1
    out=REPORT/f"21-{name}-{student}-数据库-小作业-城市公共自行车租赁管理系统.docx";doc.save(out)
    print('Report:',path);print('Word:',out)
if __name__=='__main__':build()

'use client';
import {useCallback, useEffect, useMemo, useState} from 'react';
import {Activity, ArrowDownRight, ArrowLeftRight, ArrowRight, ArrowUpRight, BadgeCheck,
  Bike, CalendarDays, ChartNoAxesCombined, Check, ChevronDown, CircleAlert, Clock3,
  CreditCard, Database, Download, FileClock, Gauge, LayoutDashboard, LoaderCircle,
  LockKeyhole, LogOut, Menu, MoreHorizontal, Plus, RefreshCcw, Search, Settings2,
  ShieldCheck, Smartphone, TerminalSquare, Trash2, Users, Wallet, X} from 'lucide-react';

const API = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000/api';
const cn = (...args) => args.filter(Boolean).join(' ');
const money = (n) => `¥${Number(n || 0).toFixed(2)}`;
const when = (s) => s ? String(s).replace('T', ' ').slice(0, 16) : '—';
const fmt = (n) => new Intl.NumberFormat('zh-CN').format(Number(n || 0));
const textStatus = {active:'正常', blocked:'已挂失', available:'可租借', rented:'租赁中', maintenance:'维护中', renting:'进行中', finished:'已完成', disabled:'已停用', admin:'管理员', customer:'普通用户'};
const statusClass = {active:'green', available:'green', finished:'green', rented:'blue', renting:'blue', blocked:'red', maintenance:'orange', disabled:'gray'};
const Status = ({value}) => <span className={`status status-${statusClass[value] || 'gray'}`}><span className="status-dot"/>{textStatus[value] || value}</span>;
const navigation = [
  {id:'dashboard',name:'数据总览',icon:LayoutDashboard},
  {id:'users',name:'用户管理',icon:Users},
  {id:'cards',name:'射频卡管理',icon:CreditCard},
  {id:'bicycles',name:'自行车管理',icon:Bike},
  {id:'rentals',name:'租赁管理',icon:ArrowLeftRight},
  {id:'recharges',name:'充值记录',icon:Wallet},
  {id:'terminals',name:'充值终端',icon:TerminalSquare},
  {id:'experiments',name:'数据库实验室',icon:Database},
];
const resource = {
  users: {title:'用户管理',subtitle:'管理平台用户与实名认证信息', label:'新增用户',key:'users', fields:[
    {k:'username',label:'用户名',req:true},{k:'full_name',label:'真实姓名',req:true},{k:'phone',label:'手机号',req:true},
    {k:'password',label:'登录密码',req:true,type:'password',createOnly:true}],
    columns:[{key:'id',title:'ID'},{key:'full_name',title:'姓名'},{key:'username',title:'用户名'}, {key:'phone',title:'手机号'},
      {key:'role',title:'角色',render:r=>r.role==='admin'?'管理员':'用户'},{key:'created_at',title:'注册时间',render:r=>when(r.created_at)}]},
  cards: {title:'射频卡管理',subtitle:'实体卡片、余额与使用状态',label:'发行新卡', key:'cards', fields:[
    {k:'card_no',label:'卡片编号',req:true,createOnly:true},{k:'user_id',label:'所属用户',req:true,type:'user',createOnly:true},
    {k:'balance',label:'初始余额（元）',type:'number',createOnly:true},{k:'status',label:'卡片状态',type:'cardStatus',editOnly:true}],
    columns:[{key:'id',title:'ID'},{key:'card_no',title:'射频卡号'}, {key:'user_id',title:'所属用户',render:(r,d)=>d.userNames[r.user_id] || r.user_id},
      {key:'balance',title:'余额',render:r=><strong>{money(r.balance)}</strong>},{key:'status',title:'状态',render:r=><Status value={r.status}/>},
      {key:'created_at',title:'开卡时间',render:r=>when(r.created_at)}]},
  bicycles: {title:'自行车管理',subtitle:'查看车辆可用状态与停放位置',label:'新增自行车',key:'bicycles',fields:[
    {k:'bike_no',label:'车辆编号',req:true,createOnly:true},{k:'model',label:'车辆型号',req:true},
    {k:'location',label:'停放区域',req:true},{k:'status',label:'车辆状态',type:'bikeStatus',editOnly:true}],
    columns:[{key:'id',title:'ID'},{key:'bike_no',title:'车辆编号',render:r=><span className="identifier"><Bike size={17}/>{r.bike_no}</span>},
      {key:'model',title:'车型'}, {key:'location',title:'当前站点'}, {key:'status',title:'状态',render:r=><Status value={r.status}/>},
      {key:'created_at',title:'入库时间',render:r=>when(r.created_at)}]},
  terminals: {title:'充值终端',subtitle:'管理线下充值设备与站点',label:'添加终端',key:'terminals',fields:[
    {k:'terminal_no',label:'终端编号',req:true,createOnly:true},{k:'name',label:'终端名称',req:true},
    {k:'location',label:'所在位置',req:true},{k:'status',label:'终端状态',type:'terminalStatus',editOnly:true}],
    columns:[{key:'id',title:'ID'},{key:'terminal_no',title:'终端编号'}, {key:'name',title:'终端名称'},
      {key:'location',title:'安装位置'},{key:'status',title:'状态',render:r=><Status value={r.status}/>}]}
};

async function request(path,token,options={}) {
  let response;
  try {response = await fetch(`${API}${path}`, { ...options, headers: {'Content-Type':'application/json',...(token?{Authorization:`Bearer ${token}`}:{})}, cache:'no-store'});}
  catch {throw new Error('无法连接后端，请确认 FastAPI 已启动（8000 端口）');}
  let json = await response.json().catch(()=>({}));
  if (!response.ok) throw new Error(typeof json.detail === 'string'? json.detail : `请求失败（${response.status}）`);
  return json;
}

function Toast({message,onClose}) {
  useEffect(()=>{if (!message)return;let t=setTimeout(onClose,3600);return()=>clearTimeout(t)},[message,onClose]);
  if (!message)return null;
  return <div className={cn('toast',message.type==='error'?'toast-error':'toast-good')}>{message.type==='error'?<CircleAlert size={17}/>:<Check size={17}/>}<span>{message.text}</span><button onClick={onClose}><X size={16}/></button></div>;
}

function Login({onLogin}) {
  const [username,setUsername]=useState('admin'), [password,setPassword]=useState('admin123'),[loading,setLoading]=useState(false),[error,setError]=useState('');
  async function submit(e){e.preventDefault();setLoading(true);setError('');try{const data=await request('/auth/login',null,{method:'POST',body:JSON.stringify({username,password})});onLogin(data);}catch(err){setError(err.message);}finally{setLoading(false);}}
  return <main className="login-bg"><div className="login-decor one"/><div className="login-decor two"/>
    <div className="login-card"><div className="brand brand-login"><div className="brand-icon"><Bike size={25}/></div><div>骑行云<span>BIKE CLOUD</span></div></div>
      <div className="login-welcome"><div className="mini-label">OCEANBASE × CAMPUS MOBILITY</div><h1>欢迎回来<span>。</span></h1><p>公共自行车租赁与数据库实验管理平台</p></div>
      <form onSubmit={submit}><label>管理员账号</label><div className="field-with-icon"><Users size={17}/><input value={username} onChange={e=>setUsername(e.target.value)} required placeholder="输入用户名"/></div>
        <label>登录密码</label><div className="field-with-icon"><LockKeyhole size={17}/><input type="password" value={password} onChange={e=>setPassword(e.target.value)} required placeholder="输入密码"/></div>
        {error && <div className="form-error">{error}</div>}
        <button disabled={loading} className="primary login-button">{loading?<LoaderCircle className="spin" size={18}/>:<>进入管理平台 <ArrowRight size={18}/></>}</button>
      </form><div className="demo-tip"><ShieldCheck size={15}/><span>本地演示账号：admin / admin123</span></div></div>
    <div className="login-footer">Bike Cloud · 课程设计演示版 · OceanBase MySQL</div>
  </main>;
}

function Metric({name,value,icon:Icon,extra,tone='mint'}){
  return <div className="metric-card"><div className="metric-head"><span>{name}</span><span className={`metric-icon ${tone}`}><Icon size={19}/></span></div>
    <div className="metric-value">{value}</div><div className="metric-extra">{extra}</div></div>
}

function Dashboard({data,go,database}){
  if (!data) return <Placeholder/>;
  const max=Math.max(...data.trend.map(x=>x.rentals),1);
  return <div className="fade-in">
    <div className="welcome-banner"><div><div className="banner-eyebrow"><span/> 实时管理中心</div><h2>让每一次骑行，更高效。</h2><p>一站式管理车辆、射频卡、租赁订单与数据库性能。</p><button className="banner-link" onClick={()=>go('rentals')}>开始管理租赁 <ArrowRight size={16}/></button></div>
      <div className="banner-symbol"><Bike size={136} strokeWidth={1.1}/></div></div>
    <div className="metrics">
      <Metric name="注册用户" value={fmt(data.users)} icon={Users} extra="累计注册总人数"/>
      <Metric name="车辆总数" value={fmt(data.bikes)} icon={Bike} tone="sky" extra={`${data.available_bikes} 辆当前可租借`}/>
      <Metric name="累计租赁" value={fmt(data.rentals)} icon={ArrowLeftRight} tone="violet" extra={`${data.ongoing} 笔正在进行中`}/>
      <Metric name="累计收入" value={money(data.revenue)} icon={Wallet} tone="peach" extra="已完成订单结算金额"/>
    </div>
    <div className="dashboard-grid"><section className="panel"><div className="panel-title-row"><div><h3>租赁趋势</h3><p>近 7 天每日订单数量</p></div><span className="chip"><Activity size={14}/> 最近 7 天</span></div>
      <div className="chart-wrap"><div className="chart-guides"><span>{max}</span><span>{Math.round(max/2)}</span><span>0</span></div><div className="bars">{data.trend.map((item,i)=><div className="bar-col" key={item.day}><div className="bar-track"><div className={cn('bar-fill',i===6?'bar-active':'')} style={{height:`${Math.max(5,item.rentals/max*100)}%`}} title={`${item.rentals} 次`}/></div><span>{item.day}</span></div>)}</div></div>
    </section><section className="panel overview-panel"><div className="panel-title-row"><div><h3>运营概况</h3><p>平台关键资产状态</p></div><Gauge size={20} color="#768391"/></div>
      <div className="overview-list"><div><span><CreditCard size={17}/> 射频卡已激活</span><b>{data.active_cards} <small>/ {data.cards}</small></b></div><div><span><Bike size={17}/> 可租借车辆</span><b>{data.available_bikes} <small>/ {data.bikes}</small></b></div><div><span><FileClock size={17}/> 租赁中订单</span><b>{data.ongoing}</b></div></div>
      <div className="db-status"><div><span className="pulse-dot"/>数据库连接正常</div><small>{database}</small></div></section></div>
    <section className="panel latest-panel"><div className="panel-title-row"><div><h3>最近租赁订单</h3><p>最新产生的车辆租赁记录</p></div><button className="text-button" onClick={()=>go('rentals')}>查看全部 <ArrowRight size={15}/></button></div>
      <div className="scroll-x"><table className="data-table"><thead><tr><th>订单编号</th><th>射频卡 ID</th><th>自行车 ID</th><th>租借时间</th><th>费用</th><th>状态</th></tr></thead><tbody>{data.recent.map(r=><tr key={r.id}><td><strong>#{r.id.toString().padStart(5,'0')}</strong></td><td>{r.card_id}</td><td>{r.bicycle_id}</td><td>{when(r.rented_at)}</td><td>{money(r.amount)}</td><td><Status value={r.status}/></td></tr>)}</tbody></table></div>
    </section></div>;
}

function Placeholder(){return <div className="loader-screen"><LoaderCircle size={27} className="spin"/><span>正在加载数据…</span></div>}
function Empty({search=false}){return <div className="empty"><Database size={34}/><h4>{search?'没有找到匹配记录':'当前暂无数据'}</h4><p>{search?'试试调整搜索条件':'你可以通过右上角按钮添加数据'}</p></div>}

function ResourcePage({kind,items,all,run,notify,loading}){
  const conf=resource[kind], [search,setSearch]=useState(''),[modal,setModal]=useState(null),[values,setValues]=useState({}),[busy,setBusy]=useState(false);
  const userNames=Object.fromEntries(all.users.map(u=>[u.id,u.full_name]));
  const found=useMemo(()=>items.filter(r=>JSON.stringify(Object.values(r)).toLowerCase().includes(search.toLowerCase())),[items,search]);
  const editable=all.auth?.role==='admin';
  function open(record){setValues(record?{...record}:{});setModal(record||'new');}
  const fields=conf.fields.filter(f=>modal==='new'?!f.editOnly:!f.createOnly);
  async function submit(e){e.preventDefault();setBusy(true);try{
    const path=`/${conf.key}`+(modal==='new'?'':`/${modal.id}`);
    const payload=Object.fromEntries(fields.map(f=>[f.k,f.type==='number'||f.type==='user'?Number(values[f.k]||0):values[f.k]||'']));
    await run(path,{method:modal==='new'?'POST':'PUT',body:JSON.stringify(payload)});
    notify(modal==='new'?'创建成功':'修改成功');setModal(null);
  }catch(e){notify(e.message,'error');}finally{setBusy(false);}}
  async function remove(record){if(!confirm(`确定删除 ${record.bike_no||record.card_no||record.username||record.name}？存在关联记录时将阻止删除。`))return;
    try{await run(`/${conf.key}/${record.id}`,{method:'DELETE'});notify('删除成功');}catch(e){notify(e.message,'error');}}
  return <div className="fade-in"><div className="page-intro"><div><div className="eyebrow">RESOURCE MANAGEMENT</div><h2>{conf.title}</h2><p>{conf.subtitle}</p></div>{editable&&<button className="primary" onClick={()=>open(null)}><Plus size={17}/>{conf.label}</button>}</div>
    <section className="panel resource-panel"><div className="table-controls"><div className="search-field"><Search size={18}/><input placeholder="搜索编号、姓名、状态或关键词…" value={search} onChange={e=>setSearch(e.target.value)}/></div><span className="records-count">共 {found.length} 条记录</span></div>
      <div className="scroll-x"><table className="data-table"><thead><tr>{conf.columns.map(c=><th key={c.key}>{c.title}</th>)}{editable&&<th className="text-right">操作</th>}</tr></thead><tbody>{found.map(row=><tr key={row.id}>{conf.columns.map(c=><td key={c.key}>{c.render?c.render(row,{userNames}):row[c.key]??'—'}</td>)}{editable&&<td className="text-right"><button className="small-action" onClick={()=>open(row)}>编辑</button><button className="small-action danger" onClick={()=>remove(row)}>删除</button></td>}</tr>)}</tbody></table>{!found.length&&<Empty search={!!search}/>}</div>
    </section>
    {modal&&<div className="modal-backdrop" onClick={()=>setModal(null)}><div className="modal" onClick={e=>e.stopPropagation()}><div className="modal-header"><div><h3>{modal==='new'?conf.label:'编辑'+conf.title.slice(0,-2)}</h3><p>请填写以下信息并保存更改</p></div><button className="icon-button" onClick={()=>setModal(null)}><X size={19}/></button></div>
      <form onSubmit={submit} className="modal-form">{fields.map(f=><label key={f.k}>{f.label}{f.req&&<span className="required"> *</span>}
        {f.type==='user'?<select required value={values[f.k]??''} onChange={e=>setValues({...values,[f.k]:e.target.value})}><option value="">选择用户</option>{all.users.map(u=><option key={u.id} value={u.id}>{u.full_name} · {u.username}</option>)}</select>:
        ['cardStatus','bikeStatus','terminalStatus'].includes(f.type)?<select value={values[f.k]||''} onChange={e=>setValues({...values,[f.k]:e.target.value})} required>
          {(f.type==='cardStatus'?['active','blocked']:f.type==='bikeStatus'?['available','maintenance']:['active','disabled']).map(s=><option key={s} value={s}>{textStatus[s]}</option>)}</select>:
        <input type={f.type==='password'?'password':f.type==='number'?'number':'text'} step={f.type==='number'?'0.01':undefined} min={f.type==='number'?0:undefined} required={f.req}
          value={values[f.k]??''} onChange={e=>setValues({...values,[f.k]:e.target.value})} placeholder={`请输入${f.label}`}/>}
      </label>)}<div className="modal-footer"><button type="button" className="secondary" onClick={()=>setModal(null)}>取消</button><button disabled={busy} className="primary">{busy?<LoaderCircle className="spin" size={17}/>:<Check size={16}/>}保存更改</button></div></form>
    </div></div>}</div>;
}

function Rentals({items,all,run,notify}){
  const [card,setCard]=useState(''),[bike,setBike]=useState(''),[busy,setBusy]=useState(false),[search,setSearch]=useState('');
  const cards=all.cards.filter(x=>x.status==='active'&&Number(x.balance)>0),bikes=all.bicycles.filter(x=>x.status==='available');
  const filtered=items.filter(r=>JSON.stringify(r).includes(search));
  async function rent(e){e.preventDefault();setBusy(true);try{await run('/rentals/rent',{method:'POST',body:JSON.stringify({card_id:Number(card),bicycle_id:Number(bike)})});notify('租赁成功，车辆已标记为租赁中');setCard('');setBike('');}catch(e){notify(e.message,'error')}finally{setBusy(false)}}
  async function finish(id){try{const r=await run(`/rentals/${id}/return`,{method:'POST'});notify(`还车成功，已结算 ${money(r.amount)}`);}catch(e){notify(e.message,'error')}}
  return <div className="fade-in"><div className="page-intro"><div><div className="eyebrow">RENTAL OPERATIONS</div><h2>租赁管理</h2><p>通过事务安全地租车、还车、自动计费，保留完整历史记录。</p></div></div>
    <section className="panel operation-panel"><div className="operation-top"><span className="operation-icon"><Bike size={22}/></span><div><h3>发起新的租赁</h3><p>选择有效的射频卡和可借自行车</p></div></div>
      <form className="horizontal-form" onSubmit={rent}><label>射频卡<select required value={card} onChange={e=>setCard(e.target.value)}><option value="">请选择射频卡</option>{cards.map(c=><option key={c.id} value={c.id}>{c.card_no} · 余额 {money(c.balance)}</option>)}</select></label>
        <label>自行车<select required value={bike} onChange={e=>setBike(e.target.value)}><option value="">请选择自行车</option>{bikes.map(b=><option key={b.id} value={b.id}>{b.bike_no} · {b.location}</option>)}</select></label>
        <button disabled={busy} className="primary">{busy?<LoaderCircle size={16} className="spin"/>:<ArrowRight size={16}/>}确认租车</button></form>
    </section><section className="panel resource-panel"><div className="table-controls"><div className="search-field"><Search size={17}/><input placeholder="搜索订单编号或射频卡 ID…" value={search} onChange={e=>setSearch(e.target.value)}/></div><span className="records-count">共 {filtered.length} 笔订单</span></div>
      <div className="scroll-x"><table className="data-table"><thead><tr><th>订单 ID</th><th>射频卡</th><th>自行车</th><th>租借时间</th><th>归还时间</th><th>费用</th><th>状态</th><th>操作</th></tr></thead><tbody>{filtered.map(r=><tr key={r.id}><td><strong>#{r.id.toString().padStart(5,'0')}</strong></td><td>{all.cards.find(c=>c.id===r.card_id)?.card_no||r.card_id}</td><td>{all.bicycles.find(b=>b.id===r.bicycle_id)?.bike_no||r.bicycle_id}</td><td>{when(r.rented_at)}</td><td>{when(r.returned_at)}</td><td>{money(r.amount)}</td><td><Status value={r.status}/></td><td>{r.status==='renting'?<button className="small-action success" onClick={()=>finish(r.id)}>办理还车</button>:<span className="muted">已结算</span>}</td></tr>)}</tbody></table>{!filtered.length&&<Empty/>}</div></section>
    <div className="info-strip"><CircleAlert size={17}/><span>演示计费规则：前 30 分钟免费，之后每开始 30 分钟收费 ¥1。真实业务可在后端 services.py 中修改。</span></div></div>;
}

function Recharges({items,all,run,notify}){
  const [card,setCard]=useState(''),[terminal,setTerminal]=useState(''),[amount,setAmount]=useState('20'),[busy,setBusy]=useState(false);
  async function submit(e){e.preventDefault();setBusy(true);try{await run('/recharges',{method:'POST',body:JSON.stringify({card_id:Number(card),terminal_id:Number(terminal),amount:Number(amount)})});notify(`充值成功：${money(amount)}`);setCard('');}catch(e){notify(e.message,'error')}finally{setBusy(false)}}
  return <div className="fade-in"><div className="page-intro"><div><div className="eyebrow">TRANSACTION CENTER</div><h2>充值记录</h2><p>充值操作自动更新账户余额，并记录完整的资金变动流水。</p></div></div>
    <section className="panel operation-panel"><div className="operation-top"><span className="operation-icon orange"><Wallet size={22}/></span><div><h3>射频卡充值</h3><p>充值成功后余额立即更新</p></div></div><form className="horizontal-form" onSubmit={submit}>
      <label>选择卡片<select value={card} required onChange={e=>setCard(e.target.value)}><option value="">请选择有效卡片</option>{all.cards.filter(c=>c.status==='active').map(c=><option key={c.id} value={c.id}>{c.card_no} · {money(c.balance)}</option>)}</select></label>
      <label>充值终端<select value={terminal} required onChange={e=>setTerminal(e.target.value)}><option value="">请选择终端</option>{all.terminals.filter(t=>t.status==='active').map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label>
      <label>充值金额<input type="number" min="0.01" max="10000" step="0.01" required value={amount} onChange={e=>setAmount(e.target.value)}/></label>
      <button className="primary" disabled={busy}>{busy?<LoaderCircle className="spin" size={16}/>:<Plus size={16}/>}立即充值</button>
    </form></section><section className="panel resource-panel"><div className="panel-title-row pad-title"><div><h3>充值流水</h3><p>保留所有历史充值记录</p></div><span className="chip">{items.length} 条</span></div>
      <div className="scroll-x"><table className="data-table"><thead><tr><th>流水 ID</th><th>射频卡号</th><th>充值终端</th><th>金额</th><th>充值前余额</th><th>充值后余额</th><th>操作时间</th></tr></thead><tbody>{items.map(r=><tr key={r.id}><td>#{r.id.toString().padStart(5,'0')}</td><td>{all.cards.find(c=>c.id===r.card_id)?.card_no||r.card_id}</td><td>{all.terminals.find(t=>t.id===r.terminal_id)?.name||r.terminal_id}</td><td><strong className="positive">+{money(r.amount)}</strong></td><td>{money(r.balance_before)}</td><td>{money(r.balance_after)}</td><td>{when(r.created_at)}</td></tr>)}</tbody></table>{!items.length&&<Empty/>}</div></section></div>;
}

function Experiments({run,notify,stats,database}){
  const [result,setResult]=useState(null),[running,setRunning]=useState(false);
  async function start(){setRunning(true);try{const r=await run('/experiments/index',{method:'POST'});setResult(r);notify('索引实验执行完成');}catch(e){notify(e.message,'error')}finally{setRunning(false)}}
  return <div className="fade-in"><div className="page-intro"><div><div className="eyebrow">DATABASE LABORATORY</div><h2>数据库实验室</h2><p>OceanBase 索引优化、关联查询与一致性实验展示。</p></div></div>
    <div className="lab-hero"><div><span className="lab-kicker"><Database size={14}/> 当前数据库</span><h3>{database}</h3><p>正式性能报告请切换 OceanBase 并生成至少 10 万级关联数据。</p></div><div className="lab-big-number">{fmt(stats?.rentals)}<small>租赁记录</small></div></div>
    <div className="lab-grid"><section className="panel lab-card"><div className="lab-icon mint"><ChartNoAxesCombined size={23}/></div><h3>B+ 树索引查询对比</h3><p>对同一个查询执行强制全表扫描和强制索引查找，各测量 30 次并比较中位耗时。</p><button onClick={start} disabled={running} className="primary">{running?<LoaderCircle size={16} className="spin"/>:<Activity size={16}/>}运行索引实验</button></section>
      <section className="panel lab-card"><div className="lab-icon violet"><ArrowLeftRight size={23}/></div><h3>大规模关联 / 并发测试</h3><p>Python 批量生成大规模数据，脚本对比 JOIN 和多线程事务吞吐率，结果用于课程报告。</p><div className="code-hint">python scripts/run_benchmarks.py</div></section>
      <section className="panel lab-card"><div className="lab-icon orange"><ShieldCheck size={23}/></div><h3>底层算法实现</h3><p>独立实现 B+ 树、冲突可串行性判别和简化 Single-Decree Paxos，并附带单元测试。</p><div className="code-hint">python -m pytest algorithms -q</div></section></div>
    {result&&<section className="panel lab-result"><div className="panel-title-row"><div><h3>索引性能实验结果</h3><p>{result.database} · 租赁表 {fmt(result.records)} 行</p></div><span className="chip"><Check size={14}/> 已完成</span></div>
      <div className="results-cols">{result.results.map((r,i)=><div key={i} className="result-box"><span>{r.label}</span><strong>{r.milliseconds} <small>ms</small></strong><p>匹配记录 {r.count} 条</p><div className="plan-box">{r.plan.join(' · ')}</div></div>)}</div><div className="info-strip"><CircleAlert size={16}/>{result.note}</div></section>}
    <div className="info-strip"><CircleAlert size={17}/><span>注意：在浏览器上完成 CRUD 不等于完成全部作业；还需运行 algorithms/ 和 scripts/，记录实验截图并撰写报告。</span></div></div>;
}

export default function Home() {
  const [token,setToken]=useState(''),[auth,setAuth]=useState(null),[page,setPage]=useState('dashboard'),[loading,setLoading]=useState(false),[data,setData]=useState({users:[],cards:[],bicycles:[],rentals:[],recharges:[],terminals:[],stats:null}),
        [toast,setToast]=useState(null),[collapsed,setCollapsed]=useState(false),[database,setDatabase]=useState('OceanBase / SQLite');
  const notify=useCallback((text,type='success')=>setToast({text,type}),[]);
  const logout=useCallback(()=>{localStorage.removeItem('bike-token');setToken('');setAuth(null);},[]);
  const refresh=useCallback(async(t)=>{
    if(!t) return;
    setLoading(true);
    try{let [users,cards,bicycles,rentals,recharges,terminals,stats,health]=await Promise.all([
      '/users','/cards','/bicycles','/rentals','/recharges','/terminals','/stats','/health'
    ].map(p=>request(p,t)));
      setData({users,cards,bicycles,rentals,recharges,terminals,stats});setDatabase(health.database);
    }catch(e){if(e.message.includes('登录已过期')||e.message.includes('请先登录'))logout();else notify(e.message,'error');}
    finally{setLoading(false)}
  },[logout,notify]);
  useEffect(()=>{const t=localStorage.getItem('bike-token');if(!t)return;request('/auth/me',t).then(user=>{setToken(t);setAuth(user);refresh(t)}).catch(()=>localStorage.removeItem('bike-token'));},[refresh]);
  function login(obj){localStorage.setItem('bike-token',obj.token);setToken(obj.token);setAuth(obj.user);refresh(obj.token);}
  async function run(path,options){const r=await request(path,token,options);await refresh(token);return r;}
  if(!auth)return <Login onLogin={login}/>;
  const current=navigation.find(n=>n.id===page)||navigation[0], PageIcon=current.icon;
  return <div className="app-shell"><aside className={cn('sidebar',collapsed&&'sidebar-collapsed')}>
    <div className="sidebar-brand"><span className="logo"><Bike size={24}/></span>{!collapsed&&<div>骑行云<small>BIKE CLOUD</small></div>}</div>
    <div className="sidebar-nav"><div className="nav-label">{!collapsed?'工作空间':'···'}</div>{navigation.map(n=><button title={n.name} key={n.id} className={cn('nav-item',page===n.id&&'nav-active')} onClick={()=>setPage(n.id)}><n.icon size={19}/>{!collapsed&&<span>{n.name}</span>}{page===n.id&&!collapsed&&<span className="nav-highlight"/>}</button>)}</div>
    <div className="sidebar-bottom"><div className="sidebar-help"><div className="sidebar-help-icon"><Database size={19}/></div>{!collapsed&&<><strong>OceanBase Lab</strong><span>数据库课程设计</span></>}</div><button className="nav-item logout" onClick={logout}><LogOut size={18}/>{!collapsed&&'退出登录'}</button></div>
  </aside><main className="main-area"><header className="topbar"><div className="topbar-left"><button className="icon-button collapse-btn" title="折叠导航" onClick={()=>setCollapsed(!collapsed)}><Menu size={20}/></button><span className="breadcrumb">控制台</span><span className="crumb-sep">/</span><span className="breadcrumb-current">{current.name}</span></div>
    <div className="topbar-right"><span className="topbar-date"><CalendarDays size={16}/>{new Date().toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'})}</span><button title="刷新数据" className="icon-button" disabled={loading} onClick={()=>refresh(token)}><RefreshCcw className={cn(loading&&'spin')} size={18}/></button><span className="topbar-line"/><span className="avatar">{auth.full_name?.slice(-1)||'管'}</span><div className="user-meta"><strong>{auth.full_name}</strong><small>{auth.role==='admin'?'系统管理员':'普通用户'}</small></div></div>
  </header><div className="content-area" key={page}>
    {page==='dashboard'?<Dashboard data={data.stats} go={setPage} database={database}/>:
     resource[page]?<ResourcePage key={page} kind={page} items={data[page]||[]} all={{...data,auth}} run={run} notify={notify} loading={loading}/>:
     page==='rentals'?<Rentals items={data.rentals} all={data} run={run} notify={notify}/>:
     page==='recharges'?<Recharges items={data.recharges} all={data} run={run} notify={notify}/>:
     <Experiments run={run} stats={data.stats} notify={notify} database={database}/>}
    <footer className="app-footer"><span>Bike Cloud © 2026 · OceanBase Database Assignment</span><span><span className="footer-dot"/> API connected · v1.0</span></footer>
  </div></main><Toast message={toast} onClose={()=>setToast(null)}/></div>;
}

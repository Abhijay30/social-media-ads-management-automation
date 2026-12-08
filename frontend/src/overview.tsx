import {ArrowDownRight, ArrowRight, CalendarClock, CalendarDays, CheckCircle2, ChevronLeft, ChevronRight, CircleAlert, Clock3, FileText, WandSparkles} from 'lucide-react';
import {useMemo,useState} from 'react';
import {api, dateInput, errorMessage, platformName, root, statusName, timeLabel, type Post, type Snapshot, type Status} from './data';
import {Creative, Empty, PageTitle, PlatformIcon, PlatformLabel, StatusPill} from './common';

type View = (page:string)=>void;

export function Overview({snap,go,open,plan}:{snap:Snapshot;go:View;open:(post:Post)=>void;plan:()=>void}) {
  const {posts,business,counts,accounts,ai,jobs} = snap;
  const pending = (counts.awaiting_approval ?? 0)+(counts.draft ?? 0);
  const metrics = [
    {title:'Total content',value:Object.values(counts).reduce((a,b)=>a+b,0),Icon:FileText,note:'Across your channels',page:'calendar',tone:'content'},
    {title:'Needs approval',value:pending,Icon:Clock3,note:'Ready for your review',page:'review',tone:'review'},
    {title:'Scheduled',value:counts.scheduled ?? 0,Icon:CalendarClock,note:'In the publishing queue',page:'calendar',tone:'schedule'},
    {title:'Published',value:counts.published ?? 0,Icon:CheckCircle2,note:'Live on your channels',page:'analytics',tone:'published'}
  ];
  const recent = posts.filter(post=>['awaiting_approval','draft','generating'].includes(post.status)).slice(0,3);
  const upcoming = [...posts].filter(post => post.scheduled_at && !['rejected','published','failed'].includes(post.status))
    .sort((a,b)=>a.scheduled_at!.localeCompare(b.scheduled_at!)).slice(0,4);
  const active = jobs.some(job=>job.mode==='plan' && ['queued','running'].includes(job.state));
  return <>
    <PageTitle title="Overview" body="Plan, review, and publish content from one workspace."
      actions={<button className="primary" onClick={plan}><WandSparkles size={17}/> Generate content</button>}/>
    <section className="hero">
      <div className="studio-art" aria-hidden="true"/>
      <div className="hero-copy">{(active||ai.next_run_at)&&<span className="hero-label"><i/>{active?'Generating drafts':'Recurring generation on'}</span>}
      <h2>{business.name}</h2>
      <p>{ai.next_run_at ? <>Next content batch · {timeLabel(ai.next_run_at,business.timezone)}</> : 'Set a cadence to keep fresh content in your approval queue.'}</p>
      <button className="hero-button" onClick={()=>go('calendar')}>Open content calendar <ArrowRight size={16}/></button></div>
    </section>
    <section className="metrics" aria-label="Publishing metrics">{metrics.map(({title,value,Icon,note,page,tone})=>
      <button className="metric" key={title} onClick={()=>go(page)}><span className={'metric-icon '+tone}><Icon size={18}/></span><ArrowDownRight className="metric-arrow" size={15}/>
        <strong>{value}</strong><span className="metric-label">{title}</span><small>{note}</small></button>)}</section>
    {!!counts.failed && <div className="warning"><CircleAlert size={18}/><span>{counts.failed} {counts.failed===1?'post needs':'posts need'} attention.</span><button className="text-button" onClick={()=>go('review')}>Open content queue</button></div>}
    <div className="overview-grid">
      <section className="panel"><div className="panel-head"><div><h2>Approval queue</h2><p>Review the latest drafts.</p></div><button className="text-button" onClick={()=>go('review')}>View queue <ArrowRight size={16}/></button></div>
        {recent.length ? <div className="recent-list">{recent.map(post=><button onClick={()=>open(post)} key={post.id} className="recent-item">
          <Creative post={post} businessId={business.id}/><span className="recent-text"><strong>{post.topic}</strong><span>{platformName[post.platform]} · {post.category}</span></span>
          <StatusPill status={post.status}/></button>)}</div>
          : <Empty title="Your queue is clear" body="Generated drafts will appear here for review." action={<button className="button" onClick={plan}>Generate a plan</button>}/>}
      </section>
      <div className="overview-aside"><section className="panel side-panel"><div className="panel-head"><div><h2>Upcoming</h2><p>{business.timezone}</p></div><CalendarDays size={20}/></div>
        {upcoming.length ? upcoming.map(post=><button className="upcoming" key={post.id} onClick={()=>open(post)}>
          <time><strong>{timeLabel(post.scheduled_at,business.timezone,{day:'numeric'})}</strong><small>{timeLabel(post.scheduled_at,business.timezone,{month:'short'})}</small></time>
          <span><strong>{post.topic}</strong><small>{timeLabel(post.scheduled_at,business.timezone,{hour:'numeric',minute:'2-digit'})} · {statusName[post.status]}</small></span>
          <PlatformIcon platform={post.platform}/></button>) : <p className="side-empty">Your proposed and scheduled posts will appear here.</p>}
      </section>
      <section className="panel accounts-summary"><div><strong>Connected accounts</strong><small>{accounts.filter(account=>account.status==='connected').length} active across your channels</small></div>
        <button className="icon-button" aria-label="Manage social accounts" onClick={()=>go('accounts')}><ArrowRight size={17}/></button></section></div>
    </div>
  </>;
}

export function Review({snap,open,act}:{snap:Snapshot;open:(post:Post)=>void;act:(post:Post,decision:string)=>Promise<void>}) {
  const [tab,setTab] = useState('pending');
  const [channel,setChannel] = useState('any');
  const [busy,setBusy] = useState<number|null>(null);
  const [error,setError] = useState('');
  const tabs = [['pending','Needs review'],['scheduled','Approved & scheduled'],['failed','Failed'],['all','All posts']];
  const states:Record<string,Status[]> = {pending:['awaiting_approval','draft','generating'],scheduled:['approved','scheduled','publishing'],failed:['failed'],all:[]};
  const filtered = snap.posts.filter(p=>(tab==='all' || states[tab].includes(p.status)) && (channel==='any'||p.platform===channel));
  async function makeDecision(post:Post,decision:string) {
    setBusy(post.id);setError('');
    try {await act(post,decision);} catch(e){setError(errorMessage(e));}
    finally {setBusy(null);}
  }
  return <>
    <PageTitle title="Approval queue" body="Review captions, creatives, destinations, and dates before your content goes live."/>
    <div className="filter-bar"><div className="tabs">{tabs.map(([key,label])=><button key={key} className={tab===key?'selected':''} onClick={()=>setTab(key)}>{label}</button>)}</div>
      <select aria-label="Filter by platform" value={channel} onChange={e=>setChannel(e.target.value)}><option value="any">All platforms</option>{Object.entries(platformName).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></div>
    {error && <div className="error" role="alert">{error}</div>}
    {filtered.length ? <div className="review-grid">{filtered.map(post=><article className="panel review-card" key={post.id}>
      <button className="creative-link" aria-label={'Preview '+post.topic} onClick={()=>open(post)}><Creative post={post} businessId={snap.business.id}/></button>
      <div className="review-card-body"><div className="between"><PlatformLabel platform={post.platform}/><StatusPill status={post.status}/></div>
      <h2><button className="title-button" onClick={()=>open(post)}>{post.topic}</button></h2><p>{post.caption}</p>
      {post.error && <p className="error">{post.error}</p>}<small><CalendarClock size={15}/>{timeLabel(post.scheduled_at,snap.business.timezone)}</small>
      <div className="actions">{states.pending.includes(post.status) && post.status!=='generating' ?
        <><button className="primary" disabled={busy!==null} onClick={()=>void makeDecision(post,'approve')}><CheckCircle2 size={16}/> {post.account_id && post.scheduled_at ? 'Approve & schedule' : 'Approve'}</button>
        <button className="button" disabled={busy!==null} onClick={()=>void makeDecision(post,'reject')}>Reject</button></>
        : <button className="button" onClick={()=>open(post)}>Open post</button>}</div></div></article>)}</div>
      : <div className="panel"><Empty title="No posts in this view" body="Change the filter or generate a new content plan."/></div>}
  </>;
}

export function Calendar({snap,open,plan}:{snap:Snapshot;open:(p:Post)=>void;plan:()=>void}) {
  const zone=snap.business.timezone;
  const today = dateInput(new Date().toISOString(),zone).slice(0,10);
  const [cursor,setCursor]=useState(today.slice(0,7));
  const [view,setView]=useState('month');
  const [year,month]=cursor.split('-').map(Number);
  const start = new Date(Date.UTC(year,month-1,1));
  const monthLength = new Date(Date.UTC(year,month,0)).getUTCDate();
  const offset=(start.getUTCDay()+6)%7;
  const cellCount=Math.ceil((offset+monthLength)/7)*7;
  const cells=Array.from({length:cellCount},(_,i)=>new Date(Date.UTC(year,month-1,i-offset+1)).toISOString().slice(0,10));
  const groups=useMemo(()=>{
    const map:Record<string,Post[]>={};
    snap.posts.forEach(post=>{
      const stamp=post.published_at || post.scheduled_at;
      if (!stamp) return;
      const key=dateInput(stamp,zone).slice(0,10);
      (map[key]??=[]).push(post);
    });
    return map;
  },[snap.posts,zone]);
  function step(amount:number) {setCursor(new Date(Date.UTC(year,month-1+amount,1)).toISOString().slice(0,7));}
  return <>
    <PageTitle title="Content calendar" body={`Proposed, scheduled, and published content · ${zone}`}
      actions={<button className="primary" onClick={plan}><WandSparkles size={16}/> Generate content</button>}/>
    <section className="panel calendar"><div className="panel-head"><div className="actions">
      <button className="icon-button" aria-label="Previous month" onClick={()=>step(-1)}><ChevronLeft size={18}/></button>
      <h2>{new Intl.DateTimeFormat('en',{timeZone:'UTC',month:'long',year:'numeric'}).format(start)}</h2>
      <button className="icon-button" aria-label="Next month" onClick={()=>step(1)}><ChevronRight size={18}/></button>
      <button className="button small" onClick={()=>setCursor(today.slice(0,7))}>Today</button></div>
      <div className="tabs compact"><button className={view==='month'?'selected':''} onClick={()=>setView('month')}>Month</button>
        <button className={view==='list'?'selected':''} onClick={()=>setView('list')}>List</button></div></div>
      {view==='month' ? <div className="calendar-scroll"><div className="calendar-grid">{['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map(day=><div className="weekday" key={day}>{day}</div>)}
        {cells.map(key=><div key={key} className={'day '+(key.startsWith(cursor)?'':'muted-day')}>
          <time className={key===today?'today':''} dateTime={key}>{Number(key.slice(-2))}</time>
          {(groups[key]??[]).map(post=><button className={'event '+post.status} key={post.id} onClick={()=>open(post)} title={post.topic}>
            <PlatformIcon platform={post.platform}/><span>{post.topic}</span></button>)}</div>)}</div></div> :
        <div className="calendar-list">{Object.keys(groups).filter(key=>key.startsWith(cursor)).sort().map(key=>
          <section key={key}><h3>{new Intl.DateTimeFormat('en-GB',{timeZone:'UTC',dateStyle:'full'}).format(new Date(key+'T00:00:00Z'))}</h3>
            {groups[key].map(post=><button onClick={()=>open(post)} key={post.id} className="list-item"><PlatformLabel platform={post.platform}/>
              <strong>{post.topic}</strong><StatusPill status={post.status}/></button>)}</section>)}
          {!Object.keys(groups).some(key=>key.startsWith(cursor)) && <Empty title="No calendar entries" body="Generated posts will appear on their proposed publishing dates."/>}</div>}
    </section>
  </>;
}

export function PlanDialog({snap,close,refresh}:{snap:Snapshot;close:()=>void;refresh:()=>Promise<void>}) {
  const [days,setDays]=useState(7),[count,setCount]=useState(5),[busy,setBusy]=useState(false),[error,setError]=useState('');
  return <><h2>Generate a content plan</h2><p>Use your saved business profile to create new topics, captions, and creatives. Every post goes to the approval queue.</p>
    <form className="form-stack" onSubmit={async e=>{e.preventDefault();setError('');setBusy(true);try{
      await api(root(snap.business.id)+'/plan','POST',{days,count});await refresh();close();
    }catch(err){setError(errorMessage(err));}finally{setBusy(false);}}}>
      <div className="form-grid"><label>Days to plan<input type="number" min="1" max="31" value={days} onChange={e=>setDays(+e.target.value)}/></label>
      <label>Number of drafts<input type="number" min="1" max="14" value={count} onChange={e=>setCount(+e.target.value)}/></label></div>
      {error&&<div className="error" role="alert">{error}</div>}<button className="primary" disabled={busy}><WandSparkles size={16}/> {busy?'Queuing…':'Generate drafts'}</button></form></>;
}

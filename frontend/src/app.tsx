import {Bell, CalendarDays, ChartNoAxesCombined, ChevronDown, CircleHelp, ClipboardCheck, LayoutGrid, Lightbulb, Link2, LogOut, Megaphone, Menu, MessagesSquare, Plus, Settings2, Sparkles, Store, X} from 'lucide-react';
import {useCallback,useEffect,useRef,useState,type FormEvent,type ReactNode} from 'react';
import {api,errorMessage,root,timeLabel,type Business,type Post,type Profile,type Snapshot,type User} from './data';
import {APP_NAME,Brand} from './common';
import {Calendar,Overview,PlanDialog,Review} from './overview';
import {Accounts,AI,Analytics,Editor,FormShell,ProfileForm,SettingsPage} from './manage';
import {Ads,Comments,Insights} from './growth';

const nav = [
  {key:'overview',label:'Overview',Icon:LayoutGrid},{key:'calendar',label:'Content calendar',Icon:CalendarDays},
  {key:'review',label:'Approval queue',Icon:ClipboardCheck},{key:'comments',label:'Comments',Icon:MessagesSquare},
  {key:'ads',label:'Ads',Icon:Megaphone},{key:'analytics',label:'Analytics',Icon:ChartNoAxesCombined},{key:'insights',label:'Insights',Icon:Lightbulb},
  {key:'profile',label:'Business profile',Icon:Store},{key:'accounts',label:'Social accounts',Icon:Link2},
  {key:'ai',label:'AI settings',Icon:Sparkles},{key:'settings',label:'Settings',Icon:Settings2}
];

function Auth({complete}:{complete:()=>Promise<void>}) {
  const [register,setRegister]=useState(false),[name,setName]=useState(''),[email,setEmail]=useState(''),[password,setPassword]=useState('');
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  async function submit(e:FormEvent) {
    e.preventDefault();setBusy(true);setError('');
    try{await api('/api/auth/'+(register?'register':'login'),'POST',register?{name,email,password}:{email,password});await complete();}
    catch(err){setError(errorMessage(err));}finally{setBusy(false);}
  }
  return <div className="auth-layout"><section className="auth-feature"><div className="studio-art" aria-hidden="true"/><Brand/>
    <div className="auth-feature-content"><h1>Plan your social content.</h1>
    <p>Turn your business profile into a steady stream of social content. Review every draft before it goes live.</p></div></section>
    <main className="auth-main"><form className="form-stack auth-form" onSubmit={submit}><h2>{register?'Create your account':`Sign in to ${APP_NAME}`}</h2>
      <p>{register?'Set up your workspace for planning and approving social content.':'Open your content workspace.'}</p>
      {register&&<label>Name<input autoComplete="name" required value={name} onChange={e=>setName(e.target.value)}/></label>}
      <label>Email address<input autoComplete="email" type="email" required value={email} onChange={e=>setEmail(e.target.value)}/></label>
      <label>Password<input type="password" autoComplete={register?'new-password':'current-password'} required minLength={register?12:1}
        value={password} onChange={e=>setPassword(e.target.value)}/></label>
      {error&&<div className="error" role="alert">{error}</div>}
      <button className="primary" disabled={busy}>{busy?'Please wait…':register?'Create account':'Sign in'}</button>
      <button className="text-button" type="button" onClick={()=>{setRegister(!register);setError('');}}>{register?'Back to sign in':'Create an account'}</button>
    </form></main></div>;
}

function Modal({children,close,title,wide=false}:{children:ReactNode;close:()=>void;title:string;wide?:boolean}){
  const ref=useRef<HTMLDialogElement>(null);
  useEffect(()=>{const dialog=ref.current;dialog?.showModal();return ()=>dialog?.close();},[]);
  return <dialog className={wide?'dialog wide':'dialog'} ref={ref} aria-label={title} onCancel={e=>{e.preventDefault();close();}}
    onClick={e=>{if(e.target===e.currentTarget)close();}}>
    <div className="dialog-inner"><button className="icon-button dialog-close" aria-label="Close dialog" onClick={close}><X size={20}/></button>{children}</div>
  </dialog>;
}

export function App(){
  const params=new URLSearchParams(location.search);
  const [user,setUser]=useState<User|null>(),[businesses,setBusinesses]=useState<Business[]>([]);
  const [businessId,setBusinessId]=useState(Number(params.get('business')||localStorage.getItem('postroom-business')));
  const [page,setPage]=useState(nav.some(n=>n.key===params.get('view'))?params.get('view')!:'overview');
  const [snap,setSnap]=useState<Snapshot>(),[loadingError,setLoadingError]=useState('');
  const [onboard,setOnboard]=useState(false),[mobile,setMobile]=useState(false),[notification,setNotification]=useState(false);
  const [showPlan,setShowPlan]=useState(false),[showHelp,setShowHelp]=useState(false),[post,setPost]=useState<Post>();
  const [toast,setToast]=useState('');
  const me=useCallback(async()=>{
    const data=await api<{user:User;businesses:Business[]}>('/api/me');
    setUser(data.user);setBusinesses(data.businesses);
    setBusinessId(current=>data.businesses.some(b=>b.id===current)?current:data.businesses[0]?.id??0);
  },[]);
  const refresh=useCallback(async()=>{
    if (!businessId)return;
    const data=await api<Snapshot>(root(businessId));setSnap(data);setLoadingError('');
    setBusinesses(current=>current.map(b=>b.id===data.business.id?data.business:b));
  },[businessId]);
  useEffect(()=>{void me().catch(()=>setUser(null));},[me]);
  useEffect(()=>{
    if(!user||!businessId)return;
    localStorage.setItem('postroom-business',String(businessId));
    let active=true;
    const fetch=()=>{void refresh().catch(e=>{if(active)setLoadingError(errorMessage(e));});};
    fetch();
    const timer=window.setInterval(fetch,4500);
    return()=>{active=false;window.clearInterval(timer);};
  },[user,businessId,refresh]);
  useEffect(()=>{if(!toast)return;const timer=setTimeout(()=>setToast(''),4500);return()=>clearTimeout(timer);},[toast]);
  function go(view:string,id=businessId){
    setPage(view);setMobile(false);setOnboard(false);setPost(undefined);setNotification(false);
    history.replaceState(null,'','/?view='+view+(id?'&business='+id:''));
    window.scrollTo({top:0});
  }
  async function create(profile:Profile,frequency:string,assets:{logo?:File;reference?:File}){
    const b=await api<Business>('/api/businesses?frequency='+encodeURIComponent(frequency),'POST',profile);
    let message='Business created.';
    for (const [kind,file] of Object.entries(assets)) {
      if(!file)continue;
      const form=new FormData();form.set('file',file);
      try{await api(root(b.id)+'/media/'+kind,'POST',form);}
      catch(e){message='Business created. '+errorMessage(e)+' You can retry in Business profile.';}
    }
    await me();setBusinessId(b.id);go('overview',b.id);setToast(message);
  }
  if(user===undefined)return <div className="launch"><Brand/><p>Opening workspace…</p></div>;
  if(!user)return <Auth complete={me}/>;
  const displayed=snap?.business.id===businessId?snap:undefined;
  const unread=displayed?.notifications.filter(n=>!n.read_at).length??0;
  const showOnboarding=onboard||!businesses.length;
  const accountInitials=user.name.split(/\s+/).slice(0,2).map(piece=>piece[0]).join('').toUpperCase();
  return <div className="layout">
    {mobile&&<button className="mobile-scrim" aria-label="Close navigation" onClick={()=>setMobile(false)}/>}
    <aside className={'sidebar '+(mobile?'mobile-open':'')}>
      <button className="brand-button" onClick={()=>go('overview')} aria-label={`${APP_NAME} overview`}><Brand/></button>
      <div className="workspace-select"><span className="workspace-mark"><Store size={17}/></span><label>
        <span>Workspace</span><select aria-label="Switch business" value={showOnboarding?'new':businessId} onChange={e=>{
        if(e.target.value==='new'){setOnboard(true);setMobile(false);}else{const id=Number(e.target.value);setBusinessId(id);go('overview',id);}
      }}>{businesses.map(b=><option key={b.id} value={b.id}>{b.name}</option>)}<option value="new">Add a business</option></select></label><ChevronDown size={15}/></div>
      <nav aria-label="Workspace navigation">
        {nav.map(({key,label,Icon},i)=><div key={key}>{(i===0||i===7)&&<span className="nav-label">{i===0?'WORKSPACE':'MANAGE'}</span>}
        <button className={'nav-link '+(page===key&&!showOnboarding?'active':'')} aria-current={page===key&&!showOnboarding?'page':undefined}
          disabled={!businesses.length} onClick={()=>go(key)}><Icon size={19}/>{label}
          {key==='review'&&!!displayed?.counts.awaiting_approval&&<b>{displayed.counts.awaiting_approval}</b>}
          {key==='comments'&&!!displayed?.badges.comments&&<b>{displayed.badges.comments}</b>}
          {key==='ads'&&!!displayed?.badges.ads&&<b>{displayed.badges.ads}</b>}</button></div>)}
      </nav>
      <div className="sidebar-footer"><button className="nav-link" onClick={()=>setShowHelp(true)}><CircleHelp size={19}/> Workspace help</button>
        <div className="user-card"><span className="avatar">{accountInitials}</span><div><strong>{user.name}</strong><small>{displayed?.business.role??'Member'}</small></div>
        <button className="icon-button" aria-label="Sign out" onClick={async()=>{
          try{await api('/api/auth/logout','POST');setSnap(undefined);setUser(null);setBusinesses([]);setBusinessId(0);}
          catch(e){setToast(errorMessage(e));}
        }}><LogOut size={17}/></button></div></div>
    </aside>
    <div className="main-area">
      <header className="topbar"><div className="breadcrumb"><button className="icon-button mobile-menu" aria-label="Open navigation" onClick={()=>setMobile(true)}><Menu size={22}/></button>
        <div className="mobile-brand"><Brand/></div><span>Workspace</span><b>/</b><strong>{showOnboarding?'New business':nav.find(n=>n.key===page)?.label}</strong></div>
        <div className="top-actions">
          {displayed&&<><button className="icon-button notification-trigger" aria-label="Notifications" aria-expanded={notification}
            onClick={()=>setNotification(!notification)}><Bell size={20}/>{unread>0&&<i/>}</button>
            <button className="button small add-business" onClick={()=>{setOnboard(true);setNotification(false);}}><Plus size={16}/> Add business</button></>}
          {notification&&displayed&&<div className="notification-menu panel"><div className="between"><h2>Notifications</h2>
            <button className="text-button" onClick={async()=>{
              try{await api(root(businessId)+'/notifications/read','POST');await refresh();}catch(e){setToast(errorMessage(e));}
            }}>Mark all read</button></div>
            {displayed.notifications.length?displayed.notifications.map(notice=><div className={'notice '+(notice.read_at?'':'unread')} key={notice.id}>
              <span>{notice.message}</span><small>{timeLabel(notice.created_at,displayed.business.timezone)}</small></div>):<p>No notifications yet.</p>}</div>}
        </div>
      </header>
      <main className="workspace" id="main">
        {showOnboarding?<FormShell><ProfileForm key="onboarding" onSave={create} cancel={businesses.length?()=>setOnboard(false):undefined}/></FormShell>:
        !displayed?<div className="panel padded">{loadingError||'Loading workspace…'}</div>:<>
          {loadingError&&<div className="error">{loadingError}</div>}
          {displayed.jobs.find(job=>job.state==='running'||job.state==='queued')&&<div className="job-banner" role="status"><Sparkles size={17}/> Content generation is in progress. Drafts appear here when ready.</div>}
          {displayed.jobs[0]?.state==='failed'&&<div className="warning">{displayed.jobs[0].error}</div>}
          {page==='overview'&&<Overview snap={displayed} go={go} open={setPost} plan={()=>setShowPlan(true)}/>}
          {page==='calendar'&&<Calendar snap={displayed} open={setPost} plan={()=>setShowPlan(true)}/>}
          {page==='review'&&<Review snap={displayed} open={setPost} act={async(p,decision)=>{
            await api(root(businessId)+'/posts/'+p.id+'/'+decision,'POST',{revision:p.revision});
            await refresh();setToast(decision==='approve'?'Post approved.':'Post rejected.');
          }}/>}
          {page==='profile'&&<FormShell><ProfileForm key={businessId} initial={displayed.profile.details} snapshot={displayed} refresh={refresh}
            onSave={async(profile)=>{await api(root(businessId)+'/profile','PUT',profile);await refresh();}}/></FormShell>}
          {page==='accounts'&&<Accounts key={businessId} snap={displayed} refresh={refresh}/>}
          {page==='ai'&&<FormShell><AI key={businessId} snap={displayed} refresh={refresh}/></FormShell>}
          {page==='settings'&&<FormShell><SettingsPage key={businessId} business={displayed.business} refresh={refresh}/></FormShell>}
          {page==='analytics'&&<Analytics key={businessId} snap={displayed}/>}
          {page==='comments'&&<Comments key={businessId} snap={displayed} refresh={refresh}/>}
          {page==='ads'&&<Ads key={businessId} snap={displayed} refresh={refresh}/>}
          {page==='insights'&&<Insights key={businessId} snap={displayed}/>}
        </>}
      </main>
    </div>
    {displayed&&showPlan&&<Modal title="Generate a content plan" close={()=>setShowPlan(false)}><PlanDialog snap={displayed}
      close={()=>{setShowPlan(false);setToast('Content plan queued.');}} refresh={refresh}/></Modal>}
    {displayed&&post&&<Modal title="Post editor" wide close={()=>setPost(undefined)}><Editor key={post.id} initial={post}
      snap={displayed} close={()=>setPost(undefined)} refresh={refresh}/></Modal>}
    {showHelp&&<Modal title="Workspace help" close={()=>setShowHelp(false)}><h2>Workspace help</h2><ol className="instructions">
      <li>Set up a business profile with your services, audience, and brand voice.</li><li>Generate a plan or set a recurring cadence in AI settings.</li>
      <li>Review drafts in the approval queue. Check the creative, destination and publishing time.</li>
      <li>Connect your accounts and approve each post before it enters the publishing queue.</li>
      <li>Comments are sorted into categories. Praise and simple doubts are answered automatically; the rest wait in Comments.</li>
      <li>Promote approved posts from Ads. Nothing spends money until the owner approves it within the monthly cap.</li>
      <li>Insights shows your best posts and the guidance learned from them, which shapes every new draft.</li></ol></Modal>}
    {toast&&<div className="toast" role="status">{toast}<button className="icon-button" aria-label="Dismiss notification" onClick={()=>setToast('')}><X size={16}/></button></div>}
  </div>;
}

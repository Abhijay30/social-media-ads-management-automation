export const creativeDirections = {
  illustrated:'Educational illustration', split:'Split layout', editorial:'Editorial',
  photographic:'Full-bleed photography', coaching:'Coaching advertisement', technology:'Technology',
  collage:'Collage', corporate:'Corporate', infographic:'Infographic'
} as const;
export type CreativeDirection = keyof typeof creativeDirections;
export const platforms = ['linkedin', 'instagram', 'facebook'] as const;
export type Platform = typeof platforms[number];
export const platformName = { linkedin: 'LinkedIn', instagram: 'Instagram', facebook: 'Facebook' };
export type Status = 'generating' | 'draft' | 'awaiting_approval' | 'approved' | 'scheduled' | 'publishing' | 'published' | 'rejected' | 'failed';
export const statusName: Record<Status,string> = {
  generating: 'Generating', draft: 'Draft', awaiting_approval: 'Awaiting approval', approved: 'Approved',
  scheduled: 'Scheduled', publishing: 'Publishing', published: 'Published', rejected: 'Rejected', failed: 'Failed'
};
export type User = {id:number; name:string; email:string};
export type Business = {id:number; name:string; timezone:string; notifications:boolean; role:'owner'|'editor'};
export type Profile = {
  name:string; description:string; industry:string; website:string; offerings:string; audience:string; location:string;
  contact:string; voice:string; language:string; primary:string; secondary:string; goals:string; verified_claims:string; platforms:Platform[];
};
export const blankProfile: Profile = {
  name:'', description:'', industry:'', website:'', offerings:'', audience:'', location:'', contact:'',
  voice:'Professional and friendly', language:'English', primary:'#a1432c', secondary:'#f6e7db', goals:'', verified_claims:'', platforms:[...platforms]
};
export type Account = {
  id:number; platform:Platform; label:string; external_id:string; is_default:boolean; expires_at:string|null;
  status:'connected'|'expired'
};
export type Post = {
  id:number; platform:Platform; topic:string; category:string; caption:string; hashtags:string[]; status:Status;
  scheduled_at:string|null; created_at:string; published_at:string|null; revision:number; media_ids:number[];
  account_id:number|null; creative:{headline?:string; call_to_action?:string; image_prompt?:string; image_error?:string; supporting_text?:string; direction?:CreativeDirection|'auto'};
  error:string|null; uncertain:boolean; history?:{action:string;actor:string|null;created_at:string}[];
};
export type AISettings = {
  text_engine:'ollama'|'server'|'claude';claude_model:string;ollama_url:string;model:string;server_url:string;server_model:string;
  image_mode:'template'|'comfyui'|'claude';image_url:string;image_model:string;image_family:'sdxl'|'qwen_image'|'z_image';image_text_encoder:string;image_vae:string;
  width:number;height:number;timeout:number;steps:number;temperature:number;image_timeout:number;reference_strength:number;frequency:string;
  custom_days:number[];run_hour:number;batch_size:number;
};
export type Notice = {id:number;kind:string;message:string;created_at:string;read_at:string|null};
export type Snapshot = {
  business:Business; profile:{details:Profile;logo_id:number|null;reference_id:number|null;strategy:{objective?:string;positioning?:string;pillars?:string[]}};
  ai:{settings:AISettings;next_run_at:string|null}; counts:Partial<Record<Status,number>>; accounts:Account[];
  posts:Post[]; notifications:Notice[]; providers:Record<Platform,boolean>;public_media_configured:boolean;
  badges:{comments:number;ads:number}; sandbox:boolean;
  jobs:{id:number;state:string;mode:string;source:string;error:string|null;created_at:string}[];
};

export type GrowthSettings = {
  auto_reply:boolean; auto_reply_categories:('doubt'|'praise')[]; min_confidence:number; max_auto_replies_per_hour:number;
  comment_sync_minutes:number; comment_window_days:number; learning_enabled:boolean; learning_days:number;
  ads_monthly_cap:number; ads_max_daily_budget:number;
};
export type AdProvider = 'meta_ads'|'google_ads';
export const adProviderName: Record<AdProvider,string> = {meta_ads:'Meta Ads', google_ads:'Google Ads'};
export type AdAccount = {id:number; provider:AdProvider; external_id:string; label:string; currency:string; sandbox:boolean;
  status:'connected'|'expired'; details:{pages?:{id:string;name:string}[]; test_account?:boolean}};
export type CampaignStatus = 'generating'|'awaiting_approval'|'approved'|'launching'|'active'|'paused'|'completed'|'rejected'|'failed';
export type Audience = {countries:string[]; age_min:number; age_max:number; locations:string[]; keywords:string[]};
export type AdCopy = {primary_text?:string; headline?:string; description?:string; link?:string; call_to_action?:string;
  headlines?:string[]; descriptions?:string[]; page_id?:string};
export type Campaign = {
  id:number; post_id:number; ad_account_id:number; provider:AdProvider; name:string; objective:'traffic'|'engagement'|'search';
  daily_budget:number|string; total_budget:number|string; currency:string; start_at:string; end_at:string; audience:Audience; copy:AdCopy;
  status:CampaignStatus; revision:number; spend:number|string; metrics:Record<string,number|boolean>; error:string|null; uncertain:boolean;
  topic:string; platform:Platform; media_ids:number[]; account_label:string; sandbox:boolean; launched_at:string|null; synced_at:string|null;
};
export type CommentCategory = 'doubt'|'registration'|'pricing'|'complaint'|'praise'|'spam'|'other';
export const commentCategoryName: Record<CommentCategory,string> = {
  doubt:'Doubts', registration:'Registration', pricing:'Pricing & fees', complaint:'Complaints', praise:'Praise', spam:'Spam', other:'Other'
};
export type CommentStatus = 'new'|'awaiting_approval'|'approved'|'sending'|'replied'|'skipped'|'hidden'|'failed';
export type SocialComment = {
  id:number; post_id:number; platform:Platform; author:string; message:string; commented_at:string; category:CommentCategory|null;
  sentiment:'positive'|'neutral'|'negative'|null; confidence:number|null; summary:string; status:CommentStatus; reply:string;
  auto_replied:boolean; replied_at:string|null; error:string|null; is_test:boolean; topic:string;
};
export type RankedPost = {id:number; platform:Platform; topic:string; category:string; published_at:string; likes:number; comments:number;
  shares:number; positive:number; negative:number; engagement:number; score:number};
export type GuidanceVersion = {id:number; guidance:string; summary:string; insights:{finding:string;evidence:string}[];
  evidence:{top?:{id:number;topic:string;score:number;likes:number;positive:number}[]}; source:'learning'|'manual'|'undo';
  active:boolean; created_at:string; author:string|null};

export function money(value:number|string, currency:string) {
  try { return new Intl.NumberFormat('en-IN',{style:'currency',currency,maximumFractionDigits:2}).format(Number(value)); }
  catch { return Number(value).toFixed(2)+' '+currency; }
}

export function root(id:number) { return '/api/businesses/'+id; }
export function media(id:number, mid:number) { return root(id)+'/media/'+mid; }

export async function api<T>(path:string, method = 'GET', body?:unknown):Promise<T> {
  const multipart = body instanceof FormData;
  const response = await fetch(path,{method,headers:{
    'X-Postroom':'1', ...(body !== undefined && !multipart ? {'Content-Type':'application/json'} : {})
  },body:body === undefined ? undefined : multipart ? body : JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.detail || 'The request could not be completed.');
  return result as T;
}

export function errorMessage(e:unknown) { return e instanceof Error ? e.message : 'Something went wrong.'; }

export function timeLabel(value:string|null, timezone:string, options?:Intl.DateTimeFormatOptions) {
  if (!value) return 'Unscheduled';
  return new Intl.DateTimeFormat('en-GB',{timeZone:timezone,...(options ?? {
    day:'numeric',month:'short',hour:'numeric',minute:'2-digit',hour12:true
  })}).format(new Date(value));
}

function numericParts(value:Date, timezone:string) {
  return Object.fromEntries(new Intl.DateTimeFormat('en-CA',{
    timeZone:timezone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'
  }).formatToParts(value).map(({type,value})=>[type,value]));
}

export function dateInput(value:string|null,timezone:string) {
  if (!value) return '';
  const p = numericParts(new Date(value),timezone);
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}

export function zonedISO(value:string,timezone:string) {
  if (!value) return null;
  const target = Date.parse(value+'Z');
  let utc = target;
  for (let attempt = 0;attempt < 4;attempt++) {
    const local = dateInput(new Date(utc).toISOString(),timezone);
    if (local === value) return new Date(utc).toISOString();
    utc += target - Date.parse(local+'Z');
  }
  throw new Error('That local time is skipped by a timezone change. Choose a different time.');
}

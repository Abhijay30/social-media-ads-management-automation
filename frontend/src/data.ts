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
  ollama_url:string;model:string;image_mode:'template'|'comfyui';image_url:string;image_model:string;
  width:number;height:number;timeout:number;steps:number;temperature:number;image_timeout:number;reference_strength:number;frequency:string;
  custom_days:number[];run_hour:number;batch_size:number;
};
export type Notice = {id:number;kind:string;message:string;created_at:string;read_at:string|null};
export type Snapshot = {
  business:Business; profile:{details:Profile;logo_id:number|null;reference_id:number|null;strategy:{objective?:string;positioning?:string;pillars?:string[]}};
  ai:{settings:AISettings;next_run_at:string|null}; counts:Partial<Record<Status,number>>; accounts:Account[];
  posts:Post[]; notifications:Notice[]; providers:Record<Platform,boolean>;public_media_configured:boolean;
  jobs:{id:number;state:string;mode:string;source:string;error:string|null;created_at:string}[];
};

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

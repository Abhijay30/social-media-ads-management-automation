import type {ReactNode} from 'react';
import {Facebook, Instagram, Linkedin, PanelsTopLeft, Sparkles} from 'lucide-react';
import {media, platformName, statusName, type Platform, type Post, type Status} from './data';

export const APP_NAME = 'TwoByte Ads';

export function Brand() {
  return <span className="brand"><img className="brand-mark" src="/assets/twobyte-mark.svg" alt="" width={52} height={28}/><span>{APP_NAME}</span></span>;
}
export function PlatformIcon({platform}:{platform:Platform}) {
  const Icon = {linkedin:Linkedin,instagram:Instagram,facebook:Facebook}[platform];
  return <span className={'platform-icon '+platform} title={platformName[platform]}><Icon size={15}/></span>;
}
export function PlatformLabel({platform}:{platform:Platform}) {
  return <span className="platform-label"><PlatformIcon platform={platform}/>{platformName[platform]}</span>;
}
export function StatusPill({status}:{status:Status}) {
  return <span className={'pill '+status}><i/>{statusName[status]}</span>;
}
export function PageTitle({title,body,actions}:{title:string;body:string;actions?:ReactNode}) {
  return <div className="page-title"><div><h1>{title}</h1><p>{body}</p></div>{actions && <div className="actions">{actions}</div>}</div>;
}
export function Empty({title,body,action}:{title:string;body:string;action?:ReactNode}) {
  return <div className="empty"><div className="empty-icon"><PanelsTopLeft size={24}/></div><h3>{title}</h3><p>{body}</p>{action}</div>;
}
export function Creative({post,businessId}:{post:Post;businessId:number}) {
  return post.media_ids[0]
    ? <img className="creative" alt={post.creative.headline || post.topic} src={media(businessId,post.media_ids[0])}/>
    : <div className={'creative placeholder '+post.platform}><Sparkles size={22}/><span>{post.topic}</span></div>;
}

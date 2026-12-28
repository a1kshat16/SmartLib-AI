export type Row=Record<string,any>;
export type Profile={id:string;username:string;full_name:string;email:string;university_id:string|null;roles:string[];permissions:string[];is_verified:boolean}
type Tokens={access_token:string;refresh_token:string;user?:Profile}
const BASE=(import.meta.env.VITE_API_BASE||'')+'/api/v1'
const sessionKey='smartlib-session-v2'
let tokens:Tokens|null=null
try {tokens=JSON.parse(sessionStorage.getItem(sessionKey)||'null')} catch {tokens=null}
export function getTokens(){return tokens}
export function setTokens(value:Tokens|null){tokens=value;if(value)sessionStorage.setItem(sessionKey,JSON.stringify(value));else sessionStorage.removeItem(sessionKey)}
let refreshPromise:Promise<boolean>|null=null
async function refresh(){
 if(!tokens?.refresh_token)return false
 if(!refreshPromise)refreshPromise=(async()=>{try{const r=await fetch(BASE+'/auth/refresh',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({refresh_token:tokens?.refresh_token})});if(!r.ok)throw Error();const data=await r.json();setTokens({...data,user:tokens?.user});return true}catch{setTokens(null);return false}finally{refreshPromise=null}})()
 return refreshPromise
}
function explain(data:any,status:number){if(typeof data?.detail==='string')return data.detail;if(Array.isArray(data?.detail))return data.detail.map((e:any)=>(e.loc?.slice(1).join('.')||'Input')+': '+e.msg).join('; ');return 'Request failed ('+status+').'}
export async function request<T=any>(path:string, options:RequestInit={}, authenticated=true, retry=true):Promise<T>{
 const headers=new Headers(options.headers)
 if(options.body && !(options.body instanceof FormData))headers.set('Content-Type','application/json')
 if(authenticated&&tokens)headers.set('Authorization','Bearer '+tokens.access_token)
 let res:Response
 try{res=await fetch(BASE+path,{...options,headers})}catch{throw new Error('Could not reach SmartLib. Start the backend on port 8000.')}
 if(res.status===401&&authenticated&&retry&&await refresh())return request<T>(path,options,authenticated,false)
 if(!res.ok){let data:unknown;try{data=await res.json()}catch{};if(res.status===401&&authenticated){setTokens(null);window.dispatchEvent(new Event('smartlib:unauthorized'))}throw Error(explain(data,res.status))}
 if(res.status===204)return undefined as T
 return (res.headers.get('content-type')?.includes('application/json')?await res.json():await res.blob()) as T
}
export const post=(p:string,b:any={},auth=true)=>request(p,{method:'POST',body:JSON.stringify(b)},auth)
export const patch=(p:string,b:any)=>request(p,{method:'PATCH',body:JSON.stringify(b)})
export const del=(p:string)=>request(p,{method:'DELETE'})
export const query=(p:string,params:Record<string,string|number|boolean|undefined|null>)=>{const q=new URLSearchParams();for(const[k,v]of Object.entries(params))if(v!==undefined&&v!==null&&v!=='')q.set(k,String(v));return p+(q.size?'?'+q:'')}
export function saveFile(blob:Blob,name:string){const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
export function rows(data:any):Row[]{return Array.isArray(data)?data:data?.items||[]}
export const date=(x:any)=>x?new Date(x).toLocaleString('en-IN',{dateStyle:'medium',timeStyle:'short'}):'—'
export const rupee=(n:any)=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR'}).format(Number(n)||0)
export const isStaff=(p:Profile)=>p.roles.some(r=>['super_admin','university_admin','librarian'].includes(r))

export const portalHome=(p:Profile):"/admin"|"/librarian"|"/user"=>p.roles.some(r=>["super_admin","university_admin"].includes(r))?"/admin":p.roles.includes("librarian")?"/librarian":"/user"

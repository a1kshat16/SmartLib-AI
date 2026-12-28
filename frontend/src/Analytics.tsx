import {useState,type FormEvent} from 'react'
import {BarChart3,BookOpen,CalendarDays,Download,RefreshCw,Users,Wallet,Clock,ArrowLeftRight,Bookmark} from 'lucide-react'
import {type Profile,type Row,query,request,saveFile} from './api'
import {Empty,ErrorBox,FormField,Header,Loading,Table,useResource} from './ui'

type Day={date:string;issued:number;returned:number;reservations:number}
type Report={start:string;end:string;timezone:string;generated_at:string;scope:string;activity:Record<string,number>;snapshot:Record<string,number>;daily:Day[];top_borrowed:Row[];top_reserved:Row[];collected:Row[];outstanding:Row[];inventory:Row[]}
const today=()=>new Date().toISOString().slice(0,10)
const daysAgo=(days:number)=>new Date(Date.now()-days*86400000).toISOString().slice(0,10)
const fmt=(row:Row)=>new Intl.NumberFormat('en-IN',{minimumFractionDigits:2,maximumFractionDigits:2}).format(Number(row.amount))+' '+row.currency
const fields=[{key:'title',label:'Book title'},{key:'isbn',label:'ISBN-13'},{key:'count',label:'Count'}]
function Trends({daily}:{daily:Day[]}){
 const width=820,height=240,left=42,bottom=33,top=15,plot=height-top-bottom
 const max=Math.max(1,...daily.flatMap(d=>[d.issued,d.returned,d.reservations]))
 const count=Math.max(1,daily.length)
 const x=(index:number)=>left+(width-left-12)*(index+.5)/count
 const step=(width-left-12)/count
 const metrics=[['issued','Issued','#4166d5'],['returned','Returned','#12a58d'],['reservations','Requests','#ce8a29']] as const
 const dataExists=daily.some(d=>d.issued||d.returned||d.reservations)
 return <>{!dataExists?<Empty title="No circulation during these dates" text="Try a wider reporting period, or issue and return a book to create activity."/>:<><div className="analytics-legend">{metrics.map(([key,label,color])=><span key={key}><i style={{background:color}}/>{label}</span>)}</div><div className="analytics-chart" tabIndex={0} aria-label="Daily circulation chart, scroll for more detail"><svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Grouped bars showing daily issues, returns and reservation requests">
 {Array.from(new Set([0,Math.ceil(max/2),max])).map(n=><g key={n}><line x1={left} x2={width-12} y1={top+plot*(1-n/max)} y2={top+plot*(1-n/max)} stroke="#e2e8f0"/><text x={left-7} y={top+plot*(1-n/max)+4} textAnchor="end" fill="#64748b" fontSize="11">{n}</text></g>)}
 {daily.map((d,i)=><g key={d.date}>{metrics.map(([key,label,color],j)=>{const bar=Math.max(.6,Math.min(12,step*.24));const h=plot*d[key]/max;return <rect key={key} x={x(i)+(j-1)*bar-bar/2} y={top+plot-h} width={bar} height={h} fill={color}><title>{d.date}: {label} {d[key]}</title></rect>})}{(i===0||i===count-1||i%Math.max(1,Math.ceil(count/7))===0)&&<text x={x(i)} y={height-11} textAnchor={i===0?'start':i===count-1?'end':'middle'} fontSize="10" fill="#64748b">{d.date.slice(5)}</text>}</g>)}
 </svg></div></>}
 <details className="analytics-detail"><summary>View daily figures ({daily.length} days)</summary><Table data={daily} columns={[{key:'date',label:'Date (UTC)'},{key:'issued',label:'Issued'},{key:'returned',label:'Returned'},{key:'reservations',label:'Requests'}]}/></details></>
}
export default function Analytics({profile}:{profile:Profile}){
 const [start,setStart]=useState(()=>daysAgo(29)),[end,setEnd]=useState(today),[applied,setApplied]=useState(()=>({start:daysAgo(29),end:today()})),[download,setDownload]=useState(''),[error,setError]=useState('')
 const resource=useResource<Report>(query('/portal/admin-analytics',applied))
 const report=resource.data
 const ready=!!report&&!resource.loading&&!resource.error&&report.start===applied.start&&report.end===applied.end
 function apply(e:FormEvent){e.preventDefault();setError('');if(start>end||end>today()||(Date.parse(end)-Date.parse(start))/86400000>365){setError('Use a past or current range of at most 366 days.');return}setApplied({start,end});if(start===applied.start&&end===applied.end)resource.reload()}
 async function exportFile(format:'xlsx'|'pdf'){if(!ready||!report)return;setDownload(format);setError('');try{const blob=await request<Blob>(query('/portal/admin-analytics/export/'+format,applied));saveFile(blob,`smartlib-report-${report.start}-to-${report.end}.${format}`)}catch(e:any){setError(e.message)}finally{setDownload('')}}
 const metrics=report?[
  ['Books issued',report.activity.issued,BookOpen,'blue'],['Books returned',report.activity.returned,ArrowLeftRight,'teal'],['Reservation requests',report.activity.reservations,Bookmark,'violet'],['Unique borrowers',report.activity.unique_borrowers,Users,'blue'],['Student borrowers',report.activity.student_borrowers,Users,'teal'],['New students',report.activity.new_students,Users,'violet'],
 ] as const:[]
 return <div className="analytics-page"><Header title="Reports & analytics" subtitle="Measure circulation, demand and fine collection."><button className="btn secondary" onClick={resource.reload}><RefreshCw size={16}/> Refresh</button></Header>
 <section className="panel"><form className="analytics-filters" onSubmit={apply}><FormField label="Start date (UTC)"><input type="date" required value={start} max={end||today()} onChange={e=>setStart(e.target.value)}/></FormField><FormField label="End date (UTC)"><input type="date" required value={end} min={start} max={today()} onChange={e=>setEnd(e.target.value)}/></FormField><button className="btn primary"><CalendarDays size={17}/> Apply dates</button></form><div className="analytics-presets">{[7,30,90,365].map(n=><button key={n} className="btn ghost tiny" onClick={()=>{const a=daysAgo(n-1),b=today();setStart(a);setEnd(b);setApplied({start:a,end:b});setError('')}}>Last {n} days</button>)}</div><ErrorBox message={error||resource.error}/>{ready&&report&&<div className="analytics-export"><small>{report.scope} · {report.start} – {report.end} · UTC</small>{profile.permissions.includes('report.export')&&<div><button className="btn secondary" disabled={!!download} onClick={()=>exportFile('xlsx')}><Download size={16}/>{download==='xlsx'?'Preparing…':'Excel'}</button><button className="btn secondary" disabled={!!download} onClick={()=>exportFile('pdf')}><Download size={16}/>{download==='pdf'?'Preparing…':'PDF'}</button></div>}</div>}</section>
 {resource.loading?<Loading/>:ready&&report&&<>
 <h2 className="analytics-heading">Selected period</h2><div className="metrics">{metrics.map(([label,value,Icon,color])=><div className="metric" key={label}><div className={'metric-icon '+color}><Icon/></div><span>{label}</span><strong>{value.toLocaleString('en-IN')}</strong></div>)}</div>
 <section className="panel"><div className="section-head"><div><h2>Daily circulation</h2><p>Issues, completed returns and all reservation requests</p></div><BarChart3/></div><Trends daily={report.daily}/></section>
 <div className="analytics-pair"><section className="panel"><div className="section-head"><h2>Top 10 borrowed titles</h2><BookOpen/></div><Table data={report.top_borrowed} columns={fields}/></section><section className="panel"><div className="section-head"><h2>Top 10 requested titles</h2><Bookmark/></div><Table data={report.top_reserved} columns={fields}/></section></div>
 <div className="analytics-pair"><section className="panel"><div className="section-head"><div><h2>Fine payments received</h2><p>Recorded payments in selected dates</p></div><Wallet/></div><Table data={report.collected} columns={[{key:'currency',label:'Currency'},{key:'amount',label:'Collected',render:fmt},{key:'payments',label:'Payments'}]}/></section><section className="panel"><div className="section-head"><div><h2>Outstanding fines</h2><p>Current balances, not limited by dates</p></div><Wallet/></div><Table data={report.outstanding} columns={[{key:'currency',label:'Currency'},{key:'amount',label:'Unpaid',render:fmt}]}/></section></div>
 <h2 className="analytics-heading">Current snapshot</h2><div className="metrics">{[['Active loans',report.snapshot.active_loans,ArrowLeftRight,'blue'],['Overdue loans',report.snapshot.overdue_loans,Clock,'amber'],['Waiting reservations',report.snapshot.waiting_reservations,Bookmark,'violet'],['Active students',report.snapshot.active_students,Users,'teal']].map(([label,value,Icon,color])=>{const MetricIcon=Icon as typeof Users;return <div className="metric" key={String(label)}><div className={'metric-icon '+color}><MetricIcon/></div><span>{String(label)}</span><strong>{String(value)}</strong></div>})}</div>
 <section className="panel"><div className="section-head"><h2>Inventory status</h2><BookOpen/></div>{report.inventory.length?report.inventory.map(row=><div className="bar-row" key={row.status}><div><span>{row.status.replaceAll('_',' ')}</span><strong>{row.count}</strong></div><div className="bar-track"><span style={{width:(row.count/Math.max(1,report.inventory.reduce((n,r)=>n+r.count,0))*100)+'%',background:'#4166d5'}}/></div></div>):<Empty title="No copies in inventory"/>}</section>
 <p className="muted analytics-note">Student counts use recorded student roles, not physical library visits. Reservations include cancelled and expired requests. Payments are grouped by currency, not converted. Current snapshot values are independent of the selected period.</p>
 </>}</div>
}

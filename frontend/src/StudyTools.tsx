import {useState,type FormEvent} from 'react'
import {Link,useLocation} from 'react-router-dom'
import {BookOpen,Brain,CheckCircle2,ChevronLeft,ChevronRight,ClipboardCheck,Download,Layers,RotateCcw,Sparkles} from 'lucide-react'
import {post,saveFile,type Row} from './api'
import {Badge,Empty,ErrorBox,FormField,Loading} from './ui'

type Mode='quiz'|'flashcards'|'notes'
type Source={number:number;title:string;page:number;excerpt:string}
type StudyItem={source_number?:number|null;question?:string;options?:string[];correct_index?:number;explanation?:string;front?:string;back?:string;text?:string}
type StudyResult={mode:Mode;items:StudyItem[];summary?:string;warning:string;coverage_warning:string;document_title?:string;page?:number;focus:string;language:string;difficulty:string;model:string;sources:Source[]}
type Recommendation={items:Row[];ranked_by:'ai'|'catalogue';warning:string;model:string|null}
const modeLabels:Record<Mode,string>={quiz:'MCQ quiz',flashcards:'Flashcards',notes:'Revision notes'}
const modeIcons={quiz:ClipboardCheck,flashcards:Layers,notes:BookOpen}

function SourceLabel({item,result}:{item:StudyItem;result:StudyResult}){
 const source=result.sources.find(s=>s.number===item.source_number)
 return source?<small className="study-source-label">Source [{source.number}] · Page {source.page}</small>:null
}
function SourceList({sources}:{sources:Source[]}){
 return sources.length?<div className="study-evidence"><h3>Source passages</h3>{sources.map(s=><details key={s.number}><summary>[{s.number}] {s.title} · Page {s.page}</summary><p>{s.excerpt}</p></details>)}</div>:null
}
function Notice({text}:{text?:string}){return text?<p className="study-warning">{text}</p>:null}
function Quiz({result}:{result:StudyResult}){
 const [answers,setAnswers]=useState<Record<number,number>>({}),[graded,setGraded]=useState(false)
 const answered=Object.keys(answers).length
 const score=result.items.filter((item,i)=>answers[i]===item.correct_index).length
 return <div className="study-quiz">
  <div className="study-progress"><strong>{graded?score+' / '+result.items.length+' correct':answered+' / '+result.items.length+' answered'}</strong><div className="bar-track"><span style={{width:(result.items.length?(graded?score:answered)/result.items.length*100:0)+'%',background:'#486cda'}}/></div></div>
  {result.items.map((item,i)=><fieldset key={i} className="quiz-question" disabled={graded}><legend>{i+1}. {item.question}</legend>
   {item.options?.map((option,j)=>{
    const chosen=answers[i]===j,correct=graded&&j===item.correct_index
    return <label key={j} className={'quiz-option '+(correct?'correct':graded&&chosen?'incorrect':chosen?'chosen':'')}>
     <input type="radio" name={'question-'+i} checked={chosen} onChange={()=>setAnswers(prev=>({...prev,[i]:j}))}/><span className="option-letter">{String.fromCharCode(65+j)}</span><span>{option}</span>{correct&&<CheckCircle2 size={17}/>}
    </label>
   })}
   {graded&&<div className="quiz-explanation"><strong>{answers[i]===item.correct_index?'Correct':'Correct answer: '+String.fromCharCode(65+(item.correct_index??0))}</strong><p>{item.explanation}</p><SourceLabel item={item} result={result}/></div>}
  </fieldset>)}
  {result.items.length>0&&<div className="panel-actions">{graded?<button className="btn secondary" onClick={()=>{setAnswers({});setGraded(false)}}><RotateCcw size={16}/> Retake quiz</button>:<button className="btn primary" disabled={answered!==result.items.length} onClick={()=>setGraded(true)}><ClipboardCheck size={17}/> Check answers</button>}</div>}
 </div>
}
function Flashcards({result}:{result:StudyResult}){
 const [index,setIndex]=useState(0),[flipped,setFlipped]=useState(false)
 const card=result.items[index]
 if(!card)return null
 function move(to:number){setIndex(to);setFlipped(false)}
 return <div className="flashcard-workspace">
  <div className="study-progress"><strong>Card {index+1} of {result.items.length}</strong><div className="bar-track"><span style={{width:(index+1)/result.items.length*100+'%',background:'#486cda'}}/></div></div>
  <div className={'study-flashcard '+(flipped?'revealed':'')}><small>{flipped?'ANSWER':'RECALL'}</small><h3>{card.front}</h3>{flipped&&<><div className="flashcard-answer">{card.back}</div><SourceLabel item={card} result={result}/></>}</div>
  <button className="btn primary full" onClick={()=>setFlipped(x=>!x)}>{flipped?'Hide answer':'Reveal answer'}</button>
  <div className="flashcard-nav"><button className="btn secondary" disabled={index===0} onClick={()=>move(index-1)}><ChevronLeft size={18}/> Previous</button><button className="btn secondary" disabled={index===result.items.length-1} onClick={()=>move(index+1)}>Next <ChevronRight size={18}/></button></div>
 </div>
}
function exportResult(result:StudyResult){
 const heading=[modeLabels[result.mode],result.document_title?result.document_title+(result.page?' · Page '+result.page:' · Selected passages'):result.focus,result.language,result.coverage_warning,result.warning].filter(Boolean)
 const items=result.items.map((item,i)=>{
  const cite=item.source_number?' [Source '+item.source_number+']':''
  if(result.mode==='quiz')return (i+1)+'. '+item.question+'\n'+item.options?.map((o,j)=>String.fromCharCode(65+j)+'. '+o).join('\n')+'\nAnswer: '+item.options?.[item.correct_index??0]+'\n'+item.explanation+cite
  if(result.mode==='flashcards')return (i+1)+'. '+item.front+'\n'+item.back+cite
  return (i+1)+'. '+item.text+cite
 })
 const content=[...heading,result.summary||'',...items,'Source passages',...result.sources.map(s=>'['+s.number+'] '+s.title+' · Page '+s.page+'\n'+s.excerpt)].filter(Boolean).join('\n\n')
 saveFile(new Blob([content],{type:'text/plain;charset=utf-8'}),'smartlib-'+result.mode+'.txt')
}

export function StudyTools({documents,initialSource,initialPage,cloudAllowed}:{documents:Row[];initialSource:string;initialPage:string;cloudAllowed:boolean}){
 const [mode,setMode]=useState<Mode>('quiz'),[source,setSource]=useState(initialSource),[page,setPage]=useState(initialPage),[focus,setFocus]=useState(''),[language,setLanguage]=useState('English'),[quantity,setQuantity]=useState('5'),[difficulty,setDifficulty]=useState('intermediate'),[consent,setConsent]=useState(false),[result,setResult]=useState<StudyResult|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('')
 const document=documents.find(d=>d.id===source)
 const clear=()=>{setResult(null);setError('')}
 const submit=async(e:FormEvent)=>{
  e.preventDefault();setBusy(true);clear()
  try{setResult(await post('/learning/study',{mode,document_id:source||null,page:source&&page?Number(page):null,focus:focus.trim(),quantity:Number(quantity),difficulty,language,cloud_consent:consent}))}
  catch(e:any){setError(e.message)}finally{setBusy(false)}
 }
 const Icon=modeIcons[mode]
 return <div className="study-tool-grid"><section className="panel study-config">
  <div className="section-head"><div><h2>Build a study session</h2><p>Choose an activity and your source.</p></div><Brain/></div>
  <form onSubmit={submit}>
   <fieldset disabled={busy} className="study-fields">
    <div className="study-mode-options">{(Object.keys(modeLabels) as Mode[]).map(m=>{const M=modeIcons[m];return <button type="button" key={m} className={'study-mode '+(m===mode?'selected':'')} aria-pressed={m===mode} onClick={()=>{setMode(m);clear()}}><M size={20}/>{modeLabels[m]}</button>})}</div>
    <FormField label="Study source"><select value={source} onChange={e=>{setSource(e.target.value);const d=documents.find(x=>x.id===e.target.value);setPage(d?.pages===1?'1':'');clear()}}><option value="">General topic</option>{documents.map(d=><option key={d.id} value={d.id}>{d.title}</option>)}</select></FormField>
    {source&&<FormField label="Page scope"><select value={page} onChange={e=>{setPage(e.target.value);clear()}}><option value="">Relevant document passages</option>{Array.from({length:document?.pages||Number(page)||0},(_,i)=><option key={i} value={i+1}>Page {i+1}</option>)}</select></FormField>}
    <FormField label={source?'Focus (optional)':'Topic'}><input required={!source} minLength={source?undefined:2} maxLength={250} value={focus} placeholder={source?'e.g. Key definitions':'e.g. Machine learning'} onChange={e=>{setFocus(e.target.value);clear()}}/></FormField>
    <div className="study-settings"><FormField label="Language"><select value={language} onChange={e=>{setLanguage(e.target.value);clear()}}><option>English</option><option>Hindi</option></select></FormField>
    <FormField label="Difficulty"><select value={difficulty} onChange={e=>{setDifficulty(e.target.value);clear()}}><option value="basic">Basic</option><option value="intermediate">Intermediate</option><option value="exam">Exam practice</option></select></FormField>
    <FormField label={mode==='notes'?'Key points':'Number of items'}><select value={quantity} onChange={e=>{setQuantity(e.target.value);clear()}}>{[3,5,8].map(n=><option key={n}>{n}</option>)}</select></FormField></div>
    {cloudAllowed&&<label className="check-field"><input type="checkbox" checked={consent} onChange={e=>{setConsent(e.target.checked);clear()}}/> Allow cloud AI processing for this request.</label>}
    <button className="btn primary full" disabled={busy||(!source&&focus.trim().length<2)}><Sparkles size={17}/>{busy?'Generating…':'Generate '+modeLabels[mode].toLowerCase()}</button>
   </fieldset>
  </form>
  <small className="muted">Document study uses the selected text, not other pages. General topics are uncited AI tutoring.</small>
 </section>
 <section className="panel study-results"><div className="section-head"><div><h2>{result?modeLabels[result.mode]:'Your '+modeLabels[mode].toLowerCase()}</h2>{result&&<p>{result.document_title?result.document_title+(result.page?' · Page '+result.page:' · Selected passages'):result.focus}</p>}</div><Icon/></div>
  <ErrorBox message={error}/>
  {busy?<><Loading/><p className="muted">The local AI model may take a minute to generate practice material.</p></>:result?<>
   <div className="study-result-meta"><Badge value={result.sources.length?'Document grounded':'General topic'}/><span>{result.model} · {result.language}</span></div>
   <Notice text={result.coverage_warning}/><Notice text={result.warning}/>
   {result.mode==='notes'&&<div className="revision-notes"><h3>Summary</h3><p>{result.summary}</p>{result.items.length>0&&<><h3>Key revision points</h3><ol>{result.items.map((item,i)=><li key={i}>{item.text}<SourceLabel item={item} result={result}/></li>)}</ol></>}</div>}
   {result.items.length>0&&(result.mode==='quiz'?<Quiz result={result}/>:result.mode==='flashcards'?<Flashcards result={result}/>:null)}
   {result.items.length===0&&result.mode!=='notes'&&<Empty title="No practice items generated" text="Try another page, fewer items, or a clearer source."/>}
   <SourceList sources={result.sources}/>
   <div className="panel-actions"><button className="btn secondary" onClick={()=>exportResult(result)}><Download size={17}/> Export study material</button></div>
   <small className="muted">AI-generated answers can be inaccurate. Check the source and your course material.</small>
  </>:<Empty title="No study session yet" text="Select a topic or saved page to generate an activity."/>}
 </section></div>
}

export function BookRecommendations({cloudAllowed}:{cloudAllowed:boolean}){
 const [topic,setTopic]=useState(''),[language,setLanguage]=useState('English'),[available,setAvailable]=useState(true),[consent,setConsent]=useState(false),[busy,setBusy]=useState(false),[result,setResult]=useState<Recommendation|null>(null),[error,setError]=useState('')
 const admin=useLocation().pathname.startsWith('/admin')
 async function submit(e:FormEvent){
  e.preventDefault();setBusy(true);setError('');setResult(null)
  try{setResult(await post('/learning/recommendations',{topic:topic.trim(),language,available_only:available,cloud_consent:consent}))}catch(e:any){setError(e.message)}finally{setBusy(false)}
 }
 return <div className="study-tool-grid"><section className="panel study-config"><div className="section-head"><div><h2>Find books for your interests</h2><p>Recommendations from your university catalogue.</p></div><BookOpen/></div><form onSubmit={submit}><fieldset disabled={busy} className="study-fields">
 <FormField label="Subject or interest"><input value={topic} onChange={e=>{setTopic(e.target.value);setResult(null)}} required minLength={2} maxLength={120} placeholder="e.g. Data structures"/></FormField>
 <FormField label="Explanation language"><select value={language} onChange={e=>{setLanguage(e.target.value);setResult(null)}}><option>English</option><option>Hindi</option></select></FormField>
 <label className="check-field"><input type="checkbox" checked={available} onChange={e=>{setAvailable(e.target.checked);setResult(null)}}/> Available copies only</label>
 {cloudAllowed&&<label className="check-field"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/> Allow cloud ranking of the topic and catalogue metadata.</label>}
 <button className="btn primary full" disabled={busy||topic.trim().length<2}><Sparkles size={17}/>{busy?'Finding matches…':'Recommend books'}</button></fieldset></form></section>
 <section className="panel study-results"><div className="section-head"><div><h2>Recommended books</h2>{result&&<p>{result.ranked_by==='ai'?'AI-ranked catalogue matches':'Catalogue search matches'}</p>}</div><BookOpen/></div><ErrorBox message={error}/>{busy?<Loading/>:result?<><Notice text={result.warning}/>{result.items.length?result.items.map(book=><article className="recommendation-row" key={book.id}><div className="recommendation-icon"><BookOpen size={25}/></div><div><h3>{book.title}</h3><small>{book.authors?.join(', ')||book.language}{book.publication_year?' · '+book.publication_year:''}</small><p>{book.reason}</p><div className="recommendation-actions"><Badge value={book.available_copies>0?'available':'unavailable'}/><small>{book.available_copies} available{book.is_reference_only?' · Reference only':''}</small>{!admin&&<Link className="text-link" to={'/user/catalogue?search='+encodeURIComponent(book.isbn13||book.title)}>Find in catalogue <ChevronRight size={15}/></Link>}</div></div></article>):<Empty title="No matching books" text="Try a shorter subject or allow unavailable copies."/>}<small className="muted">Availability may change. AI reasons use catalogue metadata only.</small></>:<Empty title="Start with a subject" text="Only books that actually exist in your university catalogue can be recommended."/>}</section></div>
}

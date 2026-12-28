import {useEffect,useState,type FormEvent} from 'react'
import {Link,Routes,Route,Navigate,useNavigate,useLocation} from 'react-router-dom'
import {ArrowRight,ShieldCheck,GraduationCap,BookOpen,Sparkles,ScanLine,Mail,LockKeyhole,ArrowLeft,Eye,EyeOff} from 'lucide-react'
import {getTokens,setTokens,request,post,portalHome,type Profile} from './api'
import {Logo,ErrorBox,Success,FormField,Loading} from './ui'
import Admin from './Admin'
import Student from './Student'

function Landing(){return <div className="landing">
  <header className="landing-header"><Logo/><div className="landing-links"><a href="#features">Features</a><Link className="btn secondary" to="/register">Create account</Link><Link className="btn primary" to="/login">Sign in <ArrowRight size={16}/></Link></div></header>
  <main className="landing-main">
    <section className="landing-hero"><div><span className="eyebrow"><span className="status-dot"/> DIGITAL UNIVERSITY LIBRARY</span><h1>Your library.<br/><em>Your next discovery.</em></h1><p>Discover books, manage your borrowing and turn a single textbook page into useful study notes with AI.</p><div className="hero-actions"><Link className="btn primary large" to="/login">Sign in <ArrowRight size={19}/></Link><Link className="btn ghost large" to="/register"><GraduationCap size={19}/> Create student account</Link></div><div className="landing-trust"><LockKeyhole size={16}/> One secure sign-in · Email verification</div></div>
    <div className="hero-art" aria-hidden="true"><div className="orbit orbit-a"/><div className="orbit orbit-b"/><div className="floating-card fc-one"><BookOpen/><span>Library catalogue</span><strong>Discover.</strong></div><div className="floating-card fc-two"><ScanLine/><span>Page scanner</span><strong>Capture.</strong></div><div className="book-stack"><div className="book b1">ACADEMIC<br/>RESOURCES</div><div className="book b2">SMART<br/>LEARNING</div><div className="book b3"><Sparkles/>AI<br/>STUDIO</div></div><div className="floating-card fc-three"><Sparkles/><span>Study assistant</span><strong>Understand.</strong></div></div></section>
    <section id="features" className="landing-features"><div><BookOpen/><h3>Explore the catalogue</h3><p>Find available titles and reserve a copy.</p></div><div><Sparkles/><h3>Ask your AI tutor</h3><p>Get answers with document page references.</p></div><div><ScanLine/><h3>Scan a page</h3><p>Generate key points, summaries and questions.</p></div><div><Mail/><h3>Stay informed</h3><p>Receive due dates and reservation alerts.</p></div></section>
  </main><footer className="landing-footer"><Logo/><span>College Library & AI Learning Platform</span></footer>
</div>}

function Login({onLogin}:{onLogin:(p:Profile)=>void}){
 const [identifier,setIdentifier]=useState(''),[password,setPassword]=useState(''),[visible,setVisible]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[challenge,setChallenge]=useState(''),[otp,setOtp]=useState('');const navigate=useNavigate()
 async function submit(e:FormEvent){e.preventDefault();setBusy(true);setError('');try{
   const data=challenge?await post('/auth/login-otp',{challenge_id:challenge,code:otp},false):await post('/auth/login',{identifier,password},false)
   if(data.otp_required){setChallenge(data.challenge_id);setPassword('');setOtp('');return}
   setTokens(data);onLogin(data.user);navigate(portalHome(data.user),{replace:true})
 }catch(e:any){setError(e.message)}finally{setBusy(false)}}
 return <main className="login-page student-login">
  <aside className="login-visual"><Logo light/><div className="login-story"><ShieldCheck size={54}/><h1>One library.<br/>One secure sign-in.</h1><p>Students, librarians and the administrator use the same entry point. Your account opens the right workspace automatically.</p></div><div className="visual-lines"/><small>SMARTLIB AI · DIGITAL LIBRARY</small></aside>
  <div className="login-form-side"><Link className="back-link" to="/"><ArrowLeft size={16}/> Home</Link><div className="login-form"><div className="login-mark">{challenge?<Mail/>:<LockKeyhole/>}</div><h1>{challenge?'Check your email':'Welcome to your library'}</h1><p>{challenge?'Enter your six-digit sign-in code.':'Sign in with your university account.'}</p><ErrorBox message={error}/>
    <form onSubmit={submit}>
     {challenge?<><div className="notice success">Your verification code expires in five minutes. Check your registered email.</div><FormField label="Verification code"><input value={otp} onChange={e=>setOtp(e.target.value.replace(/[^0-9]/g,'').slice(0,6))} inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" required placeholder="000000"/></FormField><button className="btn ghost full" type="button" onClick={()=>{setChallenge('');setOtp('');setError('')}}>Start over / request new code</button></>:
     <><FormField label="Username or email"><input value={identifier} onChange={e=>setIdentifier(e.target.value)} required autoComplete="username" placeholder="Enter username or email"/></FormField><FormField label="Password"><div className="password-field"><input value={password} onChange={e=>setPassword(e.target.value)} required type={visible?'text':'password'} autoComplete="current-password" placeholder="Enter password"/><button type="button" aria-label="Toggle password visibility" onClick={()=>setVisible(v=>!v)}>{visible?<EyeOff size={19}/>:<Eye size={19}/>}</button></div></FormField><Link className="forgot" to="/forgot-password">Forgot password?</Link></>}
     <button className="btn primary full large" disabled={busy}>{busy?'Please wait…':challenge?'Verify and sign in':'Sign in'} <ArrowRight size={18}/></button>
    </form>
    {!challenge&&<div className="switch-login">New to SmartLib? <Link to="/register">Create a student account</Link></div>}
  </div></div>
 </main>
}

function Registration(){
 const [name,setName]=useState(''),[username,setUsername]=useState(''),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[confirm,setConfirm]=useState(''),[message,setMessage]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false)
 async function submit(e:FormEvent){e.preventDefault();setError('');if(password!==confirm){setError('Passwords do not match.');return}setBusy(true);try{const data=await post('/auth/register',{full_name:name,username,email,password},false);setMessage(data.message);setPassword('');setConfirm('')}catch(e:any){setError(e.message)}finally{setBusy(false)}}
 return <main className="login-page student-login">
  <aside className="login-visual"><Logo light/><div className="login-story"><GraduationCap size={54}/><h1>Begin your next chapter.</h1><p>Create your student account to discover academic resources and access the private AI study workspace.</p></div><div className="visual-lines"/><small>SMARTLIB AI · STUDENT REGISTRATION</small></aside>
  <div className="login-form-side register-side"><Link className="back-link" to="/"><ArrowLeft size={16}/> Home</Link><div className="login-form register-form"><div className="login-mark"><GraduationCap/></div><h1>Create your account</h1><p>Register as a student. Confirm your email before signing in.</p><ErrorBox message={error}/><Success message={message}/>{!message&&<form onSubmit={submit}>
   <FormField label="Full name"><input minLength={2} maxLength={200} autoComplete="name" value={name} onChange={e=>setName(e.target.value)} required/></FormField>
   <FormField label="Username"><input minLength={3} maxLength={50} pattern="[a-zA-Z0-9_.-]+" autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)} required/></FormField>
   <FormField label="Email address"><input type="email" maxLength={254} autoComplete="email" value={email} onChange={e=>setEmail(e.target.value)} required/></FormField>
   <FormField label="Password (12+ characters)"><input type="password" minLength={12} maxLength={128} autoComplete="new-password" value={password} onChange={e=>setPassword(e.target.value)} required/></FormField>
   <FormField label="Confirm password"><input type="password" minLength={12} maxLength={128} autoComplete="new-password" value={confirm} onChange={e=>setConfirm(e.target.value)} required/></FormField>
   <button className="btn primary full large" disabled={busy}>{busy?'Sending confirmation…':'Create student account'} <ArrowRight size={18}/></button>
  </form>}{message&&<p className="muted registration-help">Open the confirmation message and complete registration. For local demonstrations, check the Mailpit inbox on the server laptop.</p>}<div className="switch-login">Already have an account? <Link to="/login">Sign in</Link></div></div></div>
 </main>
}

function AccountEmail({mode}:{mode:'forgot'|'reset'|'verify'|'register'}){
 const [identifier,setIdentifier]=useState(''),[password,setPassword]=useState(''),[message,setMessage]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false);const location=useLocation();const token=new URLSearchParams(location.hash.slice(1)).get('token')||''
 const route=mode==='forgot'?'/auth/forgot-password':mode==='reset'?'/auth/reset-password':mode==='register'?'/auth/verify-registration':'/auth/verify-email'
 async function submit(e:FormEvent){e.preventDefault();setBusy(true);setError('');try{const data=await post(route,mode==='forgot'?{identifier}:mode==='reset'?{token,new_password:password}:{token},false);setMessage(data.message);setPassword('')}catch(e:any){setError(e.message)}finally{setBusy(false)}}
 return <main className="account-page"><Logo/><div className="account-card"><Mail size={32}/><h1>{mode==='forgot'?'Reset your password':mode==='reset'?'Choose a new password':mode==='register'?'Confirm your registration':'Verify your email'}</h1><ErrorBox message={error||(!message&&mode!=='forgot'&&!token?'Open the complete email link to continue.':'')}/><Success message={message}/><form onSubmit={submit}>{mode==='forgot'&&<FormField label="Username or email"><input required value={identifier} onChange={e=>setIdentifier(e.target.value)}/></FormField>}{mode==='reset'&&!message&&<FormField label="New password (12+ characters)"><input type="password" required minLength={12} maxLength={128} autoComplete="new-password" value={password} onChange={e=>setPassword(e.target.value)}/></FormField>}{mode==='register'&&!message&&<p>Confirm that you requested this student account. The link is valid for 30 minutes and can be used once.</p>}{!message&&<button className="btn primary full" disabled={busy||mode!=='forgot'&&!token}>{busy?'Please wait…':mode==='forgot'?'Send reset link':mode==='reset'?'Change password':mode==='register'?'Confirm and create account':'Verify email'}</button>}</form><Link to="/login">Back to sign in</Link>{mode==='register'&&!message&&<Link to="/register">Request a new registration link</Link>}</div></main>
}

export default function App(){
 const [profile,setProfile]=useState<Profile|null>(getTokens()?.user||null),[checking,setChecking]=useState(!!getTokens());const navigate=useNavigate()
 useEffect(()=>{let live=true;if(getTokens())request<Profile>('/auth/me').then(p=>{if(live)setProfile(p)}).catch(()=>{if(live){setTokens(null);setProfile(null)}}).finally(()=>{if(live)setChecking(false)});const clear=()=>{setProfile(null);setTokens(null);navigate('/login')};window.addEventListener('smartlib:unauthorized',clear);return()=>{live=false;window.removeEventListener('smartlib:unauthorized',clear)}},[navigate])
 async function logout(){try{if(getTokens())await post('/auth/logout',{refresh_token:getTokens()?.refresh_token})}catch{}setTokens(null);window.location.replace('/login')}
 function portal(path:"/admin"|"/librarian"|"/user"){if(checking)return <Loading/>;if(!profile)return <Navigate to="/login" replace/>;const home=portalHome(profile);if(home!==path)return <Navigate to={home} replace/>;return path==="/user"?<Student profile={profile} logout={logout}/>:<Admin key={path} profile={profile} logout={logout} librarian={path==="/librarian"}/>}
 return <Routes>
  <Route path="/" element={<Landing/>}/>
  <Route path="/login" element={checking?<Loading/>:profile?<Navigate to={portalHome(profile)} replace/>:<Login onLogin={setProfile}/>}/>
  <Route path="/register" element={<Registration/>}/>
  <Route path="/admin/login" element={<Navigate to="/login" replace/>}/>
  <Route path="/librarian/login" element={<Navigate to="/login" replace/>}/>
  <Route path="/user/login" element={<Navigate to="/login" replace/>}/>
  <Route path="/forgot-password" element={<AccountEmail key="forgot" mode="forgot"/>}/>
  <Route path="/reset-password" element={<AccountEmail key="reset" mode="reset"/>}/>
  <Route path="/verify-email" element={<AccountEmail key="verify" mode="verify"/>}/>
  <Route path="/verify-registration" element={<AccountEmail key="register" mode="register"/>}/>
  <Route path="/admin/*" element={portal("/admin")}/>
  <Route path="/librarian/*" element={portal("/librarian")}/>
  <Route path="/user/*" element={portal("/user")}/>
  <Route path="*" element={<Navigate to="/" replace/>}/>
 </Routes>
}

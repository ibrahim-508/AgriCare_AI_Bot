import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useEffect, useRef, useState } from "react";
import { Sprout, MessageCircle, ScanSearch, BookOpen, LogOut, Plus, Send, ImagePlus, Leaf, Menu, Trash2, Globe2, LoaderCircle, ShieldCheck, ChevronDown } from "lucide-react";

const API = import.meta.env.VITE_API_URL || "";
const CROPS = ["Paddy (Rice)","Tomato","Banana","Cotton","Chilli","Groundnut","Onion","Sugarcane","Other crops"];
async function request(path, token, options={}) {
  const res = await fetch(API + path, { ...options, headers:{ ...(options.body instanceof FormData ? {} : {"Content-Type":"application/json"}), ...(token ? {Authorization:`Bearer ${token}`} : {}), ...(options.headers||{}) }});
  const data = await res.json().catch(()=>({detail:"Unexpected server response"}));
  if(!res.ok) throw new Error(data.detail || "Request failed");
  return data;
}
export default function App(){
  const [token,setToken]=useState(localStorage.getItem("agri_token")||"");
  const [user,setUser]=useState(null);
  const [authMode,setAuthMode]=useState("login");
  const [auth,setAuth]=useState({name:"",username:"",password:""});
  const [authError,setAuthError]=useState("");
  const [crop,setCrop]=useState("Paddy (Rice)");
  const [district,setDistrict]=useState("Tamil Nadu");
  const [language,setLanguage]=useState("English");
  const [messages,setMessages]=useState([]);
  const [text,setText]=useState("");
  const [file,setFile]=useState(null);
  const [preview,setPreview]=useState("");
  const [busy,setBusy]=useState(false);
  const [history,setHistory]=useState([]);
  const [conversationId,setConversationId]=useState(null);
  const [mobileOpen,setMobileOpen]=useState(false);
  const [error,setError]=useState("");
  const bottom=useRef(null);
  useEffect(()=>{if(token){request("/api/auth/me",token).then(setUser).catch(()=>logout());}},[]);
  useEffect(()=>{bottom.current?.scrollIntoView({behavior:"smooth"});},[messages,busy]);
  useEffect(()=>{if(token) loadHistory();},[token]);
  function logout(){localStorage.removeItem("agri_token");setToken("");setUser(null);setMessages([]);setHistory([]);}
  async function loadHistory(){try{setHistory(await request("/api/history",token));}catch{}}
  async function submitAuth(e){
  e.preventDefault();
  setAuthError("");

  try {
    const payload = {
      username: auth.username.trim().toLowerCase(),
      password: auth.password,
      ...(authMode === "register" ? {name: auth.name.trim() || "Farmer"} : {})
    };

    const data = await request(
      `/api/auth/${authMode === "login" ? "login" : "register"}`,
      "",
      {
        method: "POST",
        body: JSON.stringify(payload)
      }
    );

    localStorage.setItem("agri_token", data.access_token);
    setToken(data.access_token);
    setUser(data.user);
    setMessages([]);
    setAuth({name:"",username:"",password:""});
  } catch(err) {
    setAuthError(err.message);
  }
}
  function newChat(){setMessages([]);setConversationId(null);setFile(null);setPreview("");setError("");setMobileOpen(false);}
  async function send(){
    if(busy || (!text.trim()&&!file)) return;
    setBusy(true);setError("");
    const userText=text.trim() || `Please inspect this ${crop} crop photo.`;
    setMessages(m=>[...m,{role:"user",content:userText,image:preview}]);setText("");
    try{
      let data;
      if(file){
        const fd=new FormData();fd.append("image",file);fd.append("crop",crop);fd.append("district",district);fd.append("language",language);fd.append("symptoms",userText);if(conversationId)fd.append("conversation_id",conversationId);
        data=await request("/api/diagnose",token,{method:"POST",body:fd});
        setFile(null);setPreview("");
        setMessages(m=>[...m,{role:"assistant",content:data.analysis,sources:data.sources}]);
      }else{
        data=await request("/api/chat",token,{method:"POST",body:JSON.stringify({message:userText,crop,district,language,conversation_id:conversationId})});
        setMessages(m=>[...m,{role:"assistant",content:data.answer,sources:data.sources}]);
      }
      setConversationId(data.conversation_id);loadHistory();
    }catch(err){setError(err.message);setMessages(m=>[...m,{role:"assistant",content:"I couldn't complete that request. Please check your connection and try again."}]);}
    finally{setBusy(false);}
  }
  async function openHistory(id){try{const d=await request(`/api/history/${id}`,token);setConversationId(id);setMessages(d.messages.map(m=>({role:m.role,content:m.content})));setMobileOpen(false);}catch(e){setError(e.message);}}
  async function removeHistory(id){try{await request(`/api/history/${id}`,token,{method:"DELETE"});if(conversationId===id)newChat();loadHistory();}catch(e){setError(e.message);}}
  function pickFile(f){if(!f)return;if(preview)URL.revokeObjectURL(preview);setFile(f);setPreview(URL.createObjectURL(f));}
  if(!token || !user) return <div className="auth-page"><div className="auth-card"><div className="brand-mark"><Sprout size={25}/></div><p className="eyebrow">SMART FARMING COMPANION</p><h1>{authMode==="login"?"Welcome back":"Create your farmer account"}</h1><p className="muted">Crop health guidance, powered by AI and agricultural knowledge.</p>
 
 



 <form onSubmit={submitAuth}>
  {authMode === "register" && (
    <input
      placeholder="Your name"
      value={auth.name}
      onChange={e => setAuth({...auth, name:e.target.value})}
    />
  )}

  <input
    type="text"
    placeholder="Username"
    required
    minLength="3"
    maxLength="30"
    autoComplete="username"
    value={auth.username}
    onChange={e => setAuth({...auth, username:e.target.value})}
  />

  <input
    type="password"
    placeholder="Password (at least 8 characters)"
    required
    minLength="8"
    autoComplete={authMode === "login" ? "current-password" : "new-password"}
    value={auth.password}
    onChange={e => setAuth({...auth, password:e.target.value})}
  />

  {authError && <div className="error">{authError}</div>}

  <button className="primary full">
    {authMode === "login" ? "Sign in" : "Create account"}
  </button>
</form>     




<p className="switch">{authMode==="login"?"New to AgriCare AI?":"Already have an account?"} <button onClick={() => {
  setAuthMode(authMode === "login" ? "register" : "login");
  setAuthError("");
  setAuth({name:"",username:"",password:""});
}}    >       {authMode==="login"?"Create account":"Sign in"}</button></p><p className="tiny">For crop triage and education. Confirm important decisions with your local KVK or agriculture officer.</p></div></div>;
  return <div className="app-shell">
    <aside className={`sidebar ${mobileOpen?"open":""}`}><div className="brand"><div className="brand-mark"><Sprout/></div><div><b>AgriCare <span>AI</span></b><small>Farming companion</small></div></div><button className="new-chat" onClick={newChat}><Plus size={17}/> New conversation</button><div className="side-label">WORKSPACE</div><div className="nav-item active"><MessageCircle size={17}/> AI Farming Chat</div><div className="nav-item" onClick={()=>document.getElementById("photo-input")?.click()}><ScanSearch size={17}/> Crop disease scanner</div><div className="nav-item" onClick={()=>setMessages([{role:"assistant",content:"Agricultural guidance is retrieved from verified documents added by the project administrator. Ask about a crop or disease to search the available sources."}])}><BookOpen size={17}/> Guidelines library</div><div className="side-label history-label">RECENT CHATS</div><div className="history-list">{history.map(h=><div className={`history-row ${conversationId===h.id?"selected":""}`} key={h.id}><button onClick={()=>openHistory(h.id)}>{h.title}</button><button className="delete" title="Delete chat" onClick={()=>removeHistory(h.id)}><Trash2 size={14}/></button></div>)}</div><div className="side-bottom"><div className="user-chip"><div className="avatar">{user.name?.[0]?.toUpperCase()}</div><div className="user-meta"><b>{user.name}</b><small>@{user.username}</small></div><button onClick={logout} title="Sign out"><LogOut size={16}/></button></div><p className="tiny">AgriCare AI · Tamil Nadu</p></div></aside>
    <main className="main"><header className="topbar"><button className="icon-btn mobile-menu" onClick={()=>setMobileOpen(!mobileOpen)}><Menu/></button><div><span className="status-dot"></span><b>AI Farming Assistant</b><small> • Online assistant</small></div><div className="top-right"><span className="secure"><ShieldCheck size={14}/> Private session</span><button className="icon-btn" onClick={newChat} title="New chat"><Plus/></button></div></header>
      <section className="context-bar"><label>Crop<select value={crop} onChange={e=>setCrop(e.target.value)}>{CROPS.map(c=><option key={c}>{c}</option>)}</select></label><label>District / area<input value={district} onChange={e=>setDistrict(e.target.value)} placeholder="e.g. Thanjavur"/></label><label>Language<select value={language} onChange={e=>setLanguage(e.target.value)}><option>English</option><option>Tamil</option></select></label></section>
      <div className="chat-scroll"><div className="chat-inner">
        {messages.length===0?<div className="welcome"><div className="welcome-icon"><Leaf size={30}/></div><p className="eyebrow">YOUR FIELD, WITH MORE INSIGHT</p><h1>How can I help<br/><em>your crops thrive?</em></h1><p className="welcome-copy">Ask a farming question or upload a leaf photo. I'll help you explore possible crop problems and practical next steps.</p><div className="suggestions"><button onClick={()=>setText("What are common signs of leaf blast in paddy?")}> <span>🌾</span><b>Paddy crop symptoms</b><small>Explore common signs and causes</small></button><button onClick={()=>setText("My tomato leaves have yellow spots. What should I check?")}><span>🍅</span><b>Tomato leaf problem</b><small>Understand possible causes</small></button><button onClick={()=>setText("How can I prevent pest problems in chilli?")}><span>🌶️</span><b>Prevent crop pests</b><small>Learn preventive practices</small></button><button onClick={()=>document.getElementById("photo-input")?.click()}><span>📷</span><b>Scan a crop photo</b><small>Upload a clear leaf image</small></button></div><div className="notice"><ShieldCheck size={16}/> AI triage is not a confirmed diagnosis. Recommendations depend on verified local sources.</div></div>:<div className="messages">{messages.map((m,i)=><div className={`message ${m.role}`} key={i}><div className="message-avatar">{m.role==="assistant"?<Sprout size={17}/>:user.name?.[0]?.toUpperCase()}</div><div className="message-body"><div className="message-name">{m.role==="assistant"?"AgriCare AI":"You"}</div>{m.image&&<img className="message-image" src={m.image} alt="Uploaded crop"/>}<div className="message-text">
  <ReactMarkdown remarkPlugins={[remarkGfm]}>
    {m.content}
  </ReactMarkdown>
</div>{m.sources?.length>0&&<div className="sources"><b>Sources used</b>{m.sources.map(s=><span key={s}>{s}</span>)}</div>}</div></div>)}{busy&&<div className="thinking"><LoaderCircle className="spin" size={17}/> Checking crop information…</div>}<div ref={bottom}/></div>}
      </div></div>
      <div className="composer-wrap"><div className="composer">{preview&&<div className="attachment"><img src={preview}/><div><b>Crop photo attached</b><small>{file?.name}</small></div><button onClick={()=>{URL.revokeObjectURL(preview);setPreview("");setFile(null);}}>×</button></div>}<textarea value={text} onChange={e=>setText(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();send();}}} placeholder="Describe your crop issue or ask a farming question…" rows="2"/><div className="composer-actions"><label className="attach-btn"><ImagePlus size={17}/> Add crop photo<input id="photo-input" type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={e=>pickFile(e.target.files?.[0])}/></label><span className="hint">Enter to send · Shift + Enter for new line</span><button className="send-btn" disabled={busy||(!text.trim()&&!file)} onClick={send}><Send size={17}/></button></div></div>{error&&<div className="error composer-error">{error}</div>}<p className="disclaimer">AI can make mistakes. Verify disease identification and all treatment decisions with a qualified local agriculture expert.</p></div>
    </main>
  </div>;
}

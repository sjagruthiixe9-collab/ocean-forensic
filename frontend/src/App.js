import { useEffect, useMemo, useState } from "react";
import axios from "axios";
import { Bell, ChevronRight, Download, Filter, Gauge, Globe, Layers, LogOut, Mail, MapPin, Menu, Play, Radio, Search, Settings, ShieldCheck, Ship, Sparkles, Waves, Wind, X, Zap } from "lucide-react";
import { LineChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import "@/App.css";

const API=`${process.env.REACT_APP_BACKEND_URL}/api`;

const nav=[
  ['dashboard','Global monitoring',Globe],
  ['cases','Investigation cases',ShieldCheck],
  ['detection','Spill detection',Radio],
  ['drift','Drift reconstruction',Waves],
  ['vessels','AIS vessels',Ship],
  ['attribution','Source attribution',Gauge],
  ['timeline','Evidence timeline',Zap],
  ['reports','Investigation reports',Download],
  ['settings','Settings',Settings]
];
const pageNames={dashboard:'Global maritime monitoring',cases:'Investigation cases',detection:'Spill detection',drift:'Drift reconstruction',vessels:'AIS vessels',attribution:'Source attribution',timeline:'Evidence timeline',reports:'Investigation reports',settings:'Settings'};
const chartData=[{t:'00:00',speed:10,dist:14},{t:'02:00',speed:11,dist:11},{t:'04:00',speed:9,dist:8},{t:'06:00',speed:6,dist:5},{t:'08:00',speed:12,dist:3},{t:'10:00',speed:10,dist:2}];

const STATUS_TONE = { "High Risk":"orange", "Under Investigation":"cyan", "Monitoring":"green" };
const AUTH_KEY = 'ocean-forensic-auth';

// ----------------- LOGIN -----------------
function Login({onAuth}){
  const [email,setEmail]=useState('admin@oceanforensic.ai');
  const [password,setPassword]=useState('Ocean@123');
  const [remember,setRemember]=useState(true);
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState('');

  const submit=async(e)=>{
    e.preventDefault(); setError(''); setLoading(true);
    try{
      const r=await axios.post(`${API}/auth/login`,{email,password});
      const payload={...r.data, mode:'authenticated', at: new Date().toISOString()};
      (remember?localStorage:sessionStorage).setItem(AUTH_KEY, JSON.stringify(payload));
      onAuth(payload);
    }catch(err){ setError(err?.response?.data?.detail || 'Login failed. Please try again.'); }
    finally{ setLoading(false); }
  };

  const enterDemo=()=>{
    const payload={token:'demo-guest',user:{email:'guest@demo',name:'Demo Analyst',role:'guest'}, mode:'demo', at: new Date().toISOString()};
    sessionStorage.setItem(AUTH_KEY, JSON.stringify(payload));
    onAuth(payload);
  };

  return <div className="login-shell" data-testid="login-page">
    <div className="login-bg">
      <div className="login-grid"/>
      <div className="login-globe"><Globe size={480} strokeWidth={.4}/></div>
      <div className="login-scanline"/>
    </div>
    <div className="login-content">
      <div className="login-brand"><div className="brand-mark"><Waves size={22}/></div>
        <div><b>OCEAN FORENSIC</b><strong>Satellite & AIS Intelligence for Oil Spill Source Attribution</strong></div>
      </div>
      <div className="login-card">
        <div className="eyebrow"><span/> MARITIME INTELLIGENCE COMMAND</div>
        <h1>Sign in to Ocean Forensic</h1>
        <p className="login-tag">Trace the spill. Reconstruct the drift. Identify the source.</p>
        <form onSubmit={submit}>
          <label>Email
            <div className="login-input"><Mail size={15}/><input data-testid="login-email" type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="analyst@oceanforensic.ai" required/></div>
          </label>
          <label>Password
            <div className="login-input"><ShieldCheck size={15}/><input data-testid="login-password" type="password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="••••••••" required/></div>
          </label>
          <div className="login-row">
            <label className="check"><input type="checkbox" data-testid="login-remember" checked={remember} onChange={e=>setRemember(e.target.checked)}/> Remember me</label>
            <button type="button" className="link-btn" data-testid="forgot-password">Forgot password?</button>
          </div>
          {error&&<div className="login-error" data-testid="login-error">{error}</div>}
          <button className="primary-btn wide" type="submit" data-testid="login-submit" disabled={loading}>
            <ShieldCheck size={14}/> {loading?'SIGNING IN…':'SIGN IN'}
          </button>
        </form>
        <div className="login-divider"><span/>OR<span/></div>
        <button className="outline-btn wide" onClick={enterDemo} data-testid="enter-demo-mode"><Play size={14}/> ENTER DEMO MODE</button>
        <div className="login-foot">Don't have an account? <button className="link-btn" data-testid="request-access">Request Access</button></div>
        <div className="login-creds"><b>Demo credentials</b><small>admin@oceanforensic.ai · Ocean@123</small></div>
      </div>
      <div className="login-copy">Prototype for Smart India Hackathon · SIH26143 · Synthetic / Demo Data</div>
    </div>
  </div>;
}

// ----------------- WORLD MAP SVG (Global view) -----------------
// Projects lat/lng into 1000x500 viewBox (equirectangular)
const project=(lat,lon)=>({x:((lon+180)/360)*1000, y:((90-lat)/180)*500});

function WorldMap({spills, selected, onSelect}){
  const [layers,setLayers]=useState({spills:true,vessels:true,zones:true});
  return <div className="world-map" data-testid="world-map">
    <svg viewBox="0 0 1000 500" preserveAspectRatio="xMidYMid meet" className="world-svg">
      <defs>
        <pattern id="wg" width="50" height="50" patternUnits="userSpaceOnUse"><path d="M50 0 L0 0 0 50" fill="none" stroke="#122a3f" strokeWidth=".5"/></pattern>
        <radialGradient id="pulse" cx="50%" cy="50%" r="50%"><stop offset="0%" stopColor="#ff9f0a" stopOpacity=".9"/><stop offset="100%" stopColor="#ff5b4d" stopOpacity="0"/></radialGradient>
      </defs>
      <rect width="1000" height="500" fill="url(#wg)"/>
      {/* Continent silhouettes — highly simplified polygons */}
      <g fill="#0e2438" stroke="#22496a" strokeWidth=".6" opacity=".92">
        {/* North America */}
        <path d="M110,110 L200,80 L280,90 L330,150 L340,220 L280,260 L220,240 L180,200 L140,180 Z"/>
        {/* South America */}
        <path d="M280,290 L320,270 L340,320 L330,400 L300,440 L280,430 L270,370 Z"/>
        {/* Europe */}
        <path d="M470,100 L540,90 L560,140 L520,170 L470,150 Z"/>
        {/* Africa */}
        <path d="M490,190 L570,180 L590,240 L570,320 L540,380 L510,360 L490,300 Z"/>
        {/* Asia */}
        <path d="M560,90 L720,80 L820,110 L850,180 L780,220 L700,210 L620,190 L580,150 Z"/>
        {/* South Asia / India */}
        <path d="M660,210 L720,210 L710,270 L680,270 Z"/>
        {/* SE Asia / Indonesia */}
        <path d="M770,240 L850,230 L860,270 L800,280 Z"/>
        {/* Australia */}
        <path d="M830,320 L900,310 L920,360 L860,380 L820,360 Z"/>
        {/* Antarctica */}
        <path d="M100,470 L900,470 L900,495 L100,495 Z"/>
      </g>
      {/* Ocean labels */}
      <g fill="#3d6b85" fontSize="9" fontFamily="JetBrains Mono">
        <text x="240" y="200">PACIFIC OCEAN</text>
        <text x="400" y="270">ATLANTIC OCEAN</text>
        <text x="650" y="320">INDIAN OCEAN</text>
        <text x="500" y="90">ARCTIC</text>
        <text x="500" y="470">SOUTHERN OCEAN</text>
      </g>
      {/* Spill markers */}
      {spills && spills.map(s=>{
        const {x,y}=project(s.latitude, s.longitude);
        const tone = STATUS_TONE[s.status] || "cyan";
        const active = selected===s.id;
        return <g key={s.id} className="spill-marker" onClick={()=>onSelect(s)} data-testid={`world-spill-${s.id}`} style={{cursor:'pointer'}}>
          {active && <circle cx={x} cy={y} r="22" fill="url(#pulse)"/>}
          <circle cx={x} cy={y} r={active?"9":"6"} fill={tone==='orange'?"#ff5b4d":tone==='cyan'?"#00e5ff":"#3bd67a"} stroke="#031119" strokeWidth="1.5"/>
          <text x={x+10} y={y+3} fill="#c9d9e8" fontSize="9" fontFamily="JetBrains Mono">{s.id}</text>
        </g>;
      })}
    </svg>
    <div className="world-toolbar">
      <button onClick={()=>setLayers(x=>({...x,spills:!x.spills}))} data-testid="world-layer-spills"><Radio size={13}/> Spills</button>
      <button onClick={()=>setLayers(x=>({...x,vessels:!x.vessels}))} data-testid="world-layer-vessels"><Ship size={13}/> Vessels</button>
      <button onClick={()=>setLayers(x=>({...x,zones:!x.zones}))} data-testid="world-layer-zones"><Layers size={13}/> Source zones</button>
    </div>
    <div className="world-legend">
      <span><i style={{background:'#ff5b4d'}}/> HIGH RISK</span>
      <span><i style={{background:'#00e5ff'}}/> UNDER INVESTIGATION</span>
      <span><i style={{background:'#3bd67a'}}/> MONITORING</span>
    </div>
  </div>;
}

// ----------------- REGION MAP (existing detailed panel) -----------------
function MapPanel({vessels, spill, region, compact=false, animateDrift=false}){
  const [layers,setLayers] = useState({
    slick:true,
    source:true,
    tracks:true,
    wind:true
  });

  const [drifting, setDrifting] = useState(false);
  const [driftStep, setDriftStep] = useState(0);

  const label = spill?.region_name || region?.name || 'Ocean sector';

  const coord = spill
    ? `${spill.latitude.toFixed(2)}°N / ${spill.longitude.toFixed(2)}°E`
    : (
        region
          ? `${region.center[0]}°N / ${region.center[1]}°E`
          : '—'
      );

  /*
   * BACKWARD RECONSTRUCTION
   *
   * Start = observed oil slick
   * End   = probable source zone
   *
   * Oil moves:
   * NOW → T−3H → T−6H → T−9H → T−12H
   *
   * The direction is toward the green source zone.
   */
  const driftPositions = [
  { left:'33%', top:'72%', time:'SOURCE VESSEL' },
  { left:'37%', top:'68%', time:'T−9H' },
  { left:'41%', top:'64%', time:'T−6H' },
  { left:'45%', top:'60%', time:'T−3H' },
  { left:'50%', top:'55%', time:'OIL SLICK' }
];

  useEffect(() => {
    if (!animateDrift || !drifting) return;

    const timer = setInterval(() => {
      setDriftStep(prev => {
        if (prev >= driftPositions.length - 1) {
          setDrifting(false);
          return prev;
        }

        return prev + 1;
      });
    }, 1000);

    return () => clearInterval(timer);
  }, [drifting, animateDrift]);

  const startDrift = () => {
    setDriftStep(0);
    setDrifting(true);
  };

  const resetDrift = () => {
    setDrifting(false);
    setDriftStep(0);
  };

  const currentPosition = driftPositions[driftStep];

  return (
    <section
      className={`map-panel ${compact ? 'map-compact' : ''}`}
      data-testid="investigation-map"
    >

      <div className="map-grid"/>

      {/* MAP LABEL */}
      <div className="map-ocean-label">
        {label.toUpperCase()}
        <span>{coord}</span>
      </div>

      {/* VESSEL TRACKS */}
      {layers.tracks &&
        vessels &&
        vessels.slice(0,5).map((v,i) => (
          <div
            key={v.id}
            className="track"
            style={{
              left:`${22+i*8}%`,
              top:`${40+i*2}%`,
              transform:`rotate(${i*9-15}deg)`
            }}
          />
        ))
      }

      {/* WIND + CURRENT */}
      {layers.wind && (
        <>
          <div className="vector wind-v one">↗</div>
          <div className="vector wind-v two">↗</div>
          <div className="vector current-v">➜</div>

          <div className="wind-legend">
            <Wind size={13}/>
            WIND {spill?.environment?.wind_speed || 18} KM/H{' '}
            {spill?.environment?.wind_direction || 'NE'}
            <br/>
            <Waves size={13}/>
            CURRENT {spill?.environment?.current_speed || 1.2} KT{' '}
            {spill?.environment?.current_direction || 'E'}
          </div>
        </>
      )}

      {/* OIL SLICK */}
      {layers.slick && (
        <div
          className="slick"
          data-testid="spill-polygon"
        >
          <span>
            SLICK · {spill?.area || 18.6} KM²
          </span>
        </div>
      )}

      {/* PROBABLE SOURCE ZONE */}
      {layers.source && (
        <div
          className="source-zone"
          data-testid="source-zone-viz"
        >
          <i/>
          <i className="medium-ring"/>

          <span>
            PROBABLE SOURCE ZONE
            <br/>
            <b>
              {spill?.source_zone?.confidence
                ? `${spill.source_zone.confidence}% confidence`
                : 'Historical record'}
            </b>
            <small>high · medium probability</small>
          </span>
        </div>
      )}

      {/* ========================================
          OIL DRIFT RECONSTRUCTION
          ======================================== */}

      {animateDrift && (
        <>
          {/* Path from oil slick → source */}
          <div
            className="drift-trail"
            style={{
              left:'53%',
              top:'45%',
              width:`${17 + driftStep * 4.25}%`
            }}
          >
            <div className="trail-line"/>
          </div>

          {/* Moving oil marker */}
          <div
            className="drift-marker"
            style={{
              left:currentPosition.left,
              top:currentPosition.top
            }}
          >
            <div className="drift-pulse"/>
            <div className="drift-core"/>

            <span>
              {currentPosition.time}
            </span>
          </div>
        </>
      )}

      {/* VESSELS — THESE DO NOT MOVE */}
      {vessels &&
        vessels.slice(0,7).map((v,i) => (
          <div
            key={v.id}
            className={`vessel-dot ${i===0 ? 'priority' : ''}`}
            style={{
              left:`${28+(i*9)%57}%`,
              top:`${58-(i*5)%34}%`
            }}
            title={v.name}
          >
            <Ship size={13}/>
          </div>
        ))
      }

      {/* MAP CONTROLS */}
      <div className="map-toolbar">

        <button
          data-testid="map-layer-button"
          onClick={() =>
            setLayers(x => ({
              ...x,
              tracks:!x.tracks
            }))
          }
        >
          <Layers size={14}/>
          Tracks
        </button>

        <button
          data-testid="map-source-toggle"
          onClick={() =>
            setLayers(x => ({
              ...x,
              source:!x.source
            }))
          }
        >
          <MapPin size={14}/>
          Source zone
        </button>

        <button
          data-testid="map-wind-toggle"
          onClick={() =>
            setLayers(x => ({
              ...x,
              wind:!x.wind
            }))
          }
        >
          <Wind size={14}/>
          Wind
        </button>

        {/* DRIFT CONTROLS */}
        {animateDrift && (
          <>
            <button
              className="drift-play-btn"
              onClick={
                drifting
                  ? () => setDrifting(false)
                  : startDrift
              }
            >
              {drifting ? '❚❚ PAUSE' : '▶ PLAY DRIFT'}
            </button>

            <button
              className="drift-reset-btn"
              onClick={resetDrift}
            >
              ↻ RESET
            </button>
          </>
        )}

      </div>

      <div className="map-scale">
        0 ───── 10 ───── 20 NM
      </div>

      {/* DRIFT STATUS */}
      {animateDrift && (
        <div className="drift-status">
          <span>SOURCE TO SLICK</span>
          <b>{currentPosition.time}</b>
        </div>
      )}

    </section>
  );
}

function Stat({label,value,detail,tone='cyan',test}){return <div className="stat" data-testid={test}><div className="stat-label">{label}</div><strong className={tone}>{value}</strong><small>{detail}</small></div>}
function Badge({children,tone='cyan',testid}){return <span className={`badge ${tone}`} data-testid={testid}>{children}</span>}

// ----------------- MAIN APP -----------------
export default function App(){
  const [auth,setAuth]=useState(()=>{
    try{ return JSON.parse(localStorage.getItem(AUTH_KEY)||sessionStorage.getItem(AUTH_KEY)||'null'); }catch{ return null; }
  });
  if(!auth) return <Login onAuth={setAuth}/>;
  return <Workspace auth={auth} onLogout={()=>{localStorage.removeItem(AUTH_KEY);sessionStorage.removeItem(AUTH_KEY);setAuth(null);}}/>;
}

function Workspace({auth, onLogout}){
  const [page,setPage]=useState('dashboard');
  const [regionId,setRegionId]=useState('global');
  const [regions,setRegions]=useState([]);
  const [allSpills,setAllSpills]=useState([]);
  const [allVessels,setAllVessels]=useState([]);
  const [stats,setStats]=useState({});
  const [spillId,setSpillId]=useState('OF-2026-001');
  const [data,setData]=useState(null);
  const [selected,setSelected]=useState(null);
  const [loading,setLoading]=useState(false);
  const [toast,setToast]=useState('');
  const [notes,setNotes]=useState([]);
  const [filters,setFilters]=useState({status:'',type:''});
  const [showFilters,setShowFilters]=useState(false);
  const [now,setNow]=useState(new Date());

  useEffect(()=>{ const t=setInterval(()=>setNow(new Date()),1000); return ()=>clearInterval(t); },[]);

  // Load global lists on mount
  useEffect(()=>{
    (async()=>{
      try{
        const [r,s,v]=await Promise.all([axios.get(`${API}/regions`),axios.get(`${API}/spills`),axios.get(`${API}/vessels`)]);
        setRegions(r.data); setAllSpills(s.data); setAllVessels(v.data);
      }catch(e){ setToast('Unable to load global registry'); }
    })();
  },[]);

  // Load statistics when region changes
  useEffect(()=>{ axios.get(`${API}/statistics`,{params:{region:regionId}}).then(r=>setStats(r.data)).catch(()=>{}); },[regionId, allSpills.length]);

  // Load investigation when spillId changes
  const loadInvestigation=async(id, notify=true)=>{
    setLoading(true); setSpillId(id);
    try{
      const r=await axios.get(`${API}/investigation/${id}`);
      setData(r.data); setNotes(r.data.notes||[]);
      if(notify){ setToast(`Investigation ${id} · ${r.data.spill.region_name} loaded`); setTimeout(()=>setToast(''),3000);}
    }catch(e){ setToast(`Unable to load ${id}`); }
    finally{ setLoading(false); }
  };
  useEffect(()=>{ loadInvestigation('OF-2026-001', false); },[]);

  const loadDemo=async()=>{ await loadInvestigation('OF-2026-001'); setRegionId('bay_of_bengal'); setPage('dashboard'); };

  // Filter spills/vessels by region + filters
  const filteredSpills = useMemo(()=>{
    let list = regionId==='global' ? allSpills : allSpills.filter(s=>s.region===regionId);
    if(filters.status) list = list.filter(s=>s.status===filters.status);
    return list;
  },[allSpills, regionId, filters]);

  const filteredVessels = useMemo(()=>{
    let list = regionId==='global' ? allVessels : allVessels.filter(v=>v.region===regionId);
    if(filters.type) list = list.filter(v=>v.type===filters.type);
    return list;
  },[allVessels, regionId, filters]);

  const ranking=data?.attribution?.candidates||[];
  const vessels=data?.vessels||[];

  const action=async(name)=>{
    if(name==='drift'){
      try{const r=await axios.post(`${API}/drift/reconstruct`,{spill_id:spillId}); setData(d=>({...d,drift:r.data})); setToast('Backward drift reconstruction complete'); }
      catch(e){setToast('Drift service unavailable')}
    }
    if(name==='report'){
      try{const r=await axios.get(`${API}/reports/${spillId}/pdf`,{responseType:'blob'}); const a=document.createElement('a'); a.href=URL.createObjectURL(r.data); a.download=`ocean-forensic-${spillId}.pdf`; a.click(); setToast('PDF investigation report downloaded'); }
      catch(e){setToast('PDF report service unavailable')}
    }
    setTimeout(()=>setToast(''),3000);
  };

  const saveNote=async(target_type,target_id,text,status)=>{
    try{
      const r=await axios.post(`${API}/investigations/${spillId}/notes`,{target_type,target_id,text,status});
      if(target_type==='vessel') await axios.post(`${API}/investigations/${spillId}/vessel-evidence`,{vessel_id:target_id,evidence:text,status});
      setNotes(n=>[...n.filter(x=>x.key!==r.data.key),r.data]);
      setToast('Analyst note saved'); setTimeout(()=>setToast(''),2500);
    }catch(e){ setToast('Note could not be saved'); }
  };

  const saveSettings=async(weights)=>{
    try{ await axios.post(`${API}/investigations/${spillId}/settings`,{spatial:weights[0],temporal:weights[1],trajectory:weights[2],drift:weights[3],heading:weights[4],behaviour:weights[5],ais_continuity:weights[6]});
      setToast('Score weights saved'); setTimeout(()=>setToast(''),2500);
    }catch(e){ setToast('Score settings could not be saved'); }
  };

  const openInvestigation=(spill)=>{ setRegionId(spill.region); loadInvestigation(spill.id); setPage('detection'); };
  const caseType = data?.spill?.case_type || 'simulated';
  const caseBanner = caseType === 'real'
    ? {tone:'cyan', label:'REAL HISTORICAL INCIDENT'}
    : {tone:'orange', label:'SIMULATED / DEMONSTRATION DATA'};

  const currentRegion = regions.find(r=>r.id===regionId) || {name:'Global',ocean:'World'};

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Waves size={19}/></div><div><b>OCEAN</b><strong>FORENSIC</strong></div></div>
      <div className="system-chip"><span/> SYSTEM ONLINE <em>DEMO</em></div>
      <div className="nav-section">WORKSPACE</div>
      <nav>{nav.map(([id,label,Icon])=><button key={id} className={page===id?'active':''} data-testid={`nav-${id}`} onClick={()=>setPage(id)}><Icon size={17}/><span>{label}</span>{id==='attribution'&&ranking.length>0&&<i>{Math.min(ranking.length,9)}</i>}</button>)}</nav>
      <div className="sidebar-bottom">
        <div className="data-card"><div><Radio size={15}/> LIVE FEED</div><strong>{stats.vessels_analyzed||0}</strong><small>vessels · {currentRegion.name}</small></div>
        <div className="user-mini" data-testid="user-mini">
          <div className="avatar">{(auth.user?.name||'SI').split(' ').map(x=>x[0]).slice(0,2).join('')}</div>
          <div><b>{auth.user?.name||'SIH Analyst'}</b><small>{auth.mode==='demo'?'Demo workspace':auth.user?.email}</small></div>
          <button className="icon-btn logout" onClick={onLogout} data-testid="logout-button" title="Log out"><LogOut size={14}/></button>
        </div>
      </div>
    </aside>
    <main className="main">
      <header className="topbar">
        <div className="mobile-logo"><Menu size={18}/><b>OCEAN FORENSIC</b></div>
        <div className="crumb"><span>INVESTIGATION</span><ChevronRight size={14}/><b>{spillId} · {data?.spill?.region_name||'—'}</b></div>
        <div className="top-actions">
          <RegionSelector regions={regions} value={regionId} onChange={setRegionId}/>
          <GlobalSearch onSelectSpill={openInvestigation} onSelectRegion={(r)=>{setRegionId(r.id);setPage('dashboard');}} onSelectVessel={(v)=>{setSelected(v);setPage('vessels');}}/>
          <div className="utc"><span className="live-dot"/> LIVE · <b>{now.toUTCString().slice(5,16)}</b> <span>{now.toUTCString().slice(17,25)} UTC</span></div>
          <button className="icon-btn" aria-label="Open notifications" data-testid="notifications-button"><Bell size={17}/></button>
          <button className="icon-btn mobile-logout" aria-label="Log out" data-testid="topbar-logout" onClick={onLogout}><LogOut size={16}/></button>
        </div>
      </header>
      <div className="content">
        <div className="page-heading">
          <div>
            <div className="eyebrow"><span/> MARITIME INTELLIGENCE / {(pageNames[page]||'').toUpperCase()} · {currentRegion.name.toUpperCase()}</div>
            <h1>{pageNames[page]}</h1>
            <p>Satellite-based oil spill intelligence and vessel source attribution — demo / simulated data</p>
          </div>
          <div className="heading-actions">
            <Badge tone={caseBanner.tone} testid="case-type-banner">{caseBanner.label}</Badge>
            <button className="outline-btn" data-testid="load-demo-btn" onClick={loadDemo} disabled={loading}><Play size={14}/> {loading?'LOADING…':'LOAD DEMO INVESTIGATION'}</button>
          </div>
        </div>

        {page==='dashboard' && <GlobalDashboard stats={stats} spills={filteredSpills} regions={regions} regionId={regionId} setRegionId={setRegionId} openInvestigation={openInvestigation} filters={filters} setFilters={setFilters} showFilters={showFilters} setShowFilters={setShowFilters}/>}
        {page==='cases' && <CasesPage onOpen={openInvestigation}/>}
        {page==='detection' && <Detection data={data} action={action}/>}
        {page==='drift' && <Drift data={data} action={action}/>}
        {page==='vessels' && <Vessels vessels={filteredVessels} region={currentRegion} spill={data?.spill} setSelected={setSelected} filters={filters} setFilters={setFilters}/>}
        {page==='attribution' && <Attribution attribution={data?.attribution} vessels={vessels} selected={selected} setSelected={setSelected} notes={notes} saveNote={saveNote} spill={data?.spill}/>}
        {page==='timeline' && <Timeline data={data} notes={notes} saveNote={saveNote}/>}
        {page==='reports' && <Reports data={data} action={action} spills={filteredSpills} onOpen={openInvestigation}/>}
        {page==='settings' && <SettingsPage saveSettings={saveSettings} spillId={spillId}/>}
      </div>
    </main>
    {selected && <VesselDrawer vessel={selected} close={()=>setSelected(null)}/>}
    {toast && <div className="toast" data-testid="toast-message"><ShieldCheck size={16}/>{toast}</div>}
  </div>;
}

// ----------------- REGION SELECTOR -----------------
function RegionSelector({regions,value,onChange}){
  return <div className="region-selector" data-testid="region-selector">
    <Globe size={14}/>
    <select aria-label="Ocean or region" value={value} onChange={e=>onChange(e.target.value)} data-testid="region-select">
      {regions.map(r=><option key={r.id} value={r.id}>{r.id==='global'?'🌍 Global':`🌊 ${r.name}`}</option>)}
    </select>
  </div>;
}

// ----------------- GLOBAL SEARCH -----------------
function GlobalSearch({onSelectSpill,onSelectRegion,onSelectVessel}){
  const [q,setQ]=useState('');
  const [res,setRes]=useState(null);
  const [open,setOpen]=useState(false);
  useEffect(()=>{
    if(!q){setRes(null); return;}
    const timer=setTimeout(()=>axios.get(`${API}/search`,{params:{q}}).then(r=>{setRes(r.data);setOpen(true);}).catch(()=>{}),200);
    return ()=>clearTimeout(timer);
  },[q]);
  return <div className="global-search" data-testid="global-search">
    <Search size={14}/>
    <input placeholder="Search ocean, spill ID, vessel…" value={q} onChange={e=>setQ(e.target.value)} onFocus={()=>res&&setOpen(true)} onBlur={()=>setTimeout(()=>setOpen(false),160)} data-testid="global-search-input"/>
    {open && res && <div className="search-results" data-testid="search-results">
      {res.regions?.length>0 && <div className="sr-group"><b>Regions</b>{res.regions.map(r=><button key={r.id} onMouseDown={()=>{onSelectRegion(r);setOpen(false);setQ('');}} data-testid={`search-region-${r.id}`}><Globe size={12}/>{r.name}<small>{r.ocean}</small></button>)}</div>}
      {res.spills?.length>0 && <div className="sr-group"><b>Investigations</b>{res.spills.map(s=><button key={s.id} onMouseDown={()=>{onSelectSpill(s);setOpen(false);setQ('');}} data-testid={`search-spill-${s.id}`}><Radio size={12}/>{s.id}<small>{s.region_name} · {s.status}</small></button>)}</div>}
      {res.vessels?.length>0 && <div className="sr-group"><b>Vessels</b>{res.vessels.slice(0,6).map(v=><button key={v.id} onMouseDown={()=>{onSelectVessel(v);setOpen(false);setQ('');}} data-testid={`search-vessel-${v.id}`}><Ship size={12}/>{v.name}<small>{v.mmsi} · {v.type}</small></button>)}</div>}
      {!(res.regions?.length||res.spills?.length||res.vessels?.length) && <div className="sr-empty">No matches</div>}
    </div>}
  </div>;
}

// ----------------- GLOBAL DASHBOARD -----------------
function GlobalDashboard({stats,spills,regions,regionId,setRegionId,openInvestigation,filters,setFilters,showFilters,setShowFilters}){
  const [selectedMarker,setSelectedMarker]=useState(null);
  const isGlobal = regionId==='global';
  return <>
    <div className="stats-grid">
      <Stat label="ACTIVE SPILLS" value={String(stats.active_spills??'—').padStart(2,'0')} detail={`${isGlobal?'across regions':(regions.find(r=>r.id===regionId)?.name||'')}`} test="active-spills-stat"/>
      <Stat label="HIGH RISK" value={String(stats.high_risk??'—').padStart(2,'0')} detail="Attribution priority" tone="orange" test="high-risk-stat"/>
      <Stat label="VESSELS ANALYZED" value={stats.vessels_analyzed??'—'} detail={`${stats.regions_monitored||1} region${stats.regions_monitored===1?'':'s'} monitored`} test="vessels-analyzed-stat"/>
      <Stat label="AVG ATTRIBUTION CONFIDENCE" value={`${stats.avg_confidence??'—'}%`} detail="Across current scope" tone="green" test="confidence-stat"/>
    </div>
    <div className="dashboard-grid">
      <div className="map-wrap">
        <div className="section-head">
          <div><span className="eyebrow">{isGlobal?'GLOBAL OPERATIONS MAP':'LIVE OPERATIONS MAP'}</span>
            <h2>{isGlobal?'Worldwide investigations':(regions.find(r=>r.id===regionId)?.name||'Region')} <Badge>{isGlobal?`${spills.length} ACTIVE`:'REGION'}</Badge></h2>
          </div>
          <div className="map-status"><span className="pulse"/> LIVE · <b>{spills.length}</b> INVESTIGATIONS</div>
        </div>
        {isGlobal
          ? <WorldMap spills={spills} selected={selectedMarker?.id} onSelect={setSelectedMarker}/>
          : <MapPanel vessels={[]} spill={spills[0]} region={regions.find(r=>r.id===regionId)}/>}
        {isGlobal && selectedMarker && <div className="world-popup" data-testid="world-popup">
          <div className="wp-head"><Badge tone={STATUS_TONE[selectedMarker.status]||'cyan'}>{selectedMarker.status.toUpperCase()}</Badge><button onClick={()=>setSelectedMarker(null)}><X size={13}/></button></div>
          <h3>OIL SPILL DETECTED</h3>
          <div className="wp-row"><span>Investigation ID</span><b>{selectedMarker.id}</b></div>
          <div className="wp-row"><span>Region</span><b>{selectedMarker.region_name}</b></div>
          <div className="wp-row"><span>Detection confidence</span><b>{selectedMarker.confidence}%</b></div>
          <div className="wp-row"><span>Area</span><b>{selectedMarker.area} km²</b></div>
          <div className="wp-actions">
            <button className="primary-btn" onClick={()=>openInvestigation(selectedMarker)} data-testid={`view-investigation-${selectedMarker.id}`}><ShieldCheck size={13}/> VIEW INVESTIGATION</button>
            <button className="outline-btn small" onClick={()=>{setRegionId(selectedMarker.region);setSelectedMarker(null);}} data-testid={`zoom-region-${selectedMarker.region}`}>ZOOM TO REGION</button>
          </div>
        </div>}
      </div>
      <div className="side-stack">
        <div className="panel active-list" data-testid="active-investigations-panel">
          <div className="section-head"><h3>Active investigations</h3><button className="more-btn" onClick={()=>setShowFilters(x=>!x)} data-testid="dashboard-toggle-filters"><Filter size={13}/> FILTER</button></div>
          {showFilters && <div className="filter-row">
            <select value={filters.status} onChange={e=>setFilters(f=>({...f,status:e.target.value}))} data-testid="filter-status">
              <option value="">Any status</option><option>High Risk</option><option>Under Investigation</option><option>Monitoring</option>
            </select>
          </div>}
          {spills.length===0 && <div className="empty-hint" data-testid="empty-spills">No spills in this scope</div>}
          {spills.map(s=><button key={s.id} className="active-row" onClick={()=>openInvestigation(s)} data-testid={`active-row-${s.id}`}>
            <span className={`spill-dot ${STATUS_TONE[s.status]||'cyan'}`}/>
            <span className="ar-main"><b>{s.id}</b><small>{s.region_name} · {s.area} km²</small></span>
            <Badge tone={STATUS_TONE[s.status]||'cyan'}>{s.status.toUpperCase()}</Badge>
            <ChevronRight size={14}/>
          </button>)}
        </div>
      </div>
    </div>
    <div className="panel spill-table" data-testid="spill-list-table">
      <div className="section-head"><h3>Investigation registry</h3><Badge>{spills.length} RECORDS</Badge></div>
      <div className="table-wrap"><table><thead><tr><th>ID</th><th>Region</th><th>Detected</th><th>Area</th><th>Confidence</th><th>Risk</th><th>Status</th></tr></thead>
      <tbody>{spills.map(s=><tr key={s.id} onClick={()=>openInvestigation(s)} data-testid={`spill-table-row-${s.id}`}>
        <td className="mono"><b>{s.id}</b></td>
        <td>{s.region_name}</td>
        <td className="mono">{s.timestamp.slice(11,16)} UTC</td>
        <td>{s.area} km²</td>
        <td>{s.confidence}%</td>
        <td><Badge tone={STATUS_TONE[s.status]||'cyan'}>{s.status==='High Risk'?'HIGH':s.status==='Monitoring'?'LOW':'MED'}</Badge></td>
        <td>{s.status}</td>
      </tr>)}</tbody></table></div>
    </div>
  </>;
}

function Detection({data,action}){
  const s = data?.spill; const isReal = s?.case_type==='real';
  const layers = s?.data_layers || {};
  const layerLabels = [['sar','Satellite SAR'],['ais','AIS trajectories'],['wind','Wind field'],['current','Ocean current']];
  return <div className="detail-grid">
    <div>
      <div className="panel image-panel">
        <div className={`sat-image ${isReal?'real-case':''}`}><div className="scan-lines"/><div className="sat-slick"/>
          <span className="image-label">{isReal?`HISTORICAL SAR OBSERVATION · ${s?.region_name||''}`:`DEMO SENTINEL-1 / SAR BACKSCATTER · ${s?.region_name||''}`}</span>
          <Badge tone={isReal?'cyan':'orange'} testid="detection-provenance-badge">{isReal?'REAL HISTORICAL DATA':'DEMO DATA'}</Badge>
        </div>
        <div className="image-caption"><div><span className="eyebrow">SCENE PREVIEW</span><h2>Detected slick mask</h2></div><Badge tone="green">PROCESSED</Badge></div>
        <div className="layer-provenance" data-testid="data-provenance">
          {layerLabels.map(([k,label])=><div key={k} className={`provenance-chip ${layers[k]||'simulated'}`}><span>{label}</span><b>{(layers[k]||'simulated').toUpperCase()}</b></div>)}
        </div>
      </div>
      <div className="panel characterization">
        <div className="section-head"><h3>Spill characterization</h3><Badge>{s?.confidence?`${s.confidence}% CONFIDENCE`:'HISTORICAL RECORD'}</Badge></div>
        <div className="detail-stat-grid">
          <Stat label="SPILL AREA" value={s?.area?`${s.area} km²`:'Not published'} detail="Polygon area"/>
          <Stat label="LENGTH × WIDTH" value={s?.length?`${s.length} × ${s.width} km`:'—'} detail="Elongated geometry"/>
          <Stat label="THICKNESS" value={s?.thickness||'—'} detail="Spectral estimate"/>
          <Stat label="LOCATION" value={`${s?.latitude?.toFixed(3)||'—'}°N`} detail={`${s?.longitude?.toFixed(3)||'—'}°E`}/>
        </div>
      </div>
      {s?.spill_window && <div className="panel spill-window" data-testid="spill-window-panel">
        <div className="eyebrow">ESTIMATED SPILL WINDOW</div>
        <div className="window-block"><div className="wb-side"><small>OBSERVATION</small><b>{new Date(s.timestamp).toUTCString().slice(5,22)} UTC</b></div>
          <div className="wb-arrow">←</div>
          <div className="wb-side"><small>ESTIMATED ORIGIN</small><b>{new Date(s.spill_window.start).toUTCString().slice(5,22)} UTC → {new Date(s.spill_window.end).toUTCString().slice(11,17)}</b></div>
        </div>
        <small className="window-note">{s.spill_window.note}</small>
      </div>}
    </div>
    <div className="panel detection-facts">
      <div className="eyebrow">{isReal?'HISTORICAL CASE RECORD':'OBSERVATION RECORD'}</div>
      <h2>{s?.id||'—'}</h2>
      {isReal
        ? <p>{s?.notice||''}</p>
        : <p>Suspicious marine slick observed in the {s?.region_name||''} sector. The mask is generated from a deterministic demo scene for investigation flow demonstration.</p>}
      <div className="fact-row"><span>Case type</span><b className={isReal?'green':'orange'}>{isReal?'Real historical':'Simulated'}</b></div>
      <div className="fact-row"><span>Detection time</span><b>{s?.timestamp?.replace('T',' · ').replace('Z',' UTC')}</b></div>
      <div className="fact-row"><span>Region</span><b>{s?.region_name}</b></div>
      <div className="fact-row"><span>Status</span><b>{s?.status}</b></div>
      <div className="fact-row"><span>Source</span><b>{isReal?'EMSA CleanSeaNet · public record':'Sentinel-1 SAR · Demo scene'}</b></div>
      {s?.confidence!=null && <div className="fact-row"><span>Confidence</span><b className="green">{s.confidence}% · High</b></div>}
      {isReal && s?.verified_facts && <div className="verified-facts" data-testid="verified-facts">
        <div className="eyebrow">VERIFIED PUBLIC-RECORD FACTS</div>
        {s.verified_facts.map((f,i)=><div key={i} className="vf-row"><ShieldCheck size={13}/>{f}</div>)}
      </div>}
      <button className="primary-btn" data-testid="detection-run-drift-button" onClick={()=>action('drift')}><Waves size={15}/> RUN DRIFT RECONSTRUCTION</button>
    </div>
  </div>;
}

function Drift({data,action}){
  const drift=data?.drift; const env = data?.environment||{}; const s = data?.spill;
  return <>
    <div className="drift-hero">
      <div>
        <div className="eyebrow"><span/> BACKWARD MODEL / 12 HOUR WINDOW · {s?.region_name||''}</div>
        <h2>Tracing the slick back to its probable origin</h2>
        <p>Rule-based reconstruction using simulated wind and ocean-current vectors. Every step remains reviewable.</p>
      </div>
      <button className="primary-btn" data-testid="drift-reconstruct-button" onClick={()=>action('drift')}><Sparkles size={15}/> {drift?'RE-RUN MODEL':'RUN DRIFT RECONSTRUCTION'}</button>
    </div>
    <div className="drift-grid">
      <div className="panel">
        <div className="section-head"><h3>Reconstructed movement</h3><Badge tone="green">MODEL {drift?'COMPLETE':'READY'}</Badge></div>
        <MapPanel
          vessels={data?.vessels || []}
          spill={s}
          compact
          animateDrift
        />
        <div className="drift-path-labels"><span>← SOURCE ZONE<br/><b>12h prior</b></span><span>OBSERVED SLICK<br/><b>{s?.timestamp?.slice(11,16)} UTC</b></span></div>
      </div>
      <div className="panel environment">
        <div className="eyebrow">ENVIRONMENTAL CONDITIONS</div>
        <div className="environment-row"><Wind/><div><small>WIND</small><b>{env.wind_speed} km/h · {env.wind_direction}</b></div></div>
        <div className="environment-row"><Waves/><div><small>OCEAN CURRENT</small><b>{env.current_speed} knots · {env.current_direction}</b></div></div>
        <div className="source-callout">
          <span>PROBABLE SOURCE ZONE</span>
          <strong>{s?.source_zone?.confidence||82}%</strong>
          <small>confidence · {s?.source_zone?.latitude?.toFixed(2)}°N, {s?.source_zone?.longitude?.toFixed(2)}°E</small>
        </div>
        <div className="confidence-bar"><i style={{width:`${s?.source_zone?.confidence||82}%`}}/></div>
      </div>
    </div>
  </>;
}

function Vessels({vessels,region,spill,setSelected,filters,setFilters}){
  const [q,setQ]=useState('');
  const list=vessels.filter(v=>v.name.toLowerCase().includes(q.toLowerCase())||v.mmsi.includes(q));
  const types = Array.from(new Set(vessels.map(v=>v.type)));
  return <>
    <div className="panel vessel-map">
      <div className="section-head">
        <div><div className="eyebrow">AIS SURFACE PICTURE · {region?.name}</div><h2>{list.length} vessels in scope</h2></div>
        <div className="search"><Search size={15}/><input data-testid="vessel-search-input" placeholder="Search vessel or MMSI" value={q} onChange={e=>setQ(e.target.value)}/></div>
      </div>
      <MapPanel vessels={list} spill={spill} region={region}/>
    </div>
    <div className="panel table-panel">
      <div className="section-head">
        <h3>Vessel registry</h3>
        <div className="vessel-filters">
          <select value={filters.type} onChange={e=>setFilters(f=>({...f,type:e.target.value}))} data-testid="vessel-type-filter">
            <option value="">All vessel types</option>{types.map(t=><option key={t}>{t}</option>)}
          </select>
        </div>
      </div>
      <div className="table-wrap"><table><thead><tr><th>VESSEL</th><th>MMSI / IMO</th><th>TYPE</th><th>POSITION</th><th>SPEED</th><th>HEADING</th><th>STATUS</th></tr></thead>
      <tbody>{list.map(v=><tr key={v.id} onClick={()=>setSelected(v)} data-testid={`vessel-row-${v.id}`}>
        <td><b><span className="ship-dot" style={{background:v.color}}/>{v.name}</b></td>
        <td className="mono">{v.mmsi}<br/><small>{v.imo}</small></td>
        <td>{v.type}</td>
        <td className="mono">{v.latitude}°N<br/>{v.longitude}°E</td>
        <td>{v.speed} kn</td>
        <td>{v.heading}°</td>
        <td><Badge tone={v.score>50?'orange':'muted'}>{v.score>50?'CANDIDATE':'MONITORED'}</Badge></td>
      </tr>)}</tbody></table></div>
    </div>
  </>;
}

function Attribution({attribution,vessels,selected,setSelected,notes,saveNote,spill}){
  const ranking = attribution?.candidates || [];
  const rejected = attribution?.rejected || [];
  const [tab,setTab] = useState('candidates');
  const top=selected||vessels[0];
  const topRow=ranking.find(r=>r.vessel_id===top?.id)||ranking[0];
  const scoreLines = topRow ? [
    ['Spatial · source zone', topRow.spatial_score],
    ['Temporal match', topRow.temporal_score],
    ['Trajectory compatibility', topRow.trajectory_score],
    ['Drift compatibility', topRow.drift_score],
    ['Heading / speed', topRow.heading_score],
    ['Behaviour anomaly', topRow.behaviour_score],
    ['AIS continuity', topRow.ais_continuity_score],
  ] : [];
  return <div className="attribution-grid">
    <div className="panel ranking-large">
      <div className="section-head"><div><div className="eyebrow">RULE-BASED CORRELATION · {spill?.region_name}</div><h2>Candidate ranking</h2></div><Badge tone="green">EXPLAINABLE</Badge></div>
      <p className="muted-copy">The closest ship isn't always the answer — scores combine spatial, temporal, trajectory, drift, behaviour and AIS continuity evidence.</p>
      <div className="ranking-tabs">
        <button className={tab==='candidates'?'active':''} data-testid="tab-candidates" onClick={()=>setTab('candidates')}>Candidates · {ranking.length}</button>
        <button className={tab==='rejected'?'active':''} data-testid="tab-rejected" onClick={()=>setTab('rejected')}>Rejected · {rejected.length}</button>
      </div>
      {tab==='candidates' && ranking.map((r,i)=><button className={`large-rank ${top?.id===r.vessel_id?'selected':''}`} key={r.vessel_id} onClick={()=>setSelected(vessels.find(v=>v.id===r.vessel_id))} data-testid={`attribution-candidate-${i+1}`}>
        <span className={`rank-number rank-${Math.min(i+1,3)}`}>{String(i+1).padStart(2,'0')}</span>
        <div><b>{r.vessel}</b><small>{r.mmsi} · {r.distance} NM from source zone · {r.explanation}</small></div>
        <strong>{r.overall_score}%</strong><ChevronRight size={16}/>
      </button>)}
      {tab==='rejected' && (rejected.length===0
        ? <div className="empty-hint">All vessels remain in the candidate pool</div>
        : rejected.map((r,i)=><div className="rejected-row" key={r.vessel_id} data-testid={`rejected-candidate-${i+1}`}>
            <div className="rr-head"><b>{r.vessel}</b> <small>{r.mmsi}</small><Badge tone="orange">REJECTED · {r.overall_score}%</Badge></div>
            <div className="rr-signals">
              <span>Spatial · <b>{r.spatial_score}%</b></span>
              <span>Temporal · <b>{r.temporal_score}%</b></span>
              <span>Trajectory · <b>{r.trajectory_score}%</b></span>
              <span>Drift · <b>{r.drift_score}%</b></span>
              <span>AIS · <b>{r.ais_continuity_score}%</b></span>
            </div>
            <div className="rr-reason"><X size={13}/> {r.rejection_reason}</div>
          </div>))}
    </div>
    <div className="panel explanation">
      <div className="eyebrow">SELECTED CANDIDATE</div>
      <div className="selected-name"><div className="big-rank">{String(topRow?.rank||1).padStart(2,'0')}</div><div><h2>{top?.name||'—'}</h2><Badge tone="orange">#{topRow?.rank||1} CANDIDATE</Badge></div></div>
      <div className="why-block" data-testid="why-this-vessel">
        <div className="why-title">Why this vessel ranked here</div>
        {(topRow?.supporting_evidence||[]).map((x,i)=><div key={i} className="why-row supporting"><ShieldCheck size={13}/><span>{x}</span></div>)}
        {(topRow?.contradicting_evidence||[]).length>0 && <>
          <div className="why-title contradicting">Contradicting evidence</div>
          {topRow.contradicting_evidence.map((x,i)=><div key={i} className="why-row contradicting"><span className="warn">⚠</span><span>{x}</span></div>)}
        </>}
      </div>
      <div className="score-bars">{scoreLines.map(([l,n])=><div key={l}><span>{l}<b>{n}%</b></span><div><i style={{width:`${n}%`}}/></div></div>)}</div>
      <div className="overall-score"><span>OVERALL INVESTIGATIVE SCORE</span><strong>{topRow?.overall_score||0}%</strong><small>Investigative confidence · not legal proof</small></div>
      <NoteBox targetType="vessel" targetId={top?.mmsi||'na'} notes={notes} saveNote={saveNote} candidate/>
    </div>
  </div>;
}

function Timeline({data,notes,saveNote}){
  const [active,setActive]=useState(0);
  const events=data?.timeline||[];
  const event=events[active]||{};
  return <div className="timeline-page">
    <div className="timeline-intro"><div><div className="eyebrow">CHAIN OF EVIDENCE / {data?.spill?.id||''}</div><h2>Investigation timeline · {data?.spill?.region_name||''}</h2><p>Each event is linked to a source observation or analytical step.</p></div><Badge tone="green">{events.length} EVENTS LOGGED</Badge></div>
    <div className="timeline-list">{events.map((e,i)=><button key={e.time+e.label} className={`timeline-event ${i===active?'active':''}`} onClick={()=>setActive(i)} data-testid={`timeline-event-${i}`}>
      <span className={`event-dot ${e.tone}`}/><time>{e.time}</time><div><h3>{e.label}</h3><p>{e.detail}</p></div><ChevronRight size={16}/>
    </button>)}</div>
    <div className="panel evidence-detail">
      <div className="eyebrow">SELECTED EVIDENCE · {event.time}</div>
      <h2>{event.label}</h2><p>{event.detail}</p>
      <div className="evidence-strip"><ShieldCheck size={18}/><span>Evidence linked and available for report export</span><Badge tone="green">VERIFIED</Badge></div>
      <NoteBox targetType="timeline" targetId={event.time||'evt'} notes={notes} saveNote={saveNote}/>
    </div>
  </div>;
}

function NoteBox({targetType,targetId,notes,saveNote,candidate=false}){
  const existing=notes.find(n=>n.target_type===targetType&&n.target_id===targetId);
  const [text,setText]=useState(existing?.text||'');
  const [status,setStatus]=useState(existing?.status||'review');
  useEffect(()=>{setText(existing?.text||'');setStatus(existing?.status||'review')},[targetType,targetId,existing?.text,existing?.status]);
  return <div className="note-box" data-testid={`${targetType}-notes-box`}>
    <div className="section-head"><div><div className="eyebrow">ANALYST NOTE</div><b>{candidate?'Disposition for this candidate':'Annotation for this event'}</b></div>{existing&&<Badge tone="green">SAVED</Badge>}</div>
    <textarea data-testid={`${targetType}-notes-input`} value={text} onChange={e=>setText(e.target.value)} placeholder={candidate?'Why retain or dismiss this vessel?':'What should reviewers remember about this evidence?'}/>
    <div className="note-actions">
      {candidate && <select aria-label="Candidate disposition" data-testid="candidate-disposition" value={status} onChange={e=>setStatus(e.target.value)}>
        <option value="review">Needs review</option><option value="retain">Retain candidate</option><option value="dismiss">Dismiss candidate</option>
      </select>}
      <button className="primary-btn" data-testid={`${targetType}-save-note`} onClick={()=>saveNote(targetType,targetId,text,status)} disabled={!text.trim()}><ShieldCheck size={14}/> SAVE NOTE</button>
    </div>
  </div>;
}

function Reports({data,action,spills,onOpen}){
  const s = data?.spill;
  return <div className="reports-page">
    <div className="report-hero">
      <div className="report-emblem"><ShieldCheck size={28}/></div>
      <div><div className="eyebrow">INVESTIGATION PACKAGE</div><h2>{s?.id} · {s?.region_name}</h2><p>Satellite observation, drift model, AIS correlation and evidence timeline.</p></div>
      <Badge tone="green">READY</Badge>
    </div>
    <div className="report-sections">
      <div className="panel"><h3>Included evidence</h3>{['Detection scene & spill mask','Wind / ocean current conditions','Backward drift reconstruction','AIS candidate ranking','Explainable score breakdown','Evidence timeline','Analyst annotations'].map(x=><div className="include" key={x}><ShieldCheck size={15}/>{x}<Badge tone="green">INCLUDED</Badge></div>)}</div>
      <div className="panel report-preview">
        <div className="eyebrow">CONCLUSION PREVIEW</div>
        <h3>{data?.attribution?.candidates?.[0]?.vessel||'—'} · {data?.attribution?.candidates?.[0]?.overall_score||0}% candidate confidence</h3>
        <p>This is an analytical attribution based on available satellite, environmental and AIS evidence and should not be treated as definitive proof without further investigation.</p>
        <button className="primary-btn" data-testid="generate-report-button" onClick={()=>action('report')}><Download size={15}/> GENERATE PDF REPORT</button>
      </div>
    </div>
    <div className="panel" style={{marginTop:14}}>
      <div className="section-head"><h3>Other investigations in scope</h3><Badge>{spills.length}</Badge></div>
      <div className="report-list">{spills.filter(x=>x.id!==s?.id).map(x=>
        <button key={x.id} className="report-row" onClick={()=>onOpen(x)} data-testid={`report-open-${x.id}`}>
          <span className={`spill-dot ${STATUS_TONE[x.status]||'cyan'}`}/>
          <b>{x.id}</b><small>{x.region_name}</small>
          <Badge tone={STATUS_TONE[x.status]||'cyan'}>{x.status.toUpperCase()}</Badge>
          <ChevronRight size={14}/>
        </button>)}
      </div>
    </div>
  </div>;
}

function SettingsPage({saveSettings,spillId}){
  const labels=['Spatial · source zone','Temporal match','Trajectory compatibility','Drift compatibility','Heading / speed','Behaviour anomaly','AIS continuity'];
  const [weights,setWeights]=useState([20,20,20,15,10,10,5]);
  useEffect(()=>{ axios.get(`${API}/investigations/${spillId}/settings`).then(r=>{const w=r.data.weights;if(w)setWeights([w.spatial??w.distance??20,w.temporal??20,w.trajectory??20,w.drift??15,w.heading??10,w.behaviour??10,w.ais_continuity??5])}).catch(()=>{}); },[spillId]);
  const save=()=>{localStorage.setItem('ocean-forensic-weights',JSON.stringify(weights));saveSettings(weights)};
  const total = weights.reduce((a,b)=>a+b,0);
  return <div className="settings-page">
    <div className="panel settings-card">
      <div className="eyebrow">ANALYTICS CONFIGURATION</div>
      <h2>Attribution score weights</h2>
      <p>Weights used by the transparent, rule-based scoring engine for {spillId}. Total <b>{total}%</b>.</p>
      {labels.map((x,i)=><div className="setting-row" key={x}>
        <span>{x}</span><b>{weights[i]}%</b>
        <input aria-label={`${x} weight`} type="range" min="0" max="50" value={weights[i]} onChange={e=>setWeights(w=>w.map((n,j)=>j===i?Number(e.target.value):n))}/>
        <button aria-label={`Configure ${x}`} data-testid={`setting-${x.toLowerCase().replaceAll(' ','-').replaceAll('·','')}`} onClick={save}><Settings size={14}/></button>
      </div>)}
      <button className="primary-btn" data-testid="save-weight-settings" onClick={save}>SAVE WEIGHTS</button>
    </div>
    <div className="panel settings-card">
      <div className="eyebrow">DATA SOURCES</div>
      <h2>Prototype connectors</h2>
      {[['Sentinel-1 SAR scene','simulated'],['AIS trajectory archive','simulated'],['Wind field · ECMWF','simulated'],['Ocean current · Copernicus','simulated'],['EMSA CleanSeaNet reference','real (public record)']].map(([x,mode])=><div className="connector" key={x}><span className="live-dot"/><b>{x}</b><Badge tone={mode.startsWith('real')?'cyan':'orange'}>{mode.toUpperCase()}</Badge></div>)}
      <p className="muted-copy" style={{marginTop:14,fontSize:11}}>Architecture is prepared for future Sentinel-1 SAR ingestion, historical AIS datasets, wind/current fields and NOAA GNOME-style drift modelling.</p>
    </div>
  </div>;
}

function CasesPage({onOpen}){
  const [cases,setCases] = useState({real:[],simulated:[]});
  useEffect(()=>{ axios.get(`${API}/cases`).then(r=>setCases(r.data)).catch(()=>{}); },[]);
  return <div className="cases-page" data-testid="cases-page">
    <div className="cases-hero">
      <div><div className="eyebrow"><span/> INVESTIGATION MODE</div>
      <h2>Choose a case to investigate</h2>
      <p>Ocean Forensic distinguishes verified historical incidents from simulated demonstrations. Each layer of every case is labelled as real or simulated.</p></div>
    </div>
    <div className="cases-section">
      <div className="cases-heading"><Badge tone="cyan">REAL HISTORICAL CASES</Badge><small>Verified public-record incidents</small></div>
      <div className="cases-grid">
        {cases.real.map(c=><div key={c.id} className="case-card real" data-testid={`case-${c.id}`}>
          <div className="cc-top"><Badge tone="cyan">REAL HISTORICAL INCIDENT</Badge><small>{c.timestamp?.slice(0,10)}</small></div>
          <h3>{c.top_candidate || c.id}</h3>
          <div className="cc-meta">
            <div><small>Case ID</small><b>{c.id}</b></div>
            <div><small>Region</small><b>{c.region_name}</b></div>
            <div><small>Status</small><b>{c.status}</b></div>
          </div>
          <p>Detection service · <b>EMSA CleanSeaNet</b>. Prosecution outcome recorded at Truro Magistrates Court, October 2013.</p>
          <div className="cc-facts">{(c.verified_facts||[]).slice(0,3).map((f,i)=><div key={i}><ShieldCheck size={12}/><span>{f}</span></div>)}</div>
          <button className="primary-btn" data-testid={`open-case-${c.id}`} onClick={()=>onOpen(c)}><ChevronRight size={13}/> OPEN CASE FILE</button>
        </div>)}
      </div>
    </div>
    <div className="cases-section">
      <div className="cases-heading"><Badge tone="orange">SIMULATED INVESTIGATIONS</Badge><small>Deterministic demonstration scenarios</small></div>
      <div className="cases-grid">
        {cases.simulated.map(c=><div key={c.id} className="case-card sim" data-testid={`case-${c.id}`}>
          <div className="cc-top"><Badge tone="orange">SIMULATED / DEMO</Badge><small>{c.timestamp?.slice(0,10)}</small></div>
          <h3>{c.id}</h3>
          <div className="cc-meta">
            <div><small>Region</small><b>{c.region_name}</b></div>
            <div><small>Area</small><b>{c.area} km²</b></div>
            <div><small>Confidence</small><b>{c.confidence}%</b></div>
          </div>
          <p>Deterministic scenario · <b>{c.status}</b>. Every quantitative value is synthetic and clearly labelled.</p>
          <button className="outline-btn" data-testid={`open-case-${c.id}`} onClick={()=>onOpen(c)}><ChevronRight size={13}/> OPEN SIMULATION</button>
        </div>)}
      </div>
    </div>
  </div>;
}

function VesselDrawer({vessel,close}){
  return <div className="drawer" data-testid="vessel-detail-panel">
    <button className="close-btn" aria-label="Close vessel details" onClick={close} data-testid="close-vessel-panel">
      <X size={17}/>
    </button>

    <div className="eyebrow">VESSEL PROFILE / AIS</div>

    <div className="drawer-title">
      <div className="drawer-ship"><Ship size={22}/></div>
      <div>
        <h2>{vessel.name}</h2>
        <Badge tone={vessel.score>50?'orange':'muted'}>
          {vessel.score>50?'CANDIDATE':'MONITORED'}
        </Badge>
      </div>
    </div>

    <div className="drawer-stats">
      <Stat label="MMSI" value={vessel.mmsi} detail="AIS identity"/>
      <Stat label="SPEED" value={`${vessel.speed} kn`} detail="Current"/>
      <Stat label="HEADING" value={`${vessel.heading}°`} detail="COG"/>
    </div>

    <div className="eyebrow">CURRENT POSITION</div>

    <div className="position-box">
      <MapPin size={16}/>
      <b>{vessel.latitude}°N · {vessel.longitude}°E</b>
      <small>Updated 09:45 UTC</small>
    </div>

    <div className="anomaly">
      <Zap size={15}/>
      <span>
        <b>Anomaly analysis</b>
        <small>{vessel.anomaly}</small>
      </span>
    </div>
  </div>;
}



import { useState, type CSSProperties } from 'react'
import {
  Activity, Battery, BatteryCharging, ChevronDown,
  CircleHelp, Gauge, LayoutDashboard, Menu,
  Radio, Settings, ShieldCheck, SlidersHorizontal,
  Sparkles, TrendingDown, Zap, CarFront, Search,
  Bell, ArrowUpRight, Clock3, Thermometer,
  Database, Cpu, ChevronRight
} from 'lucide-react'
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer
} from 'recharts'
import './App.css'

const navigation = [
  { name: 'Overview', icon: LayoutDashboard },
  { name: 'Battery Intelligence', icon: Battery },
  { name: 'Range Lab', icon: Gauge },
  { name: 'Fleet Intelligence', icon: CarFront },
  { name: 'ML Intelligence Lab', icon: Cpu },
]

const history = [
  { month: 'Jan', health: 98 },
  { month: 'Feb', health: 97 },
  { month: 'Mar', health: 96 },
  { month: 'Apr', health: 95 },
  { month: 'May', health: 93 },
  { month: 'Jun', health: 92 },
  { month: 'Jul', health: 91 },
  { month: 'Aug', health: 89 },
  { month: 'Sep', health: 88 },
  { month: 'Oct', health: 87 },
  { month: 'Nov', health: 86 },
  { month: 'Dec', health: 85 },
]

const batteries = [
  { id: 'EV-001', model: 'Tata Nexon EV', chemistry: 'LFP', health: 94.2, range: 286, status: 'Healthy' },
  { id: 'EV-002', model: 'MG ZS EV', chemistry: 'NMC', health: 87.6, range: 312, status: 'Healthy' },
  { id: 'EV-003', model: 'Tata Tiago EV', chemistry: 'LFP', health: 76.3, range: 184, status: 'Monitor' },
  { id: 'EV-004', model: 'Hyundai Kona', chemistry: 'NMC', health: 91.8, range: 298, status: 'Healthy' },
]

const API = 'http://127.0.0.1:8000'

const kitSample: Record<string, number> = {
  elapsed_days: 1.9314468, num_cycles_op: 0, num_cycles_checkup: 1,
  cyc_charged: 1, age_temp: 0, age_chg_rate: 1.67, age_dischg_rate: 1,
  age_profile: 0, v_max_target_v: 4.2, v_min_target_v: 3.249,
  i_chg_max_a: 5, i_dischg_min_a: -3, cyc_duration_s: 3769.9,
  ocv_est_start_v: 3.2811, ocv_est_end_v: 4.1687, t_start_deg_c: 1.45,
  t_end_deg_c: 2.25, eis_z_ref_init_mohm: 53.067,
  eis_z_ref_now_mohm: 53.067, eis_temp_c: 1.47, eis_soc_nom: 10,
  eis_z_amp_high_freq_mohm: 16.4245, eis_z_amp_low_freq_mohm: 50.8895,
  eis_z_re_comp_mean_mohm: 32.17975, eis_z_im_comp_mean_mohm: 4.9537143,
  pulse_r_ref_10ms_mohm: 36.966, pulse_r_ref_1s_mohm: 53.283,
  pulse_temp_c: 1.49, pulse_voltage_span_v: 0.2432,
  pulse_current_span_a: 2.011, pulse_mean_voltage_v: 3.3196377,
  pulse_mean_current_a: 0.0031803279, eis_age_days: 0.061516204,
  pulse_age_days: 0.055590278, age_soc: 0
}

const mlModels = [
  { id: 'soh', name: 'Capacity-based SOH', endpoint: 'soh/predict', description: 'Estimates KIT-native capacity-based state of health.', target: 'KIT-native SOH (%)', fields: 17 },
  { id: 'multimodal-soh', name: 'Multimodal SOH', endpoint: 'multimodal-soh/predict', description: 'Uses cycling, EIS and pulse measurements.', target: 'KIT-native SOH (%)', fields: 34 },
  { id: 'degradation', name: 'Degradation Forecast', endpoint: 'degradation/predict', description: 'Estimates SOH-point change over the next 50 cycles.', target: 'SOH-point change / 50 cycles', fields: 17 },
  { id: 'rul', name: 'Remaining Useful Life', endpoint: 'rul/predict', description: 'Estimates operational cycles remaining to the 80% retention EOL threshold.', target: 'Remaining cycles', fields: 17 },
  { id: 'operating-anomaly', name: 'Operating Anomaly', endpoint: 'operating-anomaly/score', description: 'Exploratory unsupervised operating-pattern outlier scoring.', target: 'Anomaly score', fields: 7 }
]

function MLIntelligenceLab() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [authenticated, setAuthenticated] = useState(false)
  const [selected, setSelected] = useState('multimodal-soh')
  const [result, setResult] = useState<any>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const model = mlModels.find(item => item.id === selected)!
  const featureNames = selected === 'multimodal-soh'
    ? Object.keys(kitSample).filter(key => key !== 'age_soc')
    : selected === 'operating-anomaly'
      ? ['t_start_deg_c', 't_end_deg_c', 'age_temp', 'age_soc', 'age_chg_rate', 'age_dischg_rate', 'cyc_duration_s']
      : Object.keys(kitSample).slice(0, 17)

  const login = async () => {
    setBusy(true)
    setError('')
    try {
      const csrfResponse = await fetch(`${API}/api/v1/auth/csrf`, { credentials: 'include' })
      if (!csrfResponse.ok) throw new Error('Could not obtain CSRF token. Check backend and CORS.')
      const csrfData = await csrfResponse.json()

      const response = await fetch(`${API}/api/v1/auth/login`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrfData.csrf_token
        },
        body: JSON.stringify({ email, password })
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Login failed.')
      setAuthenticated(true)
      setPassword('')
    } catch (err: any) {
      setError(err.message || 'Unable to connect to API.')
    } finally {
      setBusy(false)
    }
  }

  const predict = async () => {
    setBusy(true)
    setError('')
    setResult(null)
    try {
      const csrfResponse = await fetch(`${API}/api/v1/auth/csrf`, { credentials: 'include' })
      if (!csrfResponse.ok) throw new Error('Could not obtain CSRF token.')
      const csrfData = await csrfResponse.json()

      const features: Record<string, number> = {}
      featureNames.forEach(key => { features[key] = kitSample[key] })

      const response = await fetch(`${API}/api/v1/ml/kit-nmc/${model.endpoint}`, {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrfData.csrf_token
        },
        body: JSON.stringify({ features })
      })
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Prediction request failed.')
      setResult(data)
    } catch (err: any) {
      setError(err.message || 'Prediction failed.')
    } finally {
      setBusy(false)
    }
  }

  const panelStyle: CSSProperties = {
    background: '#101E16',
    border: '1px solid #263D2E',
    borderRadius: 14,
    padding: 22
  }

  return (
    <div style={{ display: 'grid', gap: 20 }}>
      <section className="notice">
        <div className="notice-icon"><Database size={18} /></div>
        <div>
          <strong>Research dataset · KIT NMC/C-SiO</strong>
          <p>Sample observation S04_C00 · 34 multimodal features available.</p>
        </div>
        <span className="notice-tag">RESEARCH MODE</span>
      </section>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(280px,1fr))', gap: 18 }}>
        <section style={panelStyle}>
          <div className="panel-kicker">MODEL SELECTION</div>
          <h3 style={{ color: '#E7F5EB', margin: '8px 0 16px' }}>Choose an ML model</h3>
          <select value={selected} onChange={e => { setSelected(e.target.value); setResult(null) }}
            style={{ width: '100%', padding: 12, background: '#17291E', color: '#E7F5EB', border: '1px solid #34523D', borderRadius: 8 }}>
            {mlModels.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
          <p style={{ color: '#A8BBAE', lineHeight: 1.6, marginTop: 14 }}>{model.description}</p>
          <div style={{ color: '#83D99B', fontSize: 13 }}>Input features: {model.fields} · Target: {model.target}</div>
          <div style={{ marginTop: 18, padding: 12, background: '#17291E', borderRadius: 8, color: '#A8BBAE', fontSize: 13 }}>
            <strong style={{ color: '#E7F5EB' }}>Dataset sample loaded</strong>
            <p style={{ margin: '5px 0 0' }}>Cell S04_C00 · NMC · KIT laboratory observation</p>
          </div>
        </section>

        <section style={panelStyle}>
          <div className="panel-kicker">API AUTHENTICATION</div>
          <h3 style={{ color: '#E7F5EB', margin: '8px 0 16px' }}>Research workspace access</h3>
          {authenticated ? (
            <>
              <div style={{ color: '#83D99B', marginBottom: 14 }}><ShieldCheck size={17} /> API session authenticated</div>
              <p style={{ color: '#A8BBAE', fontSize: 13 }}>Your browser session is ready for model inference.</p>
              <button className="full-button" onClick={() => setAuthenticated(false)}>Lock lab</button>
            </>
          ) : (
            <>
              <input type="email" placeholder="Account email" value={email} onChange={e => setEmail(e.target.value)}
                style={{ boxSizing: 'border-box', width: '100%', padding: 12, marginBottom: 10, background: '#17291E', color: '#E7F5EB', border: '1px solid #34523D', borderRadius: 8 }} />
              <input type="password" placeholder="Account password" value={password}
                onChange={e => setPassword(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') void login() }}
                style={{ boxSizing: 'border-box', width: '100%', padding: 12, marginBottom: 14, background: '#17291E', color: '#E7F5EB', border: '1px solid #34523D', borderRadius: 8 }} />
              <button className="full-button" disabled={busy || !email || !password} onClick={() => void login()}>
                {busy ? 'Connecting...' : 'Authenticate with VoltSense API'}
              </button>
              <p style={{ color: '#82968A', fontSize: 12, marginTop: 10 }}>Credentials are sent to your local API and are not stored in this interface.</p>
            </>
          )}
        </section>
      </div>

      <section style={panelStyle}>
        <div className="panel-kicker">INFERENCE ENGINE</div>
        <h3 style={{ color: '#E7F5EB', margin: '8px 0' }}>Run model prediction</h3>
        <p style={{ color: '#A8BBAE', fontSize: 13 }}>Submit the selected model using the KIT dataset observation.</p>
        <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 12, marginTop: 16 }}>
          <button className="full-button" disabled={!authenticated || busy} onClick={() => void predict()}>
            <Cpu size={17} /> {busy ? 'Running inference...' : 'Run prediction'}
          </button>
          {!authenticated && <span style={{ color: '#D9B879', fontSize: 12 }}>Authenticate before running inference.</span>}
        </div>
        {error && <p style={{ color: '#FF9A91', marginTop: 14 }}>{error}</p>}
        {result && (
          <div style={{ marginTop: 20, padding: 18, background: '#17291E', border: '1px solid #34523D', borderRadius: 10 }}>
            <div className="panel-kicker">MODEL RESPONSE</div>
            <pre style={{ color: '#BFE8C9', whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', fontSize: 13, lineHeight: 1.6 }}>
              {JSON.stringify(result, null, 2)}
            </pre>
          </div>
        )}
      </section>

      <section style={{ ...panelStyle, borderColor: '#6A5730' }}>
        <strong style={{ color: '#E8C985' }}>Research limitations</strong>
        <p style={{ color: '#B7B9A5', fontSize: 13, lineHeight: 1.7, marginBottom: 0 }}>
          These models are research candidates, not production-approved. They use laboratory KIT NMC/C-SiO data; real-world battery-pack generalisation is not established. The anomaly model is not a thermal runaway detector, safety alarm, or protection system.
        </p>
      </section>
    </div>
  )
}
function App() {
  const [active, setActive] = useState('Overview')
  const [range, setRange] = useState(80)
  const [menuOpen, setMenuOpen] = useState(false)

  const estimatedRange = Math.round(340 * range / 100)

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-symbol"><Zap size={23} fill="currentColor" /></div>
          <div>
            <h2>VoltSense<span>.</span></h2>
            <p>BATTERY INTELLIGENCE</p>
          </div>
        </div>

        <div className="workspace-label">WORKSPACE</div>
        <nav className="navigation">
          {navigation.map(item => {
            const Icon = item.icon
            return (
              <button
                key={item.name}
                className={`nav-item ${active === item.name ? 'active' : ''}`}
                onClick={() => {
                  setActive(item.name)
                  setMenuOpen(false)
                }}
              >
                <Icon size={18} />
                <span>{item.name}</span>
                {active === item.name && <span className="nav-indicator" />}
              </button>
            )
          })}
        </nav>

        <div className="sidebar-bottom">
          <div className="system-status">
            <span className="status-dot" />
            <div>
              <strong>Systems operational</strong>
              <small>Demo environment active</small>
            </div>
          </div>
          <button className="nav-item"><Settings size={18} /> Settings</button>
          <button className="nav-item"><CircleHelp size={18} /> Help & support</button>
          <div className="profile">
            <div className="avatar">VS</div>
            <div><strong>VoltSense Admin</strong><small>Research workspace</small></div>
            <ChevronDown size={16} />
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="mobile-menu" onClick={() => setMenuOpen(!menuOpen)}>
            <Menu size={21} />
          </button>
          <div className="breadcrumb">Workspace <ChevronRight size={14} /> <strong>{active}</strong></div>
          <div className="topbar-actions">
            <div className="environment"><span className="status-dot" /> DEMO MODE</div>
            <button className="icon-button"><Search size={18} /></button>
            <button className="icon-button notification"><Bell size={18} /><i /></button>
            <div className="top-avatar">VS</div>
          </div>
        </header>

        <div className="page-content">
          <section className="welcome-row">
            <div>
              <div className="eyebrow"><Sparkles size={14} /> LIVING BATTERY INTELLIGENCE</div>
              <h1>{active === 'Overview' ? 'Battery overview' : active}</h1>
              <p className="subtitle">Monitor, understand and forecast battery performance.</p>
            </div>
            <button className="date-button"><Clock3 size={16} /> Last 12 months <ChevronDown size={15} /></button>
          </section>

          {active === 'ML Intelligence Lab' ? (
            <MLIntelligenceLab />
          ) : (
            <>
          <section className="notice">
            <div className="notice-icon"><Database size={18} /></div>
            <div><strong>Exploration environment</strong><p>Displaying synthetic demonstration data. Estimates are illustrative, not real vehicle diagnostics.</p></div>
            <span className="notice-tag">SYNTHETIC DATA</span>
          </section>

          <section className="metric-grid">
            <div className="metric-card">
              <div className="metric-top"><span>Average battery health</span><Battery size={18} /></div>
              <div className="metric-value">89.7<span>%</span></div>
              <div className="metric-foot positive"><TrendingDown size={14} /> 1.2% degradation <span>Â· 12 months</span></div>
              <div className="mini-progress"><span style={{ width: '89.7%' }} /></div>
            </div>
            <div className="metric-card">
              <div className="metric-top"><span>Estimated fleet range</span><Gauge size={18} /></div>
              <div className="metric-value">1,080 <span>km</span></div>
              <div className="metric-foot positive"><ArrowUpRight size={14} /> Across demo vehicles</div>
              <div className="metric-caption">Combined estimated range</div>
            </div>
            <div className="metric-card">
              <div className="metric-top"><span>Vehicles monitored</span><CarFront size={18} /></div>
              <div className="metric-value">24 <span>units</span></div>
              <div className="metric-foot positive"><Activity size={14} /> Demo fleet connected</div>
              <div className="metric-caption">Across 4 battery categories</div>
            </div>
            <div className="metric-card">
              <div className="metric-top"><span>Attention required</span><ShieldCheck size={18} /></div>
              <div className="metric-value">03 <span>units</span></div>
              <div className="metric-foot warning"><Radio size={14} /> Requires inspection</div>
              <div className="metric-caption">Illustrative anomaly count</div>
            </div>
          </section>

          <section className="dashboard-grid">
            <div className="panel chart-panel">
              <div className="panel-heading">
                <div><div className="panel-kicker">PERFORMANCE HISTORY</div><h3>Battery degradation</h3><p>Illustrative state of health over time</p></div>
                <button className="subtle-button">12 months <ChevronDown size={14} /></button>
              </div>
              <div className="chart-summary"><strong>85.0%</strong><span>Sample battery health</span><span className="chart-legend"><i /> State of health</span></div>
              <div className="chart">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={history} margin={{ top: 12, right: 10, left: -20, bottom: 0 }}>
                    <defs><linearGradient id="healthFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#72C88B" stopOpacity={0.27} /><stop offset="100%" stopColor="#72C88B" stopOpacity={0} /></linearGradient></defs>
                    <CartesianGrid stroke="#23372B" strokeDasharray="3 5" vertical={false} />
                    <XAxis dataKey="month" tick={{ fill: '#82968A', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <YAxis domain={[75, 100]} tick={{ fill: '#82968A', fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ background: '#14251B', border: '1px solid #34523D', borderRadius: 10, color: '#E7F5EB' }} />
                    <Area type="monotone" dataKey="health" stroke="#83D99B" strokeWidth={2.5} fill="url(#healthFill)" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
              <div className="chart-footer"><span><i className="legend-dot" /> Observed sample data</span><span>Illustrative trend only</span></div>
            </div>

            <div className="panel health-panel">
              <div className="panel-heading"><div><div className="panel-kicker">BATTERY PROFILE</div><h3>Health assessment</h3><p>Featured demonstration vehicle</p></div><button className="more-button">â€¢â€¢â€¢</button></div>
              <div className="health-visual">
                <div className="health-ring"><div><strong>94.2<span>%</span></strong><small>STATE OF HEALTH</small></div></div>
              </div>
              <div className="health-details">
                <div><span>Vehicle</span><strong>Tata Nexon EV</strong></div>
                <div><span>Battery chemistry</span><strong>LFP</strong></div>
                <div><span>Estimated capacity</span><strong>35.8 kWh</strong></div>
                <div><span>Temperature</span><strong><Thermometer size={14} /> 29.4Â°C</strong></div>
              </div>
              <button className="full-button" onClick={() => setActive('Battery Intelligence')}>Explore battery profile <ArrowUpRight size={16} /></button>
            </div>
          </section>

          <section className="bottom-grid">
            <div className="panel fleet-panel">
              <div className="panel-heading">
                <div><div className="panel-kicker">FLEET MONITORING</div><h3>Battery inventory</h3><p>Recent synthetic vehicle records</p></div>
                <button className="text-button" onClick={() => setActive('Fleet Intelligence')}>View all <ArrowUpRight size={15} /></button>
              </div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>VEHICLE</th><th>CHEMISTRY</th><th>HEALTH</th><th>RANGE</th><th>STATUS</th></tr></thead>
                  <tbody>{batteries.map(b => <tr key={b.id}><td><strong>{b.model}</strong><small>{b.id}</small></td><td>{b.chemistry}</td><td><strong>{b.health}%</strong></td><td>{b.range} km</td><td><span className={`pill ${b.status === 'Monitor' ? 'monitor' : ''}`}><i /> {b.status}</span></td></tr>)}</tbody>
                </table>
              </div>
            </div>

            <div className="panel range-panel">
              <div className="panel-heading"><div><div className="panel-kicker">RANGE LAB</div><h3>Range simulator</h3><p>Explore charge-level impact</p></div><SlidersHorizontal size={18} /></div>
              <div className="range-number">{estimatedRange}<span> km</span></div>
              <p className="range-description">Illustrative estimated driving range</p>
              <div className="range-track"><span style={{ width: `${range}%` }} /></div>
              <div className="range-scale"><span>0%</span><strong>{range}% charge</strong><span>100%</span></div>
              <input type="range" min="10" max="100" step="5" value={range} onChange={e => setRange(Number(e.target.value))} />
              <div className="range-bottom"><BatteryCharging size={16} /><span>Adjust charge level to simulate range</span></div>
            </div>
          </section>

          <footer className="footer"><span>VoltSense <b>Â·</b> Living Battery Intelligence</span><span><i className="status-dot" /> Demo system operational <b>Â·</b> v0.1.0</span></footer>
            </>
          )}
        </div>
      </main>
    </div>
  )
}

export default App




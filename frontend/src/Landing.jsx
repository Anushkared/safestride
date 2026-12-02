import {useEffect, useRef} from 'react';
import {motion, useReducedMotion} from 'framer-motion';
import {Activity, ArrowUpRight, CircleHelp, Compass, Footprints, MapPin, MoonStar, Radio, Route, ShieldCheck, ShieldPlus, SlidersHorizontal} from 'lucide-react';
import {Link} from 'react-router-dom';
import {Brand, Disclaimer, useApp} from './App';
import {ROUTE_SCORE_MAX, routePoints} from './services';
import nightPhoto from './bengaluru-night-street.jpg';
import metroPhoto from './bengaluru-metro.jpg';
import ambulancePhoto from './bengaluru-ambulance.jpg';

const streets = [
  'M-20 103 116 87 250 100 366 130 670 109', 'M-30 284 112 267 260 295 479 295 683 264',
  'M47-16 61 77 64 194 96 260 76 448', 'M629-10 602 120 592 251 609 465',
  'M166-20 163 46 181 116 173 219 207 265 195 446', 'M355-26 328 91 361 173 358 264 376 350 373 454',
  'M-12 179 108 155 182 175 276 183 347 160 476 151 668 163', 'M-23 345 138 330 277 349 404 378 670 342',
  'M-16 51 166 45 249 57 352 68 454 38 664 56', 'M-20 407 151 397 238 410 374 415 508 395 668 404',
  'M263-20 249 91 258 184 268 295 249 452', 'M494-23 473 94 482 198 472 291 510 394 516 449',
  'M84 87 107 156 122 226 112 267 138 330 151 397', 'M-12 223 122 226 175 218 260 212 356 225 482 225 670 205',
  'M540 25 548 126 540 225 548 292 556 354 551 448', 'M388 15 388 127 421 184 423 285 439 367 447 443',
  'M-24 313 75 305 204 311 263 317 361 315 419 328 553 316 672 307',
  'M-25 135 61 130 166 140 258 134 354 124 472 114 599 112 672 123',
];
const selectedRoute = 'M135 302 129 266 145 220 175 216 209 218 232 176 275 180 326 171 360 123 423 120 472 115 501 90';
const alternativeRoute = 'M135 302 201 312 263 317 358 314 423 329 478 303 482 225 476 151 501 90';

function HeroMap() {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const root = document.documentElement;
    const render = () => {
      const palette = getComputedStyle(root);
      const colour = key => palette.getPropertyValue('--map-' + key).trim();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = 650 * dpr; canvas.height = 440 * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = colour('land'); ctx.fillRect(0, 0, 650, 440);
      ctx.fillStyle = colour('road-edge');
      for (let x = 8; x < 650; x += 12) {
        for (let y = 8; y < 440; y += 12) ctx.fillRect(x, y, 1.5, 1.5);
      }
      ctx.fillStyle = colour('parks');
      for (const shape of ['M18 279 69 270 85 310 71 344 20 352Z','M270 38 326 46 320 91 269 94Z',
        'M379 181 413 191 415 272 378 257Z','M490 231 529 233 538 277 486 282Z','M172 350 209 354 230 392 176 384Z',
        'M514 65 561 70 563 105 529 102Z','M15 14 46 14 48 45 13 44Z','M567 356 598 350 607 394 566 391Z']) ctx.fill(new Path2D(shape));
      ctx.fillStyle = colour('water'); ctx.fill(new Path2D('M0 374 C120 340 176 390 240 369 S345 335 410 346 525 309 650 319 L650 338 C524 335 481 369 411 364 S290 376 243 389 121 362 0 391Z'));
      ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      const roadEdge = colour('road-edge');
      const roadSurface = colour('road');
      for (const [i, road] of streets.entries()) {
        ctx.strokeStyle = roadEdge; ctx.lineWidth = i < 6 ? 16 : 9; ctx.stroke(new Path2D(road));
        ctx.strokeStyle = roadSurface; ctx.lineWidth = i < 6 ? 12 : 6; ctx.stroke(new Path2D(road));
      }
      ctx.fillStyle = colour('label'); ctx.font = '600 10px system-ui';
      ctx.fillText('NORTH QUARTER', 280, 32);
      ctx.fillText('GARDEN DISTRICT', 275, 276);
      ctx.fillText('WEST CAMPUS', 38, 235);
      ctx.fillText('RIVER WALK', 317, 374);
      ctx.strokeStyle = colour('alternate'); ctx.lineWidth = 4; ctx.setLineDash([8, 8]); ctx.stroke(new Path2D(alternativeRoute)); ctx.setLineDash([]);
      ctx.strokeStyle = colour('route-halo'); ctx.lineWidth = 14; ctx.stroke(new Path2D(selectedRoute));
      ctx.strokeStyle = colour('route'); ctx.lineWidth = 8; ctx.stroke(new Path2D(selectedRoute));
      for (const [x, y] of [[135, 302], [501, 90]]) {
        ctx.beginPath();
        ctx.arc(x, y, 17, 0, Math.PI * 2);
        ctx.fillStyle = colour('route-halo');
        ctx.fill();
        ctx.beginPath();
        ctx.arc(x, y, 12, 0, Math.PI * 2);
        ctx.fillStyle = colour('route');
        ctx.fill();
        ctx.beginPath();
        ctx.arc(x, y, 4, 0, Math.PI * 2);
        ctx.fillStyle = colour('route-dot');
        ctx.fill();
      }
      for (const [x,y] of [[210,218],[276,180],[360,123],[425,120]]) {
        ctx.beginPath(); ctx.arc(x,y,3.6,0,Math.PI*2); ctx.fillStyle=colour('route-dot'); ctx.fill();
      }
    };
    render();
    const theme = new MutationObserver(render);
    theme.observe(root,{attributes:true,attributeFilter:['data-theme']});
    return () => theme.disconnect();
  }, []);
  return <div className="hero-map" aria-label="Illustrative map showing two walking alternatives">
    <canvas ref={ref} role="img" aria-label="A solid rose route and a dashed alternative across an illustrative neighbourhood" />
    <svg className="hero-route-overlay" viewBox="0 0 650 440" aria-hidden="true" focusable="false">
      <path className="route-flow" d={selectedRoute} fill="none" stroke="var(--map-route-halo)" strokeWidth="3" strokeLinecap="round" />
    </svg>
    <div className="map-top"><span><Compass size={15}/> Route preview</span><span>ILLUSTRATIVE</span></div>
    <div className="map-marker north"><MapPin size={18} /><span>Cedar Metro</span></div>
    <div className="map-marker south"><MapPin size={18} /><span>Juniper Library</span></div>
    <div className="map-preview-card"><span className="preview-icon"><ShieldCheck size={23} /></span><div><strong>Safety-prioritised</strong><small>More mapped lighting · Example</small></div><span className="mini-score">{routePoints(86)}<span>/{ROUTE_SCORE_MAX}</span></span></div>
    <div className="map-caption"><span><i></i> Selected route</span><span><i></i> Alternative route</span></div>
  </div>;
}

const features = [
  [MoonStar, 'Night Safety Mode', 'Give mapped lighting and nearby emergency facilities more weight when planning an evening walk.', nightPhoto],
  [SlidersHorizontal, 'Compare routes', 'See the trade-off between walking distance and available evidence. Set a maximum detour that works for you.', metroPhoto],
  [ShieldPlus, 'Emergency assistance', 'Keep India’s 112 number and mapped hospitals and police stations within reach.', ambulancePhoto],
];
const faqs = [
  ['What does a route score mean?', 'It summarises observed conditions using a weighted heuristic. Coverage and confidence show how much evidence contributed. Conditions can change and scores cannot guarantee personal safety.'],
  ['Can I use SafeStride without an account?', 'Yes. As a guest, saved routes and preferences belong to your browser session. Precise search history is off until you enable it.'],
  ['Why are some indicators unavailable?', 'Map tags, reliable historical records and measured activity can be incomplete. SafeStride preserves unknown values and lowers confidence when evidence is sparse.'],
  ['Does location sharing track me?', 'You choose when to share a route summary and whether to include a location snapshot. The app never tracks a walk in the background.'],
];

export default function Landing() {
  const reduce = useReducedMotion();
  const {account} = useApp();
  return <main id="main" className="landing">
    <section className="hero-backdrop">
      <div className="hero section-width">
        <div className="hero-copy">
          <div className="eyebrow"><span></span> PEDESTRIAN ROUTE PLANNER</div>
          <h1>Your Safety<br/>Matters.<br/><em>Every Step.</em></h1>
          <p>Plan a walk, bicycle ride, motorbike trip or cab journey. Compare travel times, find shops along the route, and review mapped safety evidence when walking.</p>
          <div className="hero-actions">
            <Link className="button primary" to="/routes"><Route size={19}/> Explore Safe Routes</Link>
            <Link className="button outline" to="/account">{account ? 'Account' : 'Log in'}</Link>
          </div>
        </div>
        <motion.div className="hero-visual" initial={reduce ? false : {opacity:0, y:12}} animate={{opacity:1, y:0}} transition={{duration:.55}}>
          <HeroMap />
          <div className="hero-map-footer"><span><Footprints size={17}/> Walking and road routes</span><span><Activity size={17}/> Evidence-aware walking routes</span></div>
        </motion.div>
      </div>
    </section>
    <section id="how" className="how-section"><div className="section-width">
      <div className="section-intro"><div><div className="eyebrow">THE WALKING WORKFLOW</div><h2>Plan the walk ahead.</h2></div><p>A shorter walk can have less documented lighting or fewer mapped pedestrian facilities. See those differences before choosing a route.</p></div>
      <div className="feature-grid">
        {[[MapPin,'Set your journey','Search for two places, pick points on the map or use your current location.'],
          [Route,'Compare walking routes','Review distance, walking time and comparable evidence for the available alternatives.'],
          [ShieldCheck,'Read the route evidence','See where lighting is documented, what is missing and how much confidence the indicators support.']].map(([Icon,title,copy]) =>
          <article className="feature" key={title}><span className="feature-icon"><Icon size={23}/></span><h3>{title}</h3><p>{copy}</p></article>)}
      </div>
    </div></section>
    <section id="features" className="section-width features-section"><div className="eyebrow">SAFETY FEATURES</div><h2>More context at street level.</h2>
      <div className="feature-grid">
        {features.map(([Icon, title, copy, photo]) => (
          <article className="feature feature-with-photo" key={title}>
            <img className="feature-photo" src={photo} alt="" loading="lazy" decoding="async" />
            <div className="feature-content">
              <span className="feature-icon"><Icon size={22}/></span>
              <h3>{title}</h3>
              <p>{copy}</p>
            </div>
          </article>
        ))}
      </div>
      <Link className="inline-link" to="/emergency"><Radio size={17}/> Open emergency assistance <ArrowUpRight size={16}/></Link>
    </section>
    <section className="section-width lower-section">
      <div className="privacy-card"><ShieldCheck size={30}/><h2>See the source.<br/>Control what you share.</h2><p>SafeStride shows the source and timestamp for the evidence it uses. Search history is opt-in and location sharing is a one-time choice.</p><Link to="/about" className="inline-link">Read about data and privacy <ArrowUpRight size={16}/></Link></div>
      <div><div className="eyebrow"><CircleHelp size={16}/> FREQUENTLY ASKED QUESTIONS</div><h2>Before you head out.</h2>{faqs.map(([question,answer]) => <details key={question}><summary>{question}</summary><p>{answer}</p></details>)}</div>
    </section>
    <footer className="site-footer">
      <div className="section-width footer-inner"><div><Brand/><p>Team Merge Conflicts</p></div><Disclaimer/><div className="footer-links"><Link to="/routes">Explore Routes</Link><Link to="/about">Data and privacy</Link><Link to="/emergency">Emergency Assistance</Link></div></div>
      <p className="section-width photo-credits">
        Photography · <a href="https://commons.wikimedia.org/wiki/File:Bangalore_street_at_night.jpg">Bengaluru at night</a> by Subhashish Panigrahi (<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>) · <a href="https://commons.wikimedia.org/wiki/File:Aerial_view_from_Barton_Centre,_MG_Road,_Bangalore_(2024)_01.jpg">MG Road metro</a> by Gpkp (<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>) · <a href="https://commons.wikimedia.org/wiki/File:Tempo_Trax_ambulance.jpg">Bengaluru ambulance</a> by Peter Richmond (<a href="https://creativecommons.org/licenses/by/2.0/">CC BY 2.0</a>). Photos are cropped or resized for display.
      </p>
    </footer>
  </main>;
}

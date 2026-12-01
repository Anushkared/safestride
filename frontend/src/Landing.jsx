import {useEffect, useRef} from 'react';
import {motion, useReducedMotion} from 'framer-motion';
import {Activity, ArrowUpRight, CircleHelp, Compass, Footprints, MapPin, MoonStar, Radio, Route, ShieldCheck, ShieldPlus, SlidersHorizontal} from 'lucide-react';
import {Link} from 'react-router-dom';
import {Brand, Disclaimer} from './App';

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
const greenRoute = 'M135 302 129 266 145 220 175 216 209 218 232 176 275 180 326 171 360 123 423 120 472 115 501 90';
const grayRoute = 'M135 302 201 312 263 317 358 314 423 329 478 303 482 225 476 151 501 90';

function HeroMap() {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const render = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = 650 * dpr; canvas.height = 440 * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.fillStyle = '#e7efea'; ctx.fillRect(0, 0, 650, 440);
      ctx.fillStyle = '#d5e6d8';
      for (const shape of ['M18 279 69 270 85 310 71 344 20 352Z','M270 38 326 46 320 91 269 94Z',
        'M379 181 413 191 415 272 378 257Z','M490 231 529 233 538 277 486 282Z','M172 350 209 354 230 392 176 384Z',
        'M514 65 561 70 563 105 529 102Z','M15 14 46 14 48 45 13 44Z','M567 356 598 350 607 394 566 391Z']) ctx.fill(new Path2D(shape));
      ctx.fillStyle = '#cce5e3'; ctx.fill(new Path2D('M0 374 C120 340 176 390 240 369 S345 335 410 346 525 309 650 319 L650 338 C524 335 481 369 411 364 S290 376 243 389 121 362 0 391Z'));
      ctx.lineJoin = 'round'; ctx.lineCap = 'round';
      for (const [i, road] of streets.entries()) {
        ctx.strokeStyle = '#d3dfd8'; ctx.lineWidth = i < 6 ? 16 : 9; ctx.stroke(new Path2D(road));
        ctx.strokeStyle = '#f7faf6'; ctx.lineWidth = i < 6 ? 12 : 6; ctx.stroke(new Path2D(road));
      }
      ctx.fillStyle = '#61776f'; ctx.font = '600 10px system-ui';
      ctx.fillText('NORTH QUARTER', 280, 32);
      ctx.fillText('GARDEN DISTRICT', 275, 276);
      ctx.fillText('WEST CAMPUS', 38, 235);
      ctx.fillText('RIVER WALK', 317, 374);
      ctx.strokeStyle = '#708b94'; ctx.lineWidth = 4; ctx.setLineDash([8, 8]); ctx.stroke(new Path2D(grayRoute)); ctx.setLineDash([]);
      ctx.strokeStyle = '#f6fffa'; ctx.lineWidth = 14; ctx.stroke(new Path2D(greenRoute));
      ctx.strokeStyle = '#099d86'; ctx.lineWidth = 8; ctx.stroke(new Path2D(greenRoute));
      for (const [x,y] of [[135,302],[501,90]]) {
        ctx.beginPath(); ctx.arc(x,y,12,0,Math.PI*2); ctx.fillStyle='#087d6d'; ctx.fill();
        ctx.beginPath(); ctx.arc(x,y,4,0,Math.PI*2); ctx.fillStyle='#fff'; ctx.fill();
      }
      for (const [x,y] of [[210,218],[276,180],[360,123],[425,120]]) {
        ctx.beginPath(); ctx.arc(x,y,3.6,0,Math.PI*2); ctx.fillStyle='#c5fff0'; ctx.fill();
      }
    };
    render();
  }, []);
  return <div className="hero-map" aria-label="Illustrative map showing two walking alternatives">
    <canvas ref={ref} role="img" aria-label="A teal route and a dashed grey alternative across an illustrative neighbourhood" />
    <div className="map-top"><span><Compass size={15}/> Route preview</span><span>ILLUSTRATIVE</span></div>
    <div className="map-marker north"><MapPin size={18} /><span>Cedar Metro</span></div>
    <div className="map-marker south"><MapPin size={18} /><span>Juniper Library</span></div>
    <div className="map-preview-card"><span className="preview-icon"><ShieldCheck size={23} /></span><div><strong>Safety-prioritised</strong><small>More mapped lighting · Example</small></div><span className="mini-score">86<span>/100</span></span></div>
    <div className="map-caption"><span><i></i> Selected route</span><span><i></i> Alternative route</span></div>
  </div>;
}

const features = [
  [MoonStar, 'Night Safety Mode', 'Give mapped lighting and nearby emergency facilities more weight when planning an evening walk.'],
  [SlidersHorizontal, 'Compare routes', 'See the trade-off between walking distance and available evidence. Set a maximum detour that works for you.'],
  [ShieldPlus, 'Emergency assistance', 'Keep India’s 112 number and mapped hospitals and police stations within reach.'],
];
const faqs = [
  ['What does a route score mean?', 'It summarises observed conditions using a weighted heuristic. Coverage and confidence show how much evidence contributed. Conditions can change and scores cannot guarantee personal safety.'],
  ['Can I use SafeStride without an account?', 'Yes. Saved routes and preferences are associated with an anonymous browser session. Precise search history is off until you enable it.'],
  ['Why are some indicators unavailable?', 'Map tags, reliable historical records and measured activity can be incomplete. SafeStride preserves unknown values and lowers confidence when evidence is sparse.'],
  ['Does location sharing track me?', 'You choose when to share a route summary and whether to include a location snapshot. The app never tracks a walk in the background.'],
];

export default function Landing() {
  const reduce = useReducedMotion();
  return <main id="main" className="landing">
    <section className="hero section-width">
      <div className="hero-copy"><div className="eyebrow"><span></span> PEDESTRIAN ROUTE PLANNER</div>
        <h1>Your Safety<br/>Matters.<br/><em>Every Step.</em></h1>
        <p>Discover walking routes that consider more than distance. SafeStride analyses available lighting, pedestrian infrastructure, emergency facilities and environmental information to help you make informed walking decisions.</p>
        <div className="hero-actions"><Link className="button primary" to="/routes"><Route size={19}/> Explore Safe Routes</Link><Link className="button outline" to="/routes">Get Started</Link></div>
      </div>
      <motion.div className="hero-visual" initial={reduce ? false : {opacity:0, y:12}} animate={{opacity:1, y:0}} transition={{duration:.55}}>
        <HeroMap />
        <div className="hero-map-footer"><span><Footprints size={17}/> Walking directions</span><span><Activity size={17}/> Evidence-aware routing</span></div>
      </motion.div>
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
      <div className="feature-grid">{features.map(([Icon,title,copy]) => <article className="feature bordered" key={title}><span className="feature-icon"><Icon size={22}/></span><h3>{title}</h3><p>{copy}</p></article>)}</div>
      <Link className="inline-link" to="/emergency"><Radio size={17}/> Open emergency assistance <ArrowUpRight size={16}/></Link>
    </section>
    <section className="section-width lower-section">
      <div className="privacy-card"><ShieldCheck size={30}/><h2>See the source.<br/>Control what you share.</h2><p>SafeStride shows the source and timestamp for the evidence it uses. Search history is opt-in and location sharing is a one-time choice.</p><Link to="/about" className="inline-link">Read about data and privacy <ArrowUpRight size={16}/></Link></div>
      <div><div className="eyebrow"><CircleHelp size={16}/> FREQUENTLY ASKED QUESTIONS</div><h2>Before you head out.</h2>{faqs.map(([question,answer]) => <details key={question}><summary>{question}</summary><p>{answer}</p></details>)}</div>
    </section>
    <footer className="site-footer"><div className="section-width footer-inner"><div><Brand/><p>Team Merge Conflicts</p></div><Disclaimer/><div className="footer-links"><Link to="/routes">Explore Routes</Link><Link to="/about">Data and privacy</Link><Link to="/emergency">Emergency Assistance</Link></div></div></footer>
  </main>;
}

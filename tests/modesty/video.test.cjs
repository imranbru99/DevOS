// Exercise the real content-script video handlers without loading ML models.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
require('../../components/modesty/extension/rules.js');
const noop = () => {};
class Observer { observe() {} unobserve() {} }
const ctx = {
  ModestyRules: global.ModestyRules, console, WeakRef,
  performance: {now: () => 1000}, innerWidth: 1200, innerHeight: 800,
  setInterval: noop, setTimeout: noop, clearTimeout: noop,
  ResizeObserver: Observer, MutationObserver: Observer,
  chrome: {storage: {onChanged: {addListener: noop}}, runtime: {onMessage: {addListener(fn) { ctx.videoListener = fn; }}, sendMessage: async () => null}},
  document: {hidden: false, addEventListener: noop, querySelectorAll: () => [],
    documentElement: {setAttribute: noop, removeAttribute: noop}},
};
ctx.window = {addEventListener: noop};
vm.createContext(ctx);
let source = fs.readFileSync(require.resolve('../../components/modesty/extension/content.js'), 'utf8');
source = source.slice(0, source.indexOf('  // ------------------------------------------------------------ start')) +
  'globalThis.testVideo = {trackVideo, applyResult, redecideAll, info, sampleVideo, pixelsFrom, setSettings: s => settings = s};})();';
vm.runInContext(source, ctx);
const api = ctx.testVideo;
function video() {
  const handlers = {}, props = {}, attrs = {};
  return {tagName: 'VIDEO', isConnected: true, readyState: 0, poster: '', handlers,
    addEventListener: (name, fn) => handlers[name] = fn,
    setAttribute: (k, v) => attrs[k] = v, removeAttribute: k => delete attrs[k],
    style: {getPropertyValue: k => props[k] || '', getPropertyPriority: () => '',
      setProperty: (k, v) => props[k] = v, removeProperty: k => delete props[k]},
    getBoundingClientRect: () => ({top: 0, left: 0, right: 400, bottom: 600}),
  };
}
const normal = global.ModestyRules.effectiveSettings({}, {});
const v = video();
api.setSettings(normal);
api.trackVideo(v);
api.applyResult(v, {ok: true, faces: [{score: .99, gender: 'female', genderProbability: .99, age: 30, w: 80, h: 80}]});
assert.equal(api.info.get(v).lockedBlur, true);
v.handlers.seeked();
assert.equal(api.info.get(v).blurred, true, 'seeking preserves confirmed blur');
api.applyResult(v, {ok: false});
assert.equal(api.info.get(v).blurred, true, 'later failure preserves confirmed blur');
v.handlers.loadstart();
assert.equal(api.info.get(v).lockedBlur, false, 'a new clip resets the old decision');
api.setSettings({...normal, shieldVideos: true});
api.redecideAll();
assert.equal(api.info.get(v).blurred, true, 'strict mode covers existing unclassified videos');
const pending = video();
api.trackVideo(pending);
assert.equal(api.info.get(pending).blurred, true, 'strict mode covers a video before frames load');
api.applyResult(pending, {ok: false});
assert.equal(api.info.get(pending).blurred, true, 'strict mode remains on after detector failure');
api.setSettings(normal);
api.redecideAll();
assert.equal(api.info.get(pending).blurred, false, 'turning strict mode off restores an unclassified video');
console.log('PASS video seeking, source changes, strict protection and restoration');

// Canvas failures must fall back to capture, and capture errors must be visible.
async function readFailureTest() {
  const broken = video();
  broken.readyState = 2;
  broken.videoWidth = 360;
  broken.videoHeight = 640;
  let captures = 0;
  ctx.document.createElement = () => ({getContext: () => ({drawImage() {throw new Error('unreadable video');}})});
  ctx.requestAnimationFrame = fn => fn();
  ctx.window.getComputedStyle = () => ({display: 'block', visibility: 'visible', opacity: '1'});
  ctx.chrome.runtime.sendMessage = async msg => {
    if (msg.type === 'capture-region') { captures++; return {ok: false, error: 'capture permission denied'}; }
    return null;
  };
  api.trackVideo(broken);
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(captures, 1, 'drawImage errors must not bypass screen capture');
  assert.equal(api.info.get(broken).result.error, 'capture permission denied');
  assert.equal(api.info.get(broken).samples, 1);
  ctx.document.querySelectorAll = () => [broken];
  let report;
  ctx.videoListener({type: 'video-status'}, {}, r => report = r);
  assert.equal(report.videos[0].state, 'read/detector error');
  assert.equal(report.videos[0].path, 'screen capture');
  assert.equal(report.videos[0].error, 'capture permission denied');
  console.log('PASS failed canvas falls back to capture and reports the actual error');
}

// A close-up in one area must not stop detection of a small inset elsewhere.
const html = fs.readFileSync(require.resolve('../../components/modesty/extension/vision-host.html'), 'utf8');
const detectFaces = html.slice(html.indexOf('function detectFaces('), html.indexOf('const ready ='));
let scans = 0;
const vision = {ModestyRules: global.ModestyRules, document: {createElement: () => ({getContext: () => ({drawImage() {}})})},
  detector: {detect: () => { scans++; return {detections: [{boundingBox: {originX: 10, originY: 10, width: 100, height: 180}, categories: [{score: .9}]}]}; }}};
vm.createContext(vision);
vm.runInContext(detectFaces + '\ndetectFaces({width: 360, height: 640});', vision);
assert.equal(scans, 1 + global.ModestyRules.faceTiles(360, 640).length);
console.log('PASS close-up detection does not skip inset crops');

// Flooding the worker with video frames must not build an unbounded ML queue.
async function workerTest() {
  let listener;
  const jobs = [];
  const worker = {console, ModestyRules: global.ModestyRules, importScripts() {},
    chrome: {tabs: {onRemoved: {addListener() {}}, onUpdated: {addListener() {}}}, runtime: {
      onMessage: {addListener(fn) { listener = fn; }},
      onStartup: {addListener() {}}, onInstalled: {addListener() {}},
      getURL: p => p, getContexts: async () => [{}],
      sendMessage: () => new Promise(resolve => jobs.push(resolve)),
    }}};
  vm.createContext(worker);
  vm.runInContext(fs.readFileSync(require.resolve('../../components/modesty/extension/background.js'), 'utf8'), worker);
  const replies = [];
  listener({type: 'detect-pixels', dataUrl: 'frame1'}, {}, r => replies.push(r));
  listener({type: 'detect-pixels', dataUrl: 'frame2'}, {}, r => replies.push(r));
  listener({type: 'detect-pixels', dataUrl: 'frame3'}, {}, r => replies.push(r));
  assert.equal(replies[0].error, 'detector busy');
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(jobs.length, 2);
  jobs.splice(0).forEach(resolve => resolve({ok: true, faces: []}));
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(listener({type: 'detect-pixels', dataUrl: 'frame4'}, {}, () => {}), true);
  await new Promise(resolve => setImmediate(resolve));
  jobs.forEach(resolve => resolve({ok: true, faces: []}));
  console.log('PASS worker backpressure and slot release');
}
async function captureRateTest() {
  let clock = 0;
  const starts = [];
  const capture = {Date: {now: () => clock}, setTimeout: (fn, ms) => {clock += ms; fn();},
    cropVisibleTab: async () => {starts.push(clock); return {ok: true};}};
  vm.createContext(capture);
  const background = fs.readFileSync(require.resolve('../../components/modesty/extension/background.js'), 'utf8');
  vm.runInContext(background.slice(background.indexOf('let captureChain ='), background.indexOf('async function cropVisibleTab')) +
    '\nglobalThis.captureRegion = captureRegion;', capture);
  const first = capture.captureRegion({}, {});
  const second = capture.captureRegion({}, {});
  await assert.rejects(capture.captureRegion({}, {}), /capture busy/);
  await Promise.all([first, second]);
  await capture.captureRegion({}, {});
  assert.deepEqual(starts, [0, 550, 1100]);
  console.log('PASS capture rate limit, bounded queue and slot release');
}
Promise.all([workerTest(), readFailureTest(), captureRateTest()])
  .catch(error => { console.error(error); process.exitCode = 1; });

// Pixel-level appearance heuristics: B&W bearded men, clean-shaven men,
// animals, and text graphics must not trigger false headCovered/adult-woman hits.
(function appearancePixelTests() {
  const offscreen = fs.readFileSync(require.resolve('../../components/modesty/extension/offscreen.js'), 'utf8');
  const snippet = offscreen.slice(offscreen.indexOf('function ycbcrSkin('), offscreen.indexOf('function clipBox('));
  const sandbox = {};
  vm.createContext(sandbox);
  vm.runInContext(snippet + '\nglobalThis.describeAppearance = describeAppearance;', sandbox);
  const describe = sandbox.describeAppearance;

  function makeCanvas(w, h, r, g, b) {
    const data = new Uint8ClampedArray(w * h * 4);
    for (let i = 0; i < data.length; i += 4) { data[i] = r; data[i + 1] = g; data[i + 2] = b; data[i + 3] = 255; }
    return data;
  }
  function fillRect(data, w, h, x0, y0, rw, rh, r, g, b) {
    for (let y = Math.max(0, Math.floor(y0)); y < Math.min(h, Math.ceil(y0 + rh)); y++) {
      for (let x = Math.max(0, Math.floor(x0)); x < Math.min(w, Math.ceil(x0 + rw)); x++) {
        const i = (y * w + x) * 4;
        data[i] = r; data[i + 1] = g; data[i + 2] = b; data[i + 3] = 255;
      }
    }
  }

  const face = { x: 80, y: 60, w: 60, h: 60 };

  // 1. B&W bearded man on dark/grey video frame (like a B&W reaction reel).
  const bwMan = makeCanvas(240, 240, 60, 60, 60);
  fillRect(bwMan, 240, 240, 80, 60, 60, 42, 150, 150, 150); // lit B&W face/cheeks
  fillRect(bwMan, 240, 240, 80, 100, 60, 22, 28, 28, 28);   // dark beard on chin
  const bwLook = describe(bwMan, 240, 240, face);
  assert.equal(bwLook.isGrayscale, true);
  assert.equal(bwLook.bearded, true, 'B&W bearded man must be detected as bearded');
  assert.equal(bwLook.headCovered, false, 'B&W footage must not set headCovered');

  // 2. Clean-shaven man in color against a grey wall wearing a white shirt.
  const man = makeCanvas(240, 240, 75, 85, 95);
  fillRect(man, 240, 240, 80, 60, 60, 60, 205, 155, 125);   // skin face
  fillRect(man, 240, 240, 60, 122, 100, 90, 235, 235, 235); // white shirt
  const manLook = describe(man, 240, 240, face);
  assert.equal(manLook.headCovered, false, 'clean-shaven man on wall must not set headCovered');
  assert.equal(manLook.nonSkinColor, false);
  assert.equal(manLook.textLike, false);

  // 3. Animal / foliage color false positive (grey elephant on green background).
  const animal = makeCanvas(240, 240, 70, 115, 75);
  fillRect(animal, 240, 240, 80, 60, 60, 60, 95, 105, 118); // cool grey elephant hide
  const animalLook = describe(animal, 240, 240, face);
  assert.equal(animalLook.nonSkinColor, true, 'non-skin colored animal box must be rejected');
  assert.equal(animalLook.headCovered, false);

  // 4. White text on black background quote card.
  const textCard = makeCanvas(240, 240, 8, 8, 8);
  for (let row = 66; row < 114; row += 10) fillRect(textCard, 240, 240, 86, row, 48, 3, 248, 248, 248);
  const textLook = describe(textCard, 240, 240, face);
  assert.equal(textLook.textLike, true, 'high-contrast text card must be detected as textLike');
  assert.equal(textLook.headCovered, false);

  // 5. Color woman wearing a consistent teal hijab wrapping both sides and neck.
  const hijab = makeCanvas(240, 240, 210, 210, 210);
  fillRect(hijab, 240, 240, 56, 48, 108, 120, 35, 105, 115); // teal hijab wrap around sides & neck
  fillRect(hijab, 240, 240, 80, 60, 60, 60, 205, 155, 125);  // skin face inside hijab
  const hijabLook = describe(hijab, 240, 240, face);
  assert.equal(hijabLook.headCovered, true, 'consistent hijab wrap around skin face must set headCovered');
  assert.equal(hijabLook.bearded, false);
  assert.equal(hijabLook.nonSkinColor, false);
  assert.equal(hijabLook.textLike, false);

  console.log('PASS pixel appearance checks (B&W beard, clean-shaven man, animal, text card, hijab)');
})();

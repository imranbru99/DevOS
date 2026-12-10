/* Pure rule/geometry regression tests, runnable in a browser or Node. */
'use strict';
(function () {
  const R = ModestyRules, out = []; let failed = 0, passed = 0;
  function eq(name, got, want) {
    const ok = JSON.stringify(got) === JSON.stringify(want); ok ? passed++ : failed++;
    out.push((ok ? 'ok ' : 'FAIL ') + name + (ok ? '' : ` got=${JSON.stringify(got)} want=${JSON.stringify(want)}`));
  }
  const S = (m, l) => R.effectiveSettings(m, l);
  const F = (gender, p, extra) => Object.assign({ score: .95, gender, genderProbability: p, age: 30, x: 10, y: 10, w: 80, h: 80 }, extra || {});
  const P = (faceIndex, extra) => Object.assign({ faceIndex, mask: 'mask', blurLayer: 'layer' }, extra || {});
  const D = (faces, people) => ({ ok: true, width: 300, height: 400, fullBlur: 'full', faces, people: people || [] });
  const women = S({}, {}), people = S({}, { mode: 'people' });
  eq('default adult women threshold', women.femaleThreshold, .68);
  eq('adult woman body selected', R.decide(D([F('female', .95)]), women).blur, true);
  eq('male body stays clear', R.decide(D([F('male', .95)]), women).blur, false);
  eq('uncertain classification stays clear', R.decide(D([F('male', .6)]), women).blur, false);
  eq('child stays clear', R.decide(D([F('female', .95, { age: 17 })]), women).blur, false);
  eq('missing age stays clear', R.decide(D([F('female', .95, { age: undefined })]), women).blur, false);
  eq('adult boundary', R.decide(D([F('female', .95, { age: 18 })]), women).blur, true);
  eq('weak face ignored', R.decide(D([F('female', .99, { score: .2 })]), women).blur, false);
  eq('weak face with covered head stays clear', R.decide(D([F('female', .9, { score: .47, headCovered: true })]), women).blur, false);
  eq('open face just under the score stays clear', R.decide(D([F('female', .99, { score: .52 })]), women).blur, false);
  eq('text image false-positive face stays clear', R.decide(D([F('female', .99, { textLike: true })]), women).blur, false);
  eq('animal or non-skin false-positive face stays clear', R.decide(D([F('female', .99, { nonSkinColor: true })]), women).blur, false);
  eq('text image stays clear even in people mode', R.decide(D([F('female', .99, { textLike: true })]), people).blur, false);
  eq('animal or non-skin stays clear even in people mode', R.decide(D([F('female', .99, { nonSkinColor: true })]), people).blur, false);
  eq('small uncertain face ignored', R.decide(D([F('female', .99, { w: 12 })]), women).blur, false);
  eq('a girl face blurs the whole image', R.decide(D([F('female', .99)]), women).regions.map((r) => r.full), [true]);
  eq('a girl face without a blur bitmap still blurs the whole element', R.decide({ ok: true, faces: [F('female', .99)] }, women).blur, true);
  eq('a girl face without a blur bitmap does not invent a mask', R.decide({ ok: true, faces: [F('female', .99)] }, women).regions, []);
  eq('unmatched body stays clear in women mode', R.decide(D([], [P(-1)]), women).blur, false);
  eq('low-skin unmatched body stays clear', R.decide(D([], [P(-1, { skinRatio: .08 })]), women).blur, false);
  eq('skin with no girl stays clear',
    R.decide(D([], [P(-1, { skinRatio: .25 })]), women).blur, false);
  eq('skin crop without a girl stays clear',
    R.decide(D([], [P(-1, { skinRatio: .16 })]), women).blur, false);
  eq('a photo that contains a girl blurs as a whole',
    R.decide(D([F('female', .95, { y: 20 })], [P(-1, { skinRatio: .25, torsoY: 160 })]), women).regions[0].full, true);
  eq('people mode does not blur a photo with no face', R.decide(D([], [P(-1)]), people).blur, false);
  eq('failed detection leaves text readable', R.decide({ ok: false }, women).blur, false);
  eq('missing detection has no whole-image fallback', R.decide(null, women).regions, []);
  const group = D([F('male', .99), F('female', .95), F('female', .99, { age: 12 })]);
  eq('a photo with a girl blurs once, as the whole image', R.decide(group, women).regions.length, 1);
  eq('a man-only photo stays clear', R.decide(D([F('male', .99)]), women).blur, false);
  eq('people mode blurs the whole photo when any face is real', R.decide(group, people).regions.length, 1);
  eq('disabled has no masks', R.decide(group, S({}, { enabled: false })).regions, []);
  const locked = S({ locked: true }, { enabled: false, mode: 'people', femaleThreshold: .9 });
  eq('lock stays enabled', locked.enabled, true);
  eq('lock can select people', locked.mode, 'people');
  eq('lock cannot raise threshold', locked.femaleThreshold, .68);
  eq('torso fallback matches face above shoulders', R.matchFaceByTorso({
    keypoints: [
      { part: 'leftShoulder', score: .9, position: { x: 100, y: 120 } },
      { part: 'rightShoulder', score: .9, position: { x: 160, y: 120 } },
    ],
  }, [F('female', .99, { x: 110, y: 20, w: 40, h: 50 })]), 0);
  eq('lock cannot weaken people mode', S({ locked: true, mode: 'people' }, { mode: 'women' }).mode, 'people');
  eq('old broad threshold cannot select uncertain men', R.decide(D([F('male', .6)]), S({ femaleThreshold: .35 }, {})).blur, false);
  eq('no body in text image', R.decide(D([], []), women).regions, []);
  const faces = [F('male', .99), F('female', .99, { x: 150 })];
  const pose = { keypoints: [{ part: 'nose', score: .9, position: { x: 190, y: 50 } }] };
  eq('pose matches its own face', R.matchFace(pose, faces), 1);
  eq('already assigned face is not reused', R.matchFace(pose, faces, new Set([1])), -1);
  eq('body with no face anchors stays unmatched', R.matchFace({ keypoints: [] }, faces), -1);
  eq('confident adult male never blurs even with headCovered',
    R.decide(D([F('male', .8, { headCovered: true, bearded: false })]), women).blur, false);
  eq('uncertain hijab adult woman still blurs',
    R.decide(D([F('male', .55, { headCovered: true, bearded: false })]), women).blur, true);
  eq('covered child stays clear',
    R.decide(D([F('female', .9, { age: 14, headCovered: true })]), women).blur, false);
  eq('bearded covered man stays clear',
    R.decide(D([F('male', .9, { headCovered: true, bearded: true })]), women).blur, false);
  eq('tiny face misread as a child is selected when female confidence is high and clothed',
    R.decide(D([F('female', .72, { age: 9, w: 25, h: 25, score: .75, clothedAdult: true, x: 120, y: 170 })],
      [P(0, { skinRatio: .05, cx: 130, bw: 90 })]), women).blur, true);
  eq('tiny noisy face with borderline female score stays clear',
    R.decide(D([F('female', .56, { age: 9, w: 25, h: 25, score: .60, clothedAdult: true, x: 120, y: 170 })]), women).blur, false);
  eq('close-up child stays clear even with a clothing flag',
    R.decide(D([F('female', .95, { age: 12, w: 80, h: 80, clothedAdult: true })]), women).blur, false);
  eq('a woman in a video frame still blurs when age is misread',
    R.decide(D([F('female', .75, { age: 9, w: 64, h: 70, score: .8, frameH: 720, frameW: 360 })]), women).blur, true);
  eq('weak female guess in a video frame stays clear',
    R.decide(D([F('female', .55, { age: 9, w: 64, h: 70, score: .60, frameH: 720, frameW: 360 })]), women).blur, false);
  eq('a video-frame woman blurs the whole frame',
    R.decide(D([F('female', .75, { age: 9, w: 64, h: 70, score: .8, frameH: 720 })]), women).regions.map((r) => r.full), [true]);
  eq('a close-up child in a tall frame stays clear',
    R.decide(D([F('female', .95, { age: 11, w: 150, h: 170, frameH: 500, clothedAdult: true })]), women).blur, false);
  eq('a man in a video frame stays clear',
    R.decide(D([F('male', .92, { age: 28, w: 64, h: 70, frameH: 720 })]), women).blur, false);
  eq('confident male in a video frame stays clear even with headCovered',
    R.decide(D([F('male', .8, { age: 10, w: 50, h: 54, score: .7, headCovered: true, frameH: 640 })]), women).blur, false);
  eq('borderline hijab woman in a video frame blurs when age is misread',
    R.decide(D([F('male', .52, { age: 10, w: 50, h: 54, score: .7, headCovered: true, frameH: 640 })]), women).blur, true);
  eq('bearded man in a video frame stays clear',
    R.decide(D([F('male', .4, { age: 40, w: 64, h: 70, frameH: 720, bearded: true })]), women).blur, false);
  const portraitTiles = R.faceTiles(360, 640);
  eq('full-body frame is scanned in overlapping tiles', portraitTiles.length >= 4, true);
  eq('tiles stay inside the video frame', portraitTiles.every((t) => t.x >= 0 && t.y >= 0 && t.x + t.w <= 360 && t.y + t.h <= 640 && t.w >= 96 && t.h >= 96), true);
  eq('a tiny icon is not tiled', R.faceTiles(80, 80).length, 0);
  eq('a photo with a girl and a man blurs the whole image',
    R.decide(D([
      F('female', .72, { age: 9, w: 25, h: 25, score: .75, clothedAdult: true, x: 100, y: 40 }),
      F('male', .9, { x: 220, y: 40, w: 30, h: 30 }),
    ]), women).regions.map((p) => p.full), [true]);
  eq('contain placement', R.fitBox(400, 200, 300, 300, 'contain'), { x: 0, y: 75, w: 300, h: 150 });
  eq('cover crop placement', R.fitBox(400, 200, 300, 300, 'cover'), { x: -150, y: 0, w: 600, h: 300 });
  eq('object position placement', R.fitBox(400, 200, 300, 300, 'cover', '0% 50%'), { x: 0, y: 0, w: 600, h: 300 });
  eq('fill placement', R.fitBox(400, 200, 300, 300, 'fill'), { x: 0, y: 0, w: 300, h: 300 });
  eq('data URL comma is not a second background', R.cssLayers('url("data:image/png;base64,abc")').length, 1);
  eq('gradient and photo are separate layers', R.cssLayers('linear-gradient(red,blue), url("a.png")').length, 2);
  eq('icon skipped', R.isIconSized(32, 32, 0, 0), true);
  eq('normal photo not skipped', R.isIconSized(400, 300, 400, 300), false);
  eq('strict video shield is opt-in', R.shieldVideo(women), false);
  eq('strict video shield works without detection', R.shieldVideo(S({}, {shieldVideos: true})), true);
  eq('disabling filter disables strict video shield', R.shieldVideo(S({}, {enabled: false, shieldVideos: true})), false);
  eq('managed strict video shield cannot be weakened locally', S({locked: true, shieldVideos: true}, {shieldVideos: false}).shieldVideos, true);
  eq('local strict video shield works with a locked women mode', S({locked: true, mode: 'women'}, {shieldVideos: true}).shieldVideos, true);
  eq('small inset has a dedicated upper-left crop', portraitTiles.some(t => t.x === 0 && t.y === 0 && t.w <= 144 && t.h <= 192), true);
  eq('multi-scale work is bounded', portraitTiles.length <= 10, true);
  document.getElementById('out').textContent = out.join('\n');
  document.title = failed ? `FAIL ${failed}/${passed + failed}` : `PASS ${passed}`;
})();

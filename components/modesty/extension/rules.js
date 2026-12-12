/*
 * DevOS Modesty filter - settings merge and blur decision rules.
 * Pure functions, no browser APIs: loaded by the content script, the service
 * worker, the popup and tests.html. Exposed as globalThis.ModestyRules.
 */
(function (root) {
  'use strict';

  const MODES = ['women', 'people'];           // ordered from less to more strict
  const DEFAULTS = Object.freeze({
    enabled: true,
    mode: 'women',
    shieldVideos: false, // optional: blur every video without relying on a face estimate
    // Adult-woman estimate before selecting a body mask (floor still 0.68).
    femaleThreshold: 0.68,
    adultAge: 18,
    // Minimum face-detector score for something to count as a real human face.
    // 0.58 keeps animals, text graphics, and devices out while catching real faces.
    faceScore: 0.58,
    // Faces smaller than this (px, in the analysed image) are too small for
    // the gender model to be trusted; in women mode these stay clear.
    uncertainFacePx: 20,
    // Images whose rendered or natural size is below this on both sides are
    // treated as icons and never blurred.
    minMediaPx: 64,
    // Body skin share that, with an adult woman face in-frame, selects the mask
    // even when nose/eye anchors failed to match (common on real photo crops).
    bodySkinRatio: 0.12,
    // High visible-skin share on a body mask with NO usable face — midriff,
    // lingerie, and torso crops in image search. Lean to blur for modesty.
    bodySkinOnlyRatio: 0.15,
  });

  function clamp01(x, fallback) {
    const n = Number(x);
    return Number.isFinite(n) ? Math.min(1, Math.max(0, n)) : fallback;
  }

  function stricterMode(a, b) {
    const ia = MODES.indexOf(a), ib = MODES.indexOf(b);
    return MODES[Math.max(ia < 0 ? 0 : ia, ib < 0 ? 0 : ib)];
  }

  /*
   * managed: chrome.storage.managed contents (policy), local: user choices.
   * When managed.locked is true the user can only make the filter stricter:
   * it stays on, the mode can go from "women" to "people" but not back, and
   * the threshold can only go down.
   */
  function effectiveSettings(managed, local) {
    managed = managed || {};
    local = local || {};
    const s = Object.assign({}, DEFAULTS);
    const locked = managed.locked === true;
    if (MODES.includes(managed.mode)) s.mode = managed.mode;
    if (managed.femaleThreshold !== undefined) s.femaleThreshold = clamp01(managed.femaleThreshold, s.femaleThreshold);
    if (typeof managed.enabled === 'boolean') s.enabled = managed.enabled;

    if (locked) {
      s.enabled = true;
      if (MODES.includes(local.mode)) s.mode = stricterMode(s.mode, local.mode);
      if (local.femaleThreshold !== undefined) {
        s.femaleThreshold = Math.min(s.femaleThreshold, clamp01(local.femaleThreshold, s.femaleThreshold));
      }
    } else {
      if (typeof local.enabled === 'boolean') s.enabled = local.enabled;
      if (MODES.includes(local.mode)) s.mode = local.mode;
      if (local.femaleThreshold !== undefined) s.femaleThreshold = clamp01(local.femaleThreshold, s.femaleThreshold);
    }
    s.shieldVideos = managed.shieldVideos === true || local.shieldVideos === true;
    s.locked = locked;
    s.managedMode = MODES.includes(managed.mode) ? managed.mode : null;
    return s;
  }

  function femaleProbability(face) {
    const p = clamp01(face.genderProbability, 0.5);
    if (face.gender === 'female') return p;
    if (face.gender === 'male') return 1 - p;
    return 0.5;                                  // unknown -> uncertain
  }

  /*
   * result: {ok: bool, faces: [{score, gender, genderProbability, w, h}], error?}
   * Returns {blur: bool, reason: string}.
   */
  function isAdultWomanFace(face, s) {
    if (!face) return false;
    // Reject non-human false positives: text/quote cards and non-skin objects
    // (such as animals, logos, and banners).
    if (face.textLike === true || face.nonSkinColor === true) return false;
    const score = Number(face.score);
    if (!Number.isFinite(score) || score < s.faceScore) return false;
    const size = Math.min(Number(face.w) || 0, Number(face.h) || 0);
    if (size < s.uncertainFacePx) return false;
    if (face.bearded === true) return false;
    const age = Number(face.age);
    const adult = Number.isFinite(age) && age >= s.adultAge;
    const p = femaleProbability(face);
    // Video frames are sampled and often low-resolution/compressed, so a
    // slightly lower female probability improves recall without making a
    // confident male classification match. Keep the still-image threshold.
    const videoFrame = s.videoFrame === true;
    const threshold = videoFrame
      ? Math.max(0.52, Number(s.femaleThreshold) - 0.16)
      : Math.max(0.68, s.femaleThreshold);
    if (adult && p >= threshold) return true;
    // A hijab can make the gender net uncertain (near 50/50), but must never
    // override a confident male classification (which would blur adult men).
    if (adult && face.headCovered === true && p >= 0.40) return true;
    // A face that does not fill the frame is someone standing in a photo or
    // video, where the age net can underestimate age. Still require strong
    // female confidence so adult men, animals, and noise stay clear.
    const frameH = Number(face.frameH) || 0;
    const frac = frameH > 0 ? (Number(face.h) || 0) / frameH : 0;
    const scene = frameH >= 160 && frac > 0 && frac < 0.20;
    if (scene) {
      if (face.headCovered === true && p >= 0.45 && score >= Math.max(0.60, s.faceScore)) return true;
      const sceneThreshold = videoFrame ? threshold : Math.max(0.72, threshold);
      if (p >= sceneThreshold && score >= Math.max(0.62, s.faceScore)) return true;
      if (face.clothedAdult === true && p >= threshold && score >= Math.max(0.60, s.faceScore)) return true;
    }
    // On a face under ~48px the age net can underestimate age too; require
    // clear female confidence plus adult clothing below the face.
    if (size < 48 && face.clothedAdult === true && p >= threshold && score >= Math.max(0.62, s.faceScore)) return true;
    return false;
  }

  // Short-range face detection only sees faces that fill the crop. A full-body
  // photo or video frame is scanned as a few overlapping zooms, then the
  // boxes are mapped back onto the full picture.
  function faceTiles(w, h) {
    w = Math.round(Number(w) || 0);
    h = Math.round(Number(h) || 0);
    if (w < 160 || h < 160) return [];
    const tiles = [];
    const seen = new Set();
    const push = (x, y, tw, th) => {
      x = Math.max(0, Math.round(x));
      y = Math.max(0, Math.round(y));
      tw = Math.round(Math.min(tw, w - x));
      th = Math.round(Math.min(th, h - y));
      if (tw < 96 || th < 96) return;
      if (tw >= w - 4 && th >= h - 4) return;
      const key = x + ':' + y + ':' + tw + ':' + th;
      if (seen.has(key)) return;
      seen.add(key);
      tiles.push({ x, y, w: tw, h: th });
    };
    push(0, 0, w * 0.62, h * 0.48);
    push(w * 0.38, 0, w * 0.62, h * 0.48);
    push(0, h * 0.26, w * 0.62, h * 0.48);
    push(w * 0.38, h * 0.26, w * 0.62, h * 0.48);
    push(w * 0.15, h * 0.06, w * 0.7, h * 0.42);
    push(0, h * 0.4, w, h * 0.42);
    // Small picture-in-picture clips can sit beside a close-up face.
    // Four corner crops keep the additional work bounded.
    for (const x of [0, w * 0.6]) {
      for (const y of [0, h * 0.7]) push(x, y, Math.max(96, w * 0.4), Math.max(96, h * 0.3));
    }
    return tiles;
  }

  function shieldVideo(settings) {
    return !!(settings && settings.enabled && settings.shieldVideos);
  }

  function fullImage(result) {
    if (!result || !result.fullBlur) return [];
    return [{ full: true, faceIndex: -1, mask: result.fullBlur, blurLayer: result.fullBlur }];
  }

  function realFace(face, s) {
    return face &&
      face.textLike !== true &&
      face.nonSkinColor !== true &&
      Number(face.score) >= s.faceScore &&
      Math.min(Number(face.w) || 0, Number(face.h) || 0) >= s.uncertainFacePx;
  }

  /*
   * Women mode: one girl anywhere in the photo blurs that whole photo.
   * A photo with no girl stays completely clear, including men, scenery,
   * and skin with no female face. People mode blurs the whole photo when
   * any real face is present.
   */
  function decide(result, settings) {
    const s = Object.assign({}, DEFAULTS, settings || {}, { videoFrame: !!(result && result.videoFrame) });
    if (!s.enabled) return { blur: false, reason: 'disabled', regions: [] };
    if (!result || !result.ok) return { blur: false, reason: 'not-checked', regions: [] };
    const faces = result.faces || [];
    const girl = faces.some((face) => isAdultWomanFace(face, s));
    if (s.mode === 'people' && faces.some((face) => realFace(face, s))) {
      return { blur: true, reason: 'person', regions: fullImage(result) };
    }
    if (!girl) return { blur: false, reason: 'no-girl', regions: [] };
    // The element itself is blurred. A missing bitmap must not leave the
    // photo or video sharp.
    return { blur: true, reason: 'girl', regions: fullImage(result) };
  }

  function matchFace(pose, faces, used) {
    const anchors = (pose.keypoints || []).filter((k) => /^(nose|leftEye|rightEye)$/.test(k.part) && k.score >= 0.20);
    const shoulders = (pose.keypoints || []).filter((k) => /^(leftShoulder|rightShoulder)$/.test(k.part) && k.score >= 0.20);
    const avgShoulderY = shoulders.length > 0 ? shoulders.reduce((acc, s) => acc + s.position.y, 0) / shoulders.length : null;

    let best = -1, distance = Infinity;
    faces.forEach((f, index) => {
      if (used && used.has(index)) return;
      // If shoulders are detected, human anatomy dictates that the face must be above the shoulder line
      if (avgShoulderY !== null && (f.y + f.h * 0.5) > avgShoulderY + f.h * 0.35) return;
      for (const anchor of anchors) {
        const p = anchor.position;
        if (p.x < f.x - f.w * 0.35 || p.x > f.x + f.w * 1.35 || p.y < f.y - f.h * 0.35 || p.y > f.y + f.h * 1.35) continue;
        const d = Math.hypot(p.x - f.x - f.w / 2, p.y - f.y - f.h / 2) / Math.max(f.w, f.h, 1);
        if (d < distance) { best = index; distance = d; }
      }
    });
    return best;
  }

  // When nose/eyes are missing (common on real cropped photos), match a face
  // that sits above the shoulders and overlaps the torso horizontally.
  function matchFaceByTorso(pose, faces, used) {
    const shoulders = (pose.keypoints || []).filter((k) => /^(leftShoulder|rightShoulder)$/.test(k.part) && k.score >= 0.20);
    const hips = (pose.keypoints || []).filter((k) => /^(leftHip|rightHip)$/.test(k.part) && k.score >= 0.20);
    if (!shoulders.length && !hips.length) return -1;
    const pts = shoulders.length ? shoulders : hips;
    const cx = pts.reduce((a, p) => a + p.position.x, 0) / pts.length;
    const topY = pts.reduce((a, p) => a + p.position.y, 0) / pts.length;
    const spread = Math.max(40, ...pts.map((p) => Math.abs(p.position.x - cx))) * 2.5;

    let best = -1, distance = Infinity;
    faces.forEach((f, index) => {
      if (used && used.has(index)) return;
      const fx = f.x + f.w / 2, fy = f.y + f.h / 2;
      if (fy > topY + f.h * 0.4) return;
      if (Math.abs(fx - cx) > spread + f.w) return;
      const d = Math.hypot(fx - cx, fy - topY) / Math.max(f.w, f.h, 1);
      if (d < distance) { best = index; distance = d; }
    });
    return best;
  }

  function fitBox(sourceW, sourceH, boxW, boxH, fit, position = '50% 50%') {
    let w = boxW, h = boxH;
    if (fit !== 'fill') {
      let scale = fit === 'cover' ? Math.max(boxW / sourceW, boxH / sourceH) : Math.min(boxW / sourceW, boxH / sourceH);
      if (fit === 'none') scale = 1;
      if (fit === 'scale-down') scale = Math.min(1, scale);
      w = sourceW * scale; h = sourceH * scale;
    }
    const parts = position.trim().split(/\s+/);
    const offset = (value, free) => {
      if (value === 'left' || value === 'top') return 0;
      if (value === 'right' || value === 'bottom') return free;
      if (value === 'center' || !value) return free / 2;
      return value.endsWith('%') ? free * parseFloat(value) / 100 : parseFloat(value) || 0;
    };
    return { x: offset(parts[0], boxW - w), y: offset(parts[1] || '50%', boxH - h), w, h };
  }

  function cssLayers(value) {
    const layers = []; let depth = 0, quote = '', start = 0;
    for (let i = 0; i < value.length; i++) {
      const c = value[i];
      if (quote) { if (c === '\\') i++; else if (c === quote) quote = ''; continue; }
      if (c === '"' || c === "'") quote = c;
      else if (c === '(') depth++;
      else if (c === ')') depth--;
      else if (c === ',' && depth === 0) { layers.push(value.slice(start, i).trim()); start = i + 1; }
    }
    layers.push(value.slice(start).trim()); return layers;
  }

  function isIconSized(naturalW, naturalH, renderedW, renderedH, minPx) {
    const m = minPx || DEFAULTS.minMediaPx;
    if (naturalW > 0 && naturalH > 0 && naturalW < m && naturalH < m) return true;
    if (renderedW > 0 && renderedH > 0 && renderedW < m && renderedH < m) return true;
    return false;
  }

  root.ModestyRules = { MODES, DEFAULTS, effectiveSettings, decide, isAdultWomanFace, femaleProbability, isIconSized, stricterMode, matchFace, matchFaceByTorso, fitBox, cssLayers, faceTiles, shieldVideo };
})(typeof globalThis !== 'undefined' ? globalThis : this);

#!/usr/bin/env bash
# Stage and verify the complete bundle before changing an installed filter.
set -euo pipefail
revision="${1:?Usage: update-modesty-filter.sh COMMIT}"
[[ "$revision" =~ ^[0-9a-fA-F]{7,40}$ ]] || { echo 'Use a pinned Git commit.' >&2; exit 1; }
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
target=/usr/local/share/devos/components/modesty
/usr/bin/python3 - "$revision" "$work" "$target" <<'PY_STAGE'
import hashlib, json, pathlib, shutil, subprocess, sys, urllib.request
revision, work, target = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
expected = {
    "crx3.py": "4ca4a9c8751e08795ea3c495a3b365b379133ebf9aa753fcfdcf252bc38683a5",
    "extension/background.js": "25f0738ae40b5b8ccdabcf8591b9f9d819307bf54ee62e33129cf4b515f4449d",
    "extension/content.css": "b8c4d360d3208889a6e3979538f0f1187f785a2b2e274e3820f2e92fc12cc91e",
    "extension/content.js": "e553ea4df7716d11ccd1775f8869d43eafebaec6aa384a69eed5412f68f1524d",
    "extension/icons/icon128.png": "554555261583c9eccc0eed4289477764befa0afa739e829385c06569650d2e33",
    "extension/icons/icon16.png": "c430897129a24b4d8138ebc9a514af2d4919f5341bd7f8f0e1c8cfecc2f6a609",
    "extension/icons/icon32.png": "4647a01c25f8595be1c3bd48e2dd008d123bd9ebee8d4d8123ea70b6256674f5",
    "extension/icons/icon48.png": "fe98469064413ecfac9ea5a2a069bced22844041d3a1b9c97e902da82068de83",
    "extension/manifest.json": "4a2b4ab708cd24a4b6ae529b34af12f3f8a4b97452dcd6610d23424714501ec3",
    "extension/models/age_gender_model-weights_manifest.json": "74b60bf3ebf981bf4e661e9cca3a185614e10b25d797118b62e2a68d3ff2569f",
    "extension/models/age_gender_model.bin": "49f92bbc0afef2342c4385e4a2b0acb6d7a727c6f0aa539499719a81acf9abaa",
    "extension/models/blaze_face_short_range.tflite": "b4578f35940bf5a1a655214a1cce5cab13eba73c1297cd78e1a04c2380b0152f",
    "extension/models/pose_landmarker_lite.task": "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a",
    "extension/models/tiny_face_detector_model-weights_manifest.json": "5d1af4849ac48d5b985f4a9b16010c512353ddd6fcc63d50fd0bc9e9e64296e5",
    "extension/models/tiny_face_detector_model.bin": "b7503ce7df31039b1c43316a9b865cab6a70dd748cc602d3fa28b551503c3871",
    "extension/offscreen.html": "a90410f2f024d84288da8245bff19f5e2f0508b026d6e6e5cfb4b1086cc1ec4c",
    "extension/offscreen.js": "03aa07137b6c1dcd86271694562c755bcaff15df6e7f98a6764ce5ee09061854",
    "extension/popup.css": "8cdb57d11e6bbd6c10cfb937825b66cfd7daa7e6ae590e05e33a7bcb9084bad4",
    "extension/popup.html": "1e53854757125903f4d665d51dde32e224d47bad0cc55be4ce4561d8ec460c99",
    "extension/popup.js": "9c864b458d8594594b604d75960a119962ed1c0287a552a25f7411fdf0e00bd8",
    "extension/rules.js": "dc3e88b41b76033ea2352b00993ffe4351b2aa50d0d4aafd9c34a1553fbe9a5f",
    "extension/schema.json": "2ad0a0a8931f7110190ea17fefe77cb44b481e04963337ba26e339b43b3a046e",
    "extension/tests.html": "f78fe85394690e7ace75890324767f041ca9275e7320b0f514df9b07174eb587",
    "extension/tests.js": "9d347b321a043a751353d6bd3d49ebfcbaeb5dca582400d22dd7fb46a1eb98f3",
    "extension/vendor/face-api/LICENSE": "9a3442b79acaf4fbc7c2e07b7e2d8f84af9bb3871bf08a69d80304ab00640e9a",
    "extension/vendor/face-api/face-api.js": "0160f7af3a8c78cece45c7ecc765383bad74becfd438bb787cdd627b2d6f2cf6",
    "extension/vendor/mediapipe/LICENSE": "58d1e17ffe5109a7ae296caafcadfdbe6a7d176f0bc4ab01e12a689b0499d8bd",
    "extension/vendor/mediapipe/vision_bundle.mjs": "1ada13431ea2a8ed7ea449e6c3595122d43fea2a8a4788056ed7da271469b402",
    "extension/vendor/mediapipe/wasm/vision_wasm_internal.js": "33a4125f825b343d2d9773951a73692f40bee368c9b591af8ff652fd501af90b",
    "extension/vendor/mediapipe/wasm/vision_wasm_internal.wasm": "c88cf472dd5cab0a3954b071e5f442102ded3701dcccc987a7a02ee8f54aae85",
    "extension/vision-host.html": "42c2c5b233c6b967f197777616df1006ac331d3576154aa7196eefeeb753ff72",
    "modesty.py": "1decbf79fcc5fff62c8920b7fcc4a2491576194d05e1e22e5929110b9d8d49c0"
}
for relative, digest in expected.items():
    dest = work / relative
    dest.parent.mkdir(parents=True, exist_ok=True)
    installed = target / relative
    if installed.is_file() and hashlib.sha256(installed.read_bytes()).hexdigest() == digest:
        shutil.copyfile(installed, dest)
    else:
        url = f'https://raw.githubusercontent.com/imranbru99/DevOS/{revision}/components/modesty/{relative}'
        with urllib.request.urlopen(url, timeout=90) as response:
            dest.write_bytes(response.read())
    if hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
        raise SystemExit(f'Bundle verification failed: {relative}; nothing installed.')
manifest = json.loads((work / 'extension/manifest.json').read_text())
assert manifest['version'] == '1.3.5'
subprocess.run([sys.executable, '-m', 'py_compile', str(work/'modesty.py'), str(work/'crx3.py')], check=True)
print('Verified complete Modesty Filter', manifest['version'], 'bundle.')
PY_STAGE
sudo /usr/bin/python3 - "$work" "$target" <<'PY_INSTALL'
import importlib.util, json, os, pathlib, shutil, sys
work, target = map(pathlib.Path, sys.argv[1:])
state_path = pathlib.Path('/etc/devos/modesty.json')
try:
    state = json.loads(state_path.read_text())
except (OSError, ValueError):
    state = {}
# Keep the per-device signing key and current browser policy preferences.
for source in work.rglob('*'):
    if not source.is_file() or '__pycache__' in source.parts:
        continue
    dest = target / source.relative_to(work)
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = dest.with_name(dest.name + '.update')
    shutil.copyfile(source, temp)
    os.chmod(temp, 0o644)
    os.replace(temp, dest)
sys.path.insert(0, str(target))
import modesty
if state.get('enabled'):
    result = modesty.enable(mode=state.get('mode') or 'women',
        locked=bool(state.get('locked', False)),
        lock_private_modes=bool(state.get('lock_private_modes', True)))
    print('Repacked installed filter:', result['version'], result['extension_id'])
else:
    print('Filter remains off. Enable it in DevOS Islamic mode when wanted.')
PY_INSTALL
printf '\nSave your work, fully quit Chrome, then reopen it. No browser was closed.\nCheck chrome://extensions for Modesty Filter 1.3.5.\nFor stronger video protection: extension popup > Blur all videos (strict).\n'

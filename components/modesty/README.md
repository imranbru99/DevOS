# DevOS Modesty filter

An opt-in part of Islamic DevOS mode. The default `women` mode blurs the
**whole photo** when a girl is in it. A photo with no girl stays completely
clear, including men, scenery, and pages of text. The blur is only on that
photo, not on the name, buttons, or the rest of the page. The `people` mode
blurs the whole photo when any face is present. Models and processing stay on
this computer.

## Region selection and readable text

BlazeFace finds faces on this PC. The age/gender net runs only on those face
crops. One girl in the photo blurs that entire photo. A covered head with no
beard still counts as a girl when the gender net says male, which is common
with a hijab or hair that hides the face. A face smaller than about 48 pixels
cannot support an age reading, so a long dark garment under a female-leaning
score still counts; a close-up child, whose face is large enough for the age
net, stays clear, and so does the whole photo. The still-image threshold is
0.68 female probability and estimated age 18 or older. Video frames use a
0.52 probability floor because compression lowers confidence. A photo of a man,
a group of men, scenery, or text normally stays clear. A less confident face
can still be classified incorrectly; the filter cannot promise perfect gender
recognition.

The blur is on that image or video itself, edge to edge. Names, buttons, and
other HTML stay sharp. A parent card is never blurred. Original page filters
are restored when disabled. Once a girl is found in a video, that whole video
stays blurred while it keeps playing. A full-body frame is scanned in
overlapping tiles, because the on-device face model only sees faces that fill
the crop.

## Limits

Age and gender are **estimates**, not verified identity or age. They can be
wrong or miss a girl, and then that photo stays clear. A photo is blurred only
after a girl is found in it. Medical diagrams, icons, and drawings stay clear.

Media remains visible while being checked or when detection fails. A
cross-origin video that taints a canvas is checked from a capture of the
on-screen region instead. Video is sampled rather than guaranteed for every
frame. A paused video is checked again until a read succeeds.
SVG/canvas content, later animated GIF frames, and multiple CSS backgrounds are
not covered. Text printed inside the selected body pixels (such as a shirt)
can still blur; HTML text and image text outside the mask remain unchanged.

## Enable or refresh an installed filter

```sh
sudo devos-modesty enable --mode women
sudo devos-modesty status
sudo devos-modesty disable
```

For a stricter setup that stays enabled and blurs every video (including when
face detection is uncertain), use:

```sh
sudo devos-modesty enable --mode women --locked --shield-videos
sudo devos-modesty status
```

This is intentionally strict for video and may blur men, scenery, captions,
and video calls. Women-mode still uses on-device estimates for still images;
scrolling/lazy-loaded images are rescanned, but no classifier can promise to
recognize every person or body in every image. Browser pages can also draw
media into canvas or other surfaces that extensions cannot reliably inspect.

On Linux Chrome, enabling registers the signed CRX through Chrome's documented
system-wide external extension file (`/usr/share/google-chrome/extensions/`)
and applies managed filter settings separately. Fully quit and reopen Chrome so
the extension loads. A signing key is created per device in
`/var/lib/devos-modesty/key.pem`, preserved across disable/re-enable. An existing
local legacy key is reused so its extension ID does not change.

Chrome, Chromium, Edge and Brave policies are supported. Incognito and Guest
modes are disabled unless `--keep-incognito` is requested. This covers browsers
that honor these policies; root can always disable the filter. Flatpak browser
policy support is still unverified.

## Checks

```sh
node tests/modesty/rules.test.cjs
python3 -m unittest discover -s tests/unit -p test_modesty.py
```

The rules cover adult/child estimates, uncertainty, mixed groups, body-only
selection, object-fit geometry, and CSS background layers. `tests/modesty/render.html`
is a deterministic browser fixture for body masks and readable HTML text; it uses
mock detector results, not an accuracy benchmark. Model initialization is also
checked separately in Chrome with only local resources.

See `THIRD_PARTY.txt` for the pinned runtimes, model provenance and licenses.

## Video coverage

The bounded multi-scale scan now checks small corner/inset clips even when a
large face was already found elsewhere. The tiny-face fallback also runs when
the first pass has faces but no qualifying match. Seeking within a confirmed
blurred clip keeps its blur; loading another clip resets the old decision.
Off-screen videos are not sampled, and at most two pixel jobs are admitted by
the service worker at a time; busy frames retry rather than growing a queue.
These are coverage fixes, not a new model or a measured accuracy improvement.
Darkness, occlusion, small faces and scenes without a usable face can still be
missed by the automatic women filter.

For stronger protection, open the extension popup and check **Blur all videos
(strict)**. This immediately blurs all video elements, including pending frames
and detector failures, without guessing age or gender. It is optional and also
blurs videos of men, text and scenery. Unchecking restores the normal detection
rules. It does not cover animated GIFs, canvas players or media embedded as
backgrounds. No picture is uploaded.

Update an existing installation using `tools/update-modesty-filter.sh <commit>`.
The updater verifies the complete staged bundle before installation, preserves
the device signing key and existing mode/lock settings, and does not close any
browser. Fully quit and reopen Chrome yourself to load the new signed version.

The popup now displays its installed version and the visible video's latest
read/detection state, frame count, face count and canvas/screen-capture path.
Use **Check video again** to retry a paused clip without removing a confirmed
blur. Capture errors remain visible instead of being silently reduced to an
empty frame. The report contains no image data, URLs, age or gender estimates.
A disconnected page is explicitly reported and needs a page reload.

Video canvas errors now fall through to screen capture. Captures are spaced at
least 550 ms apart to respect Chrome's two-captures-per-second limit, with at
most two outstanding captures. A tab switch invalidates a pending capture so a
frame from a different tab is not classified for this video.

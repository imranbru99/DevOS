# DevOS Photos viewer

The previous wheel-zoom update only changed a Gwenview preference. It did not
confirm which viewer instance/configuration was receiving events on the user's
PC. This update makes DevOS Photos the default image viewer, with its own tested
wheel handling, instead of relying on that external preference.

The viewer uses a raster QGraphicsView: wheel zoom anchors under the cursor,
drag pans the image, Fit/100% and keyboard shortcuts are available. A compact
thumbnail strip browses the folder and generates one thumbnail per event-loop
turn. Local file URLs, image drops, EXIF orientation and Qt-supported formats
are supported. QMovie plays animations supported by the installed Qt codecs;
otherwise the first frame is labeled, with the advanced editor still available.

The UI follows the shared DevOS light/dark adapter and uses native OS window
controls. Rotate changes only the view. There is no automatic image rewriting,
deletion or format conversion. Edit opens the original in Gwenview for crop,
metadata, slideshow and other existing features. This is a viewer, not a rewrite
of all Gwenview editing tools. Very large images over 100 megapixels are routed
to the advanced editor. Thumbnails and previews are never saved beside photos.

Tests inject real QWheelEvents through the viewport without Ctrl and exercise
both directions, pixel-delta scrolling, cursor anchoring, zoom limits, fit,
actual size, rotation, original-file hashes, folder navigation and corrupt-image
handling. Three interaction tests pass. Actual offscreen Qt screenshots were
inspected in light and dark with unchanged repository wallpaper samples.
An installed-DevOS physical mouse test is still required.

The live updater installs the viewer and launcher and changes image associations
for the current user. Old viewer windows remain open until the user closes them.
Reopen a picture through File Explorer to select the new viewer; the title ends
in Photos, not Gwenview. The original advanced editor remains installed.

The association installer writes and verifies both generic and desktop-specific
user MIME configuration directly. This avoids older xdg-mime scripts trying to
run a missing `qtpaths` executable on Qt 6. Existing non-image defaults and other
handlers are retained; original files receive a one-time `.before-devos-photos`
backup. Four regression tests cover precedence, preservation, repeat updates,
custom desktop names and atomic-write failures.

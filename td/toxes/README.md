# td/toxes

`AirStrings.toe` loads two files from the MediaPipe TouchDesigner plugin as external toxes. They are **not in git**, because `MediaPipe.tox` is 187 MB and GitHub refuses files over 100 MB.

| File | From |
|---|---|
| `MediaPipe.tox` | `toxes/MediaPipe.tox` in the release zip |
| `hand_tracking.tox` | `toxes/hand_tracking.tox` in the release zip |

To get them, download `release.zip` of **torinmb/mediapipe-touchdesigner v0.6.1**: <https://github.com/torinmb/mediapipe-touchdesigner/releases/download/v0.6.1/release.zip> (sha256 `426f2b4e879ac4ed78aa94690c10c29122660a92e622f8f312caa98436568da7`). Copy the two files into this folder. Keep them from the same release: the plugin's toxes change together.

Our own components also go in this folder, and those are committed.

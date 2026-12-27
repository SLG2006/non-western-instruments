# Batch 3: about 500 usable non-Western clips (started 2026-12-27)

Goal: about 400 usable clips of the 12 target instruments and 100 of sitar and tabla. Start: 370.
Core instruments (erhu, dizi, guzheng, charango, oud, ney, darbuka): at least 35 clips from 8 or more uploaders.
Bombo and siku are reported in Test 1 with their real counts. Recordings from musicians are no longer planned.

## Decisions (Santiago, 2026-12-27)
- Up to 6 clips per recording (was 3).
- Up to 12 clips per uploader and instrument. Clips that were heard and are not usable no longer count. Unheard clips do.
  The limit is there to keep one person from dominating the usable data.
- Loop-tagged recordings are listened to. Before, the tag rejected them unheard. At most 1 clip each, because a loop repeats.
- A new recording gives 1 clip first. If it is usable, round 2 cuts more. If not, the recording is dropped.
- A recording uploaded as one of our instruments but heard as a Western one gets no extra clips.
- New Freesound terms for 11 instruments (`config/instruments.json`), and a fresh search for all 12 targets.
- ChMusic (https://github.com/HaoranWeiUTD/ChMusic, arXiv 2108.08470): erhu, pipa, dizi, guzheng. Evaluation only.
- CC BY-NC-ND audio is allowed for evaluation only. ShareAlike is still rejected.

## Evaluation only
The MIT license in the ChMusic repository covers "software and associated documentation files". Nothing states the terms of
the audio, or whether the players consented to redistribution. So the clips are used in the tests and never published.
`src/build_release.py` copies audio only under CC0, PD, CC BY and CC BY-NC. Labels and splits list the other clips with
`audio_released = no`. **Do not pass this audio on.** The paper must report results with and without these clips,
because readers cannot rebuild the full set from the release.

## Limits to report
- ChMusic does not say who plays which file. It counts as one uploader: at most 12 clips per instrument, one side of the split.
- ChMusic is WAV and Freesound clips come from lossy OGG previews. That difference could help a model tell them apart.
- Extra clips from known recordings raise the clip count and not the number of performers.
- Loop-tagged clips exist only for the target instruments, since no new Western clips were cut. Check Test 1 without them.

## Steps
| Step | Command |
|---|---|
| Round 1 | `caffeinate -i bash scripts/proposed/batch3.sh` |
| Label | `.venv/bin/python3 scripts/proposed/label_fast.py`, then `.venv/bin/python3 scripts/label_desk.py next`, until no clips are left |
| Round 2 | `caffeinate -i bash scripts/proposed/batch3.sh round2`, then label again |

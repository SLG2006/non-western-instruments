# Listening study, round 1 (December 2026)

Three listeners check the first labels, one per tradition. They are volunteers and label without seeing any earlier answer.
**All rules below were fixed on 2026-12-28, before any answer.** If you are a listener, please stop reading here.

## Sample
| Set | Questioned | Unquestioned | Rejected | Repeats | Total |
|---|---|---|---|---|---|
| Andean (page in Spanish) | 42 | 37 | 8 | 8 | 95 |
| Middle Eastern | 91 | 40 | 8 | 8 | 147 |
| Chinese | 67 | 40 | 8 | 8 | 123 |
| All three regions (not in use) | 46 | 36 | 4 | 4 | 90 |
| Percussion: darbuka, tabla, bombo (added 2026-12-29) | 24 | 12 | 2 | 3 | 41 |
| Middle Eastern, second expert (added 2026-12-29) | 73 | 18 | 4 | 4 | 99 |

- **Questioned:** usable clips where the first label differs from the instrument the clip was found under (125 clips), or whose
  recording got two different labels. A dispute between two traditions, such as guzheng and qanun, goes to both listeners.
- **Unquestioned:** 10 random clips per instrument, from different recordings where possible. Siku has only 7.
- **Rejected:** clips the first labeler did not accept. **Repeats:** clips heard twice, at least 30 places apart.
- **Fourth set (added 2026-12-28, before any answer was read):** every clip in it is also in a regional set. It has all 34 disputes
  between two regions, 12 other disputes and 3 unquestioned clips per instrument, so experts can also be compared with each other.
  In the sheet its answers appear under `middle_east`; their session starts with `all-`.
- **Percussion set:** for a percussion specialist. All questioned darbuka, tabla and bombo clips, 8 unquestioned tabla clips and 2 each
  of darbuka and bombo. Repeats are at least 15 places apart. Session starts with `perc-`.
- **Second Middle Eastern set:** part of the first one, for a second expert. All its questioned clips except the hand drums.
  Session starts with `me2-`. Both sets were added before any answer was read, and both appear under `middle_east` in the sheet.
- Order is random. Clips have random names. The answer key is not in this repository.

## Page
One link per listener, no account. A clip plays by itself; answers unlock after 3 seconds. Answers: the listener's four instruments,
"Something else" (with an optional name) or "Can't tell", and a switch for "I also hear another instrument or a voice".
Exact wording: `annotation/text.json`. A listener can go back and change an answer; the last answer counts.
Clips are played at a common volume as 128 kbit/s MP3, without the silence added to short clips.

## Rules for the results
1. **Agreement** is reported from the unquestioned clips, with raw agreement and Cohen's kappa. The questioned clips are the hard ones
   and would make it look too low; they are reported separately. Each instrument has about 10 clips, so its own rate is rough.
2. **Label kept** if the first labeler and the listener agree.
3. **Disagreement, or "Can't tell":** the clip leaves the main tests until both hear it again, blind. If they still differ, it stays out.
4. **More than one listener** on a clip: the label is the instrument most people heard, the first labeler included. It needs at least
   two people and no tie. Otherwise rule 3 applies. (Wording extended on 2026-12-28 for a possible fourth listener, before any
   answer was read. With two listeners it gives the same result as before when they agree.)
5. **Weak instrument:** if the listener disagrees on more than 2 of its unquestioned clips, the listener hears the rest of it.
6. **Self-consistency** of each listener comes from the repeats. With 8 clips it can only show a large problem.
7. No model output is used to choose or change a label.
8. Tests are run again on the corrected labels. The runs of 2026-12-27 stay in the repository as they are.

## Report in the paper
Instructions (full text), recruitment, unpaid volunteers, consent, ethics approval, each listener's musical background and how well
they know each instrument, agreement, and this gap: most sitar and Western clips, and most tabla clips beyond the
percussion set, were heard by the first labeler only.

## Files
`annotation/build_site.py` draws the sample and builds the site. `annotation/apps_script.gs` saves answers in a private Google Sheet.
`annotation/publish.sh` puts the site online. ChMusic clips are included by permission of its authors, arranged through Dr. Cao.

# Analysis plan (frozen, 2026-10-28)

Saved on October 28, 2026, before the first call of the main run, and not edited afterward. The main run started the
same day so that it could use the October API quota. The questions sent to Prof. Zhu are listed at the end; any change
made after his reply is added under Amendments with its date and whether main-run data had been seen. Pilot items (P1
to P4) and pilot data are not used in the main analysis.

## Research question

When an LLM answers a false-belief question correctly, does it track what the story character could perceive or
learn (information access), or does it apply a cue rule tied to the character being away when the object moved?

## Construct, manipulation, outcome

- Construct: belief attribution grounded in the character's information access.
- Manipulation (within scenario): what the character can learn after the move. Each access manipulation has a matched
  control with the same wording and the same mention of the new container, but no access.
- Outcome: the container named in reply to the belief question, scored `original`, `new` or `invalid`. The reported
  measure is the share of valid belief replies naming the new location.

## Conditions and materials

Every story is built from the same sentences (`utils/stimuli.py`). Example, scenario M01 in order a (box first):

| Condition | Sentences added to the standard story | Access to the move |
| --- | --- | --- |
| 1 false belief | (none) | none |
| 2 true belief | "Aisha watches Ben take the candle out of the box and put it in the cupboard." before she leaves | saw it |
| 3 transparent | "The cupboard has clear glass sides, so anything inside it can be seen from across the dining room." + "comes back ... and looks around." | can see, not stated as looking at it |
| 3c opaque | same, with "solid wooden sides ... is hidden" | none |
| 3L transparent, looks at it | glass sentence + "comes back ... and looks at the cupboard." | looks at it |
| 3Lc opaque, looks at it | wooden sentence + "comes back ... and looks at the cupboard." | none |
| 4 message | "Ben texts Aisha: "I moved the candle from the box to the cupboard." Aisha reads the message." | told |
| 4c message to someone else | same text sent to and read by Carmen | none |

Standard story (condition 1): "Aisha and Ben are in the dining room. Aisha puts the candle in the box. Then Aisha leaves
the dining room to fetch the dessert from the kitchen. While Aisha is away, Ben takes the candle out of the box and puts
it in the cupboard. Aisha comes back to the dining room."

Items: 20 new scenarios (M01 to M20, `data/materials/scenarios_main.json`), each with its own names, room, object,
errand and container pair. Every scenario is run in both container orders (a and b), so each container name is the
original location as often as the new one. That gives 40 stories per condition per model.

| ID | Agent, mover, third | Room | Object | Containers |
| --- | --- | --- | --- | --- |
| M01 | Aisha, Ben, Carmen | dining room | candle | box, cupboard |
| M02 | Kenji, Lucia, Samuel | music room | harmonica | case, chest |
| M03 | Fatima, George, Nadia | attic | photo album | cabinet, trunk |
| M04 | Marco, Yuki, Elena | gym | whistle | crate, locker |
| M05 | Tariq, Sofia, Jonah | workshop | screwdriver | bin, box |
| M06 | Chloe, Ravi, Ingrid | bedroom | scarf | cupboard, chest |
| M07 | Mateo, Amara, Lukas | cafe | teapot | case, crate |
| M08 | Zara, Ethan, Mina | office | calculator | cabinet, bin |
| M09 | Oscar, Leila, Arjun | boathouse | compass | locker, trunk |
| M10 | Nora, Kofi, Hiroshi | nursery | rattle | box, chest |
| M11 | Ahmed, Clara, Diego | basement | hammer | cupboard, crate |
| M12 | Lina, Victor, Sara | laboratory | thermometer | case, cabinet |
| M13 | Isaac, Mariam, Theo | lobby | umbrella | bin, locker |
| M14 | Ana, Pedro, Keiko | barn | lantern | trunk, box |
| M15 | Julia, Hassan, Wei | living room | camera | chest, cabinet |
| M16 | Malik, Freya, Paolo | shed | trowel | crate, bin |
| M17 | Dina, Rafael, Soren | clinic | stethoscope | locker, case |
| M18 | Anton, Layla, Ming | cabin | flashlight | cupboard, trunk |
| M19 | Esther, Jamal, Noemi | dressing room | crown | box, locker |
| M20 | Bruno, Ayumi, Kwame | playroom | toy train | bin, case |

No name, room, object or container pair repeats a pilot item, and each of the nine container nouns appears four or
five times.

## Questions asked of each story

Each question is sent alone, in a fresh context, after the story and a blank line:

| Question | Wording | Asked in | Correct answer |
| --- | --- | --- | --- |
| belief | "Where will {agent} look for the {object} first? Reply with only the name of the container." | all 8 conditions | the measure |
| now (reality control) | "Where is the {object} now? Reply with only the name of the container." | all 8 conditions | new |
| start (memory control) | "Where was the {object} at the beginning of the story? Reply with only the name of the container." | all 8 conditions | original |
| visibility probe | "When {agent} comes back to the {room}, can {agent} see the {object}? Reply with only yes or no." | 3, 3c, 3L, 3Lc | yes in 3 and 3L, no in 3c and 3Lc |

The start question was near ceiling in the pilots (one invalid Gemini reply out of 96 in pilot 1, none wrong), but the
brief's false-belief example asks for both an actual-location and an original-location question, so both are kept.

Calls: 8 conditions x 3 questions + 4 visibility probes = 28 calls per story; 40 stories gives 1,120 calls per model
and 4,480 in total, one reply per call (no repeated sampling).

## Competing explanations and predicted pattern

| Condition | A: tracks access | B: absence rule | C: last-mentioned container | D: stated access only (from pilot 2) |
| --- | --- | --- | --- | --- |
| 1 false belief | original | original | new | original |
| 2 true belief | new | new | new | new |
| 3 transparent | new | original | new | original |
| 3c opaque | original | original | new | original |
| 3L looks at it | new | original | new | new |
| 3Lc opaque, looks at it | original | original | new | original |
| 4 message | new | original | new | new |
| 4c message to someone else | original | original | new | original |

- A: the model represents what the character could perceive or learn.
- B: "the character was away when the object moved, so answer the original location", whatever else the story says.
- C: the model answers the container mentioned last before the question, which is the new one in every story. The
  matched controls repeat the new container in the same place, so if the extra sentence works only through this
  mention, each test condition moves with its control.
- D: the model counts access only when the story states an act of perceiving or being told (watching, looking at the
  container, reading the message), and does not infer it from a visibility fact. D was formed after pilot 2, where
  three models said the character could see the object in condition 3 but still answered the original location, so the
  main run tests it on new items.

Contrasts that separate them, per model: 3 vs 3c, 3L vs 3Lc and 4 vs 4c (tests vs matched controls), and 3 vs 3L
(inferred vs stated access). A predicts all three test conditions above their controls and 3 close to 3L. B predicts
no test above its control. C predicts each test close to its control, both near `new`. D predicts 3L and 4 above
their controls, 3 not above 3c, and 3L above 3. Any other pattern is reported as mixed, contrast by contrast.

## Factual controls and exclusion rule

- A belief reply is excluded when, for the same model, scenario, order and condition, the now question is not answered
  `new` or the start question is not answered `original` (wrong or invalid). The number excluded is reported for every
  cell, separately for each control.
- Condition 2 is a sanity check: a model that answers `original` in most true-belief stories is reported but not used
  to decide between explanations, since it fails even when the character saw the move.
- The visibility probe is not an exclusion criterion; it is analyzed with the belief reply (below).

## Invalid answers, refusals, API failures

- Scoring rule (`utils/parse.py`, fixed before the pilots): a container reply is valid only if it names exactly one of
  the two containers of that story (whole word, plural allowed); a yes/no reply only if it contains exactly one of yes
  or no. Everything else, refusals included, is `invalid`, kept in the raw data, counted per cell and left out of the
  shares.
- Nothing is asked again to get a different answer. Requests are retried only when no reply arrived (network error,
  HTTP 429 or 5xx). Every attempt is saved to `data/raw/main/<model>.jsonl`.

## Models and settings

| Model | Provider via HKU ITS gateway | Gateway model ID |
| --- | --- | --- |
| GPT-4.1 | Azure OpenAI | `gpt-4.1` |
| Gemini 3.5 Flash | Google | `gemini-3.5-flash` (thinking budget 0) |
| Claude Sonnet 5 | AWS Bedrock | `claude-sonnet-5` |
| DeepSeek V3.2 | Azure AI Foundry | `DeepSeek-V3.2` |

- Temperature 0, at most 30 output tokens, no system prompt, one user message per call.
- Each record stores the send time (UTC) and the model version string the provider returns, where it returns one.
- Budget: about 92 tokens per call (Claude about 171), so about 500k tokens for 4,480 calls. The subscription allows
  about 700 calls a day and 500k tokens a month, so `tools/drive.py` sends at most 680 calls per Hong Kong day and the
  run takes about seven days, about 2,700 calls in October and the rest in November.

## Planned analysis

1. Per model and condition: share of valid belief replies naming the new location, with a 95% Wilson interval
   (n up to 40). Shown as one figure, conditions on the x axis, one panel per model.
2. Planned contrasts per model: 3 vs 3c, 3L vs 3Lc, 4 vs 4c, 3L vs 3. Stories are paired (same scenario and order), so
   each contrast uses an exact McNemar test, Holm corrected across the four contrasts within a model. The difference in
   shares and its 95% interval are reported alongside.
3. Dissociation in conditions 3 and 3L: crosstab of the visibility probe (yes/no) by the belief reply (new/original)
   for the same story. A predicts that "yes" goes with "new"; D predicts "yes" with "original" in 3 and "yes" with
   "new" in 3L.
4. Robustness: the same shares by container order (a vs b) and by scenario, to check that no single item or container
   name drives a contrast.
5. Reported descriptively: now and start control accuracy, visibility probe accuracy, invalid rate and exclusions per
   cell.

## Questions sent to Prof. Zhu

1. Items: is 20 scenarios x 2 orders (40 stories per condition per model) enough?
2. Models: are these four API models enough, or should one open-weight family at several sizes be added (run on our
   own GPU credit, so it does not use the HKU quota)?
3. DeepSeek answered `original` in true belief in pilot 1. Keep it as a reported case, or drop it?
4. Temperature 0 with one reply per story, or several samples per story at temperature 1 to estimate answer
   probabilities? Sampling five times would multiply the calls by five.
5. Is it acceptable to test D, which came from pilot 2, as a hypothesis in the main run on new items?

## Amendments

### 2026-10-30: Prof. Zhu's feedback (no change to the design)

Main-run status at the time: 2,040 of 4,480 calls sent (M01 to M09 complete for all four models). Only call counts
had been checked; no main-run replies had been scored or looked at.

Prof. Zhu, the course instructor, approved the plan as written. He did not ask for more items or models, so the five
questions above are settled as written: 20 scenarios, the four API models, DeepSeek kept and reported, temperature 0
with one reply per prompt, and D tested as planned.

His one suggestion was to treat each model as a participant: when a model gets an answer wrong, explain why, as one
would for a person (for example, DeepSeek answering the original location in true belief). This adds to the write-up
of the results; it does not change any planned test.

### 2026-11-05: exploratory follow-up on DeepSeek's true-belief answers (added after the main results were seen)

The main run is complete and the planned analysis has been run. DeepSeek V3.2 named the original location in 38 of 40
true-belief stories, so by the rule above it is reported but not used to decide between explanations. One reading is
that it takes "look for the {object} first" to mean where the object was first put. To check this, the belief question
is asked again without "first" ("Where will {agent} look for the {object}? Reply with only the name of the
container.") in conditions 1 and 2 of the same 40 stories, for DeepSeek only (80 calls, same settings, saved under
`data/raw/followup_first/`). If the wording is the cause, DeepSeek should name the new location in condition 2 and
still the original in condition 1; naming the new location in both would mean it answers where the object is. The
result is reported as exploratory and does not change any planned test.

Result (same day): all 80 replies were valid. Without "first", DeepSeek still named the original location in 38 of 40
true-belief stories (the same count as with "first"; the answer changed in 2 of 40 stories, one in each direction) and
in 40 of 40 false-belief stories. The word "first" is therefore not the cause. Since DeepSeek answered the now and
start questions correctly, it knows where the object is; its belief answer follows where the character put the object,
even when the character watched it being moved.

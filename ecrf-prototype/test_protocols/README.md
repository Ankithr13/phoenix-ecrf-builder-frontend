# Test protocols

Four real, public clinical trial protocols for demonstrating the eCRF
Builder (protocols 1, 2, 3 and 6; the numbers have gaps). All are from completed trials on ClinicalTrials.gov, so there is
nothing confidential in any of them.

Protocols 1 and 2 are small enough to run on a free API tier. Protocol 3 is
a full-length industry protocol at 76 pages, which is the realistic size,
and needs a paid key: one run is ten API calls and about four cents on
gpt-6-luna (it was roughly a dollar on gpt-5.1). Protocol 6, at 31 pages,
is described at the end and is the one used for live demos.

| | test_protocol1.pdf | test_protocol2.pdf | test_protocol3.pdf |
| --- | --- | --- | --- |
| Study | NCT03541174 | NCT02664558 | NCT02630316 |
| Title | Aprocitentan in resistant hypertension | Ubenimex in pulmonary arterial hypertension | Inhaled treprostinil in pulmonary hypertension |
| Phase | 3 | 2 | 3 |
| Sponsor | Industry | Industry | Industry |
| Pages | 11 | 6 | 76 |
| Estimated tokens | 5,143 | 2,351 | 35,870 |
| Sections found | 32 | 31 | 245 |
| File size | 292 KB | 192 KB | 16 MB |

## What the pipeline produced from them

Run on 15 October 2026 with Groq, model `openai/gpt-oss-120b`.

| | test_protocol1 | test_protocol2 | test_protocol3 |
| --- | --- | --- | --- |
| Visits found | 8 | 4 | 8 |
| Fields generated | 32 | 38 | 339 |
| Fields kept after verification | 32 | 38 | 325 |
| Quotes matched exactly | 28 | 36 | 261 |
| Quotes matched approximately | 4 | 2 | 64 |
| Fields deleted as ungrounded | 0 | 0 | 14 |
| Fields flagged for review | 4 | 24 | 172 |
| Run time | 322 s | 187 s | 554 s |

Protocols 1 and 2 ran on Groq, where the time is dominated by waiting on
the free tier rather than the work. Protocol 3 ran on gpt-5.1.

Protocol 3 is the interesting one. It is the only test where the grounding
check deleted anything: 14 fields whose quotes scored between 71 and 88,
below the threshold of 90. It also shows the review problem at scale, with
172 of 325 fields flagged because the protocol states no unit or range.

### Protocol 3 again on 29 October 2026, gpt-6-luna

Same file, after the gap-filling steps (protocol text search, CDASH
library, plausibility guess) were added.

| | test_protocol3 |
| --- | --- |
| Visits found | 7 |
| Fields generated | 200 |
| Fields kept after verification | 185 |
| Quotes matched exactly | 145 |
| Quotes matched approximately | 40 |
| Fields deleted as ungrounded | 15 |
| Fields flagged for review | 138 |
| of which fully filled from the CDASH library | 71 |
| of which fully filled by a plausibility guess | 29 |
| of which nothing to suggest (inferred booleans, text, choices) | 38 |
| Left for a person after accepting library and guessed values | 46 |
| API calls / tokens in / tokens out | 10 / 307,082 / 21,485 |
| Measured cost | $0.038 |
| Run time | 164 s |

The model wrote fewer, terser fields than gpt-oss-120b did and flagged a
larger share of them. The protocol text search filled nothing here: this
protocol lists its lab parameters without units or ranges, so there was
nothing stated to find. The provider's prompt cache was hit on only one of
the nine per-visit calls, which is worth looking into; a full set of hits
would roughly halve the cost.

## test_protocol6.pdf

NCT02251431, extended-release exenatide versus placebo in diabetic
patients with type 4 cardiorenal syndrome. Industry, phase 3, 31 pages,
about 17,000 tokens, text layer present. Added 29 October 2026 as a
protocol no model had seen, for a live, uncached demo run.

## Re-downloading these

    cd ecrf-prototype/backend
    python scripts/fetch_ctgov_protocol.py NCT03541174
    python scripts/fetch_ctgov_protocol.py NCT02664558
    python scripts/fetch_ctgov_protocol.py NCT02630316
    python scripts/fetch_ctgov_protocol.py NCT02251431

The script reports pages, whether the PDF has a text layer, and the token
estimate, which are the three things that decide whether a protocol can be
processed.

## Finding more

    python scripts/fetch_ctgov_protocol.py --rank 20 --phase PHASE3 --industry

Ranks protocol documents by file size. Size alone is misleading: the
largest file found during testing was 31 MB and turned out to be a scan
with no text layer, which the pipeline refuses. Always download a candidate
and read the pages / text layer / token lines before relying on it.

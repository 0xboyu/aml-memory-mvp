# Rejected and scoped ideas in v0.5 research

Negative results are retained so a later competition round does not repeat the
same experiments without new evidence.

## Rejected

- **H5a general focus-term sufficiency gate.** It over-refused paraphrases and
  multi-evidence questions: lexical fell from 22/29 to 15/29 and dense from
  21/29 to 15/29. Replaced by narrower, separately ablated primitives.
- **Global derived-fact retrieval.** H2's atomic index fixed an alias deletion
  diagnostic but displaced raw evidence on public LoCoMo. The one-conversation
  public screen fell from 93.89% to 80.92% Evidence@100.
- **Global field projection.** Verbatim projection fixed minimum disclosure and
  current-state diagnostics, but even the narrowed current/sensitive scope fell
  to 70.23% Evidence@100 on the public screen.
- **Universal path validation.** H3 fixed invalid chains locally, but reduced
  public tail recall. It remains opt-in until route precision is independently
  improved.
- **Universal procedural packaging.** H4 fixed ordered workflow evidence but cut
  public Evidence@1 from 22.14% to 12.21% on the screen.
- **Universal evidence gate.** Narrow H5 passed fixed controls but lost public
  @20/@50/@100 recall, so it is not release-safe as a default.
- **Default bounded active search.** H7 fixed two lexical chain cases and made a
  small public mid-rank gain, but did not improve full-public All-evidence recall
  and slightly reduced tail recall.
- **All H1-H7 enabled.** The composed screen collapsed Evidence@100 from 93.89%
  to 35.11%. This is the clearest evidence against equating component-local
  gains with a globally superior architecture.

## Retired diagnostic

The first H7 supplemental diagnostic incorrectly required partial evidence for
a no-link query even though the retained sufficiency gate correctly returned an
empty result. Its hash and reports remain in the registry. The expectation was
corrected, re-hashed, and the baseline was rerun before H7 implementation.

## Scoped, not disproven

H1-H5 and H7 remain behind explicit configuration flags. Their fixed-diagnostic
effects are real within the registered scope; what failed was the evidence for
turning them on universally. A future version should test route activation on a
larger, independently frozen capability dataset rather than delete the research
implementations or quietly enable them.

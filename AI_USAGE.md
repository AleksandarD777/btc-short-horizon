# How I used AI

I used Claude throughout. First in chat, to read the brief with me, plan the week
and pick a research question. Then Claude Code on the VPS, which wrote most of the
code from my instructions: the collector, the research package, the tests and the
scripts. I set the rules it had to follow in `CLAUDE.md`: the information boundary,
the frozen holdout, nothing fitted before the split, small commits, and every new
test broken on purpose once to see it fail. I read the code as it was written and
asked for an explanation of anything I could not follow, because I have to be able
to explain every line.

What I kept for myself: the research question and how to test it, what to cut, the
holdout cutoff, and the calls where the brief left room. For example, I simplified
the scope halfway through, chose to drop late data rather than shift it, and chose
to pick the model's shrinkage once on all the validation data. Claude proposed
DECISIONS entries; I rewrote or approved each one.

Where it led me wrong: when scoring the direction of forecasts, it first counted a
forecast of exactly zero as a wrong call. The simple benchmark model then looked
worse than a coin flip (31% right) while its forecasts were clearly correlated with
the target. That mismatch gave it away; a zero forecast now counts as half right,
so every model is scored on the same rows. The other mistakes it made, and how each
was caught, are listed in `notes/ai_mistakes.md`.

Most of them were caught by a check set up in advance: a new test that had to fail
before it was trusted, two numbers that should agree and did not, or a review pass.
The ones I worry about most are claims written ahead of the evidence: a sentence in
the notebook that no result backed yet, and a chart described as cleaner than it
was. So at the end I checked every claim in the text against the report it points
to.

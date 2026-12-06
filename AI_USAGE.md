# How I used AI

I used Claude throughout: in chat to read the brief, plan the week and pick a
question, then Claude Code on the server, which wrote most of the code from my
instructions. I set its rules in `CLAUDE.md`: the information boundary, the frozen
holdout, nothing fitted before the split, small commits, and every new test broken
once on purpose to see it fail. I read the code as it was written and asked about
anything I could not explain.

What I kept for myself: the question and how to test it, what to cut, the holdout
cutoff, and the calls the brief left open, such as dropping late data rather than
shifting it, and choosing the shrinkage once on all validation data. Claude
proposed DECISIONS entries; I rewrote or approved each one.

**Where it was wrong.** Scoring direction, it first counted a forecast of exactly
zero as a wrong call. The simple benchmark then looked worse than a coin flip
while its forecasts clearly correlated with the target. That mismatch gave it
away; a zero forecast now counts as half right.

The other mistakes are in `notes/ai_mistakes.md`. Most were caught by a check set
up in advance: a test that had to fail first, two numbers that should agree, or a
review. The ones I worry about most are claims written ahead of the evidence, so
at the end I checked every claim in the text against its report.

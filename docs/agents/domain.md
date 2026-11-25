# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root: the business language (Seller, Store, Signal, Evidence,
  Checklist, Verdict, Answer key, ...).
- **`learn/DECISIONS.md`**: this repo's decision records. It replaces `docs/adr/`, because the project
  rules in `CLAUDE.md` keep every decision there (options, choice, what was given up, interview line).
  Read the entries that touch the area you're about to work in.
- **`PROJECT-1-sales-agent.md`**: the project spec and slice list.

`learn/GLOSSARY.md` is different: it holds technical terms explained for learning, not domain
language.

This is a single-context repo. If any file above doesn't exist yet, proceed silently. The
`/domain-modeling` skill creates and updates them as terms and decisions are resolved.

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test
name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms the glossary explicitly
avoids (e.g. "Store", not "lead" or "prospect"; "Verdict", not "score").

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language
the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag decision conflicts

If your output contradicts an entry in `learn/DECISIONS.md`, surface it explicitly rather than
silently overriding:

> _Contradicts decision 1 (code finds tech facts; the AI only reads and writes), but worth reopening
> because…_

New decisions go in `learn/DECISIONS.md` in its existing format, not in `docs/adr/`.

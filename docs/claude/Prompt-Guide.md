# Writing prompts for Claude Code (for Eden)

You plan in claude.ai, then paste the prompt into Claude Code, which has the real code open.
Claude Code already reads `CLAUDE.md` every time, so prompts don't need to repeat the rules.

## A good prompt has

1. **What you want, in your own words.** "Make the fan screen show a simple Quiet / Balanced / Cool choice."
2. **Why, or what's bugging you.** "It's confusing for people who don't know what RPM means."
3. **What done looks like.** "Simple view shows three big buttons; Advanced still shows the curve editor."
4. **Whether to release it.** "Send it out when done" (bumps the version and tags it) or "don't release yet".

## Handy starters

- *Look tweak:* "Start the UI preview and show me the Home screen. Then: [change]. Don't release yet."
- *New feature:* "Add [feature] to RigLab. Follow CLAUDE.md. Plan it first and tell me the plan in plain words
  before you build."
- *Bug:* "On my PC, [what happened], when I [what I did]. RigLab version [x]. Find out why and fix it."
- *Release:* "Send it out: bump the version, update the notes, run the tests, merge to main and tag it."

## First prompt to paste in Claude Code

> Read CLAUDE.md. Then push the `claude-code` branch to GitHub, open a pull request into `main`, and merge it once
> the checks pass, so `main` is the up-to-date RigLab 3.19.0. Tell me in plain words when it's done and which old
> branches are safe to delete (don't delete them yet).

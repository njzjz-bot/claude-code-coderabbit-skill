---
name: coderabbit-review
description: Use when working on a GitHub pull request reviewed by CodeRabbit from Claude Code or another coding agent. Collects CodeRabbit PR comments, turns them into a fix checklist, applies code changes, runs verification, pushes updates, and replies to handled review comments while respecting GitHub App/auth boundaries.
license: MIT
compatibility: Requires git and an authenticated GitHub CLI (`gh`). CodeRabbit itself must already be installed/configured on the GitHub repository or organization.
metadata:
  author: njzjz-bot
  version: "1.0.0"
  tags:
    - claude-code
    - coderabbit
    - github
    - code-review
---

# CodeRabbit Review Loop

Use this skill to close the loop between a coding agent and CodeRabbit review feedback on a GitHub PR.

## Boundaries

- CodeRabbit is an external GitHub App/service. Do not pretend to install, authorize, or log in to CodeRabbit unless the user has already completed those steps.
- If CodeRabbit is not present on the PR, tell the user exactly what is missing and stop or continue with ordinary PR review work if requested.
- Do not invent CodeRabbit findings. Always collect live PR comments/reviews/check output before making CodeRabbit-driven changes.
- Treat broad summary comments as guidance; treat inline review comments as the highest-priority actionable items.

## Preflight

1. Confirm the repository and PR:
   ```bash
   git status --short
   gh auth status
   gh pr view --json number,url,headRefName,baseRefName,state,isDraft
   ```
2. Make sure you are on the PR branch or a safe working branch based on it.
3. If the working tree is dirty, inspect it and avoid overwriting user changes.

## Collect CodeRabbit feedback

Run the bundled collector from the skill directory:

```bash
python3 scripts/collect_coderabbit_feedback.py
```

Optional explicit form:

```bash
python3 scripts/collect_coderabbit_feedback.py OWNER/REPO PR_NUMBER
```

The collector prints Markdown grouped into:

- CodeRabbit reviews
- Inline review comments
- PR/issue timeline comments

If the output is empty, check whether CodeRabbit has reviewed the PR yet or whether the repository has CodeRabbit installed.

## Triage

Create a short checklist before editing:

- **Must fix**: correctness, security, test failures, API breakage, real bugs.
- **Should fix**: maintainability, readability, edge cases with low risk.
- **Discuss/skip**: subjective style, incorrect bot assumptions, changes that conflict with project direction.

For each item, keep the CodeRabbit comment URL or comment id so you can reply later.

## Implement

1. Inspect the relevant files and surrounding context.
2. Make the smallest coherent changes that address the review.
3. Prefer project style over CodeRabbit wording when they differ.
4. If CodeRabbit suggests a risky or wrong fix, do not apply it blindly; explain why and propose the safer alternative.

## Verify

Run the narrowest meaningful checks first, then broader checks if cheap:

```bash
# examples; choose what fits the repo
pytest path/to/relevant_tests.py
npm test -- --runInBand
ruff check .
pre-commit run --all-files
```

Do not claim a CodeRabbit item is fixed without either verification or a clear explanation of why it cannot be verified locally.

## Push and reply

After fixes:

1. Show the diff and commit only the intended changes.
2. Push to the PR branch.
3. Reply to handled CodeRabbit comments with concise evidence, e.g. what changed and which test passed.

Useful GitHub API patterns:

```bash
# Reply to an inline PR review comment
OWNER_REPO="OWNER/REPO"
PR_NUMBER="123"
COMMENT_ID="1234567890"
gh api \
  repos/$OWNER_REPO/pulls/$PR_NUMBER/comments/$COMMENT_ID/replies \
  -f body='Fixed in the latest push. Verification: pytest path/to/test.py passed.'

# Add a general PR comment when there is no inline comment to reply to
gh pr comment 123 --body-file /tmp/coderabbit-followup.md
```

Only mark conversations resolved when the platform/tooling clearly supports that action and you are sure the issue is fully handled.

## Failure modes

- **No CodeRabbit comments found**: ask the user to trigger CodeRabbit or install/enable it for the repo, unless they want a manual review pass.
- **`gh auth status` fails**: ask the user to authenticate GitHub CLI.
- **CodeRabbit comment is wrong**: leave a short explanation rather than forcing an unnecessary change.
- **Tests fail for unrelated reasons**: separate CodeRabbit fixes from pre-existing failures and report both clearly.

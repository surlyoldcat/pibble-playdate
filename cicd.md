# CI/CD with GitHub Actions + AWS OIDC

High-level guidance for automating tests and deploys of PlayDate.

**Status:** the deploy role and GitHub variables were set up by hand (not via CDK). Workflows: `.github/workflows/ci.yml` and `.github/workflows/deploy.yml`. The single stack serves as both dev and prod, and every merge to `main` deploys it.

## Goals

- Every PR runs lint and the tests that need no AWS access.
- Every merge to `main` deploys the stack with `cdk deploy`, then runs the remote integration and UI tests against it.
- No long-lived AWS keys in GitHub. Actions gets short-lived credentials by assuming an IAM role through OIDC.

## Overview

```
PR opened/updated ──► ci.yml ──► ruff, pytest (unit + local moto integration), CDK stack tests
                                  (no AWS credentials)

push to main ──► deploy.yml ──► OIDC ──► assume PlayDateDeployRole
                                    ──► cdk deploy PlayDateStack
                                    ──► remote integration tests (PLAYDATE_API_URL)
                                    ──► Playwright UI tests (PLAYDATE_SITE_URL)
```

## 1. AWS side: OIDC provider and deploy role

These were created by hand. If you move them to code later, use a small, separate CDK stack (e.g. `PlayDateCicdStack` in `infra/cicd_stack.py`), deployed once by hand. It can't be deployed by the pipeline it enables, and keeping it separate means a bad change to `PlayDateStack` can't break CI's own credentials.

**OIDC identity provider**
- URL `https://token.actions.githubusercontent.com`, audience `sts.amazonaws.com`.
- One per AWS account. If one already exists, import it instead of creating another.

**Deploy role** (`PlayDateDeployRole`)
- Trust policy: `sts:AssumeRoleWithWebIdentity` from the OIDC provider, with these conditions:
  - `token.actions.githubusercontent.com:aud` = `sts.amazonaws.com`
  - `token.actions.githubusercontent.com:sub` = `repo:surlyoldcat@13999564/pibble-playdate@1488877791:ref:refs/heads/main`. This repo uses GitHub's immutable subject format (owner and repo IDs included); check it with `gh api repos/surlyoldcat/pibble-playdate/actions/oidc/customization/sub`. The plain `repo:surlyoldcat/pibble-playdate:...` form does not match and fails with "Not authorized to perform sts:AssumeRoleWithWebIdentity". If you use a GitHub environment (section 4), the suffix becomes `:environment:<name>`.
- Max session: 1 hour is plenty.

**Deploy role permissions**
- **CDK deploy:** CDK v2 deploys through the bootstrap roles, so the deploy role only needs `sts:AssumeRole` on `arn:aws:iam::<account>:role/cdk-hnb659fds-*-<account>-us-west-2` (the deploy, file-publishing and lookup roles). It doesn't need CloudFormation, S3 or IAM permissions of its own.
- **Remote tests:** the suites call AWS directly (`tests/cognito_users.py`), so the role also needs:
  - `cloudformation:DescribeStacks` on `PlayDateStack`
  - On the user pool: `cognito-idp:AdminCreateUser`, `AdminSetUserPassword`, `AdminInitiateAuth`, `AdminDeleteUser`, `ListUsers`
  - On the `playdate` table: `dynamodb:GetItem`, `PutItem`, `DeleteItem`, `Query`
- Scope these permissions to the stack's resources using their ARNs. Look the ARNs up by name or from stack exports; don't hard-code them.

**Output:** the role ARN. Store it in GitHub as a repository variable (it isn't secret).

## 2. GitHub side: configuration

Repository **variables** (Settings → Secrets and variables → Actions → Variables):

| Name | Value |
|---|---|
| `AWS_ROLE_ARN` | ARN of `PlayDateDeployRole` |
| `AWS_REGION` | `us-west-2` |
| `SMTP_USER` | mailbox.org login (`infra/app.py` refuses to synth without it) |
| `SMTP_FROM` | sending address |

No **secrets** are needed. The SMTP password stays in SSM, and AWS access comes from OIDC. Nothing from `.env` should be copied into GitHub beyond the variables above.

## 3. Workflows

### `.github/workflows/ci.yml` (pull requests)

- Trigger: `pull_request` to `main`.
- Permissions: `contents: read` only.
- Steps:
  1. `actions/checkout`
  2. `astral-sh/setup-uv`, with Python 3.13
  3. `uv sync`, then `uv run ruff check .`
  4. `uv run pytest tests --ignore=tests/ui`. This runs the unit tests plus the integration suite in local mode with moto, because `PLAYDATE_API_URL` isn't set.
  5. `cd infra && uv sync && uv run pytest` for the CDK stack tests. Set `JSII_RUNTIME_PACKAGE_CACHE=disabled` if you hit the same jsii cache issue as locally, and set `SMTP_USER`/`SMTP_FROM` only if the tests import `app.py`.
- No AWS credentials. PRs from forks can't reach AWS at all.

### `.github/workflows/deploy.yml` (main)

- Trigger: `push` to `main`, plus `workflow_dispatch` for manual re-runs.
- Permissions: `id-token: write` (required for OIDC) and `contents: read`.
- `concurrency: { group: deploy, cancel-in-progress: false }`. Deploys and remote test runs must not overlap, because the tests create and delete shared throwaway Cognito users and events.
- Steps:
  1. Checkout, set up uv and Python 3.13.
  2. `actions/setup-node`, then `npm install -g aws-cdk` (or `npx aws-cdk@2`). Pin a major version.
  3. `aws-actions/configure-aws-credentials` with `role-to-assume: ${{ vars.AWS_ROLE_ARN }}` and `aws-region: ${{ vars.AWS_REGION }}`.
  4. Optionally re-run the PR checks here (lint and unit tests) as a final gate before deploying.
  5. `cd infra && uv sync && cdk deploy --require-approval never`, with `SMTP_USER`/`SMTP_FROM` from `vars`.
  6. Read stack outputs to get the URLs:
     `aws cloudformation describe-stacks --stack-name PlayDateStack --query "Stacks[0].Outputs"`, then export `PLAYDATE_API_URL` (`ApiUrl`) and `PLAYDATE_SITE_URL` (`WebsiteUrl`).
  7. `uv run pytest tests/integration` (remote mode).
  8. `uv run playwright install --with-deps chromium`, then `uv run pytest tests/ui`.
- On failure the stack stays deployed. To roll back, revert the commit on `main`, which triggers a fresh deploy.

## 4. Decisions to make

- **One stack is both dev and prod.** Deploying on every merge updates the site your real users use. Choose one:
  - **Accept it.** Fine at this scale; the PR checks are the gate.
  - **Add an approval step:** put the deploy job in a GitHub environment (e.g. `production`) with yourself as a required reviewer. Each deploy then waits for a click. Remember to change the role's trust `sub` condition to match the environment.
  - **Run separate dev and prod stacks.** That means parameterising `PlayDateStack` (table name, Cognito domain prefix, stack name) and deploying it twice. It's the most work, and only worth it if the user base grows.
- **Branch protection** on `main`: require `ci.yml` to pass before merging. Direct pushes (e.g. memory notes) would then need an admin bypass or a PR.
- **Email safety:** remote test runs send no email, because test users are `@example.com` and those addresses are skipped (verified in PD-45). If a CI deploy ever changes `SKIP_EMAIL_DOMAINS`, re-check this before running tests.
- **Cost:** private repos get 2,000 free Actions minutes a month. A full deploy run takes about 5 minutes (deploy about 1.5, remote tests about 1.5, plus setup), so this stays well within the free tier.

## 5. Suggested rollout

1. Add `ci.yml` and branch protection. No AWS changes needed; low risk.
2. Write `PlayDateCicdStack`, deploy it by hand, and set the GitHub variables.
3. Add `deploy.yml` with `workflow_dispatch` only, then run it manually a few times.
4. Once it's reliable, add the `push: main` trigger and stop deploying from your laptop. Keep local `cdk deploy` as a fallback.

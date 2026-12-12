# PlayDate Instructions

## Important Files
- `SPEC.md` contains most of the lower-level technical requirements for this project.

## Tech Stack
- Python 3.13 for API endpoint Lambdas
- AWS Serverless stack: API Gateway, Lambda, DynamoDB
- AWS CDK for defining and deploying infra
- Frontend: vanilla HTML/CSS/JS (no framework, no build step) in `web/`; API calls isolated in `web/api.js`
- Email notifications: DynamoDB Streams → notifier Lambda → mailbox.org SMTP (password in SSM `/playdate/smtp-password`)
- User auth: AWS Cognito email + password; admins create accounts (no social sign-in, no self sign-up)
- API will require authentication

## Configuration
- Use local `.env` files for storing secrets and config.
- AWS keys will be stored in .env file
- Always use a local Python virtual environment for development.

## Required Tools
This project will require tooling to talk to
- Atlassian JIRA
- GitHub
- AWS (CDK)


## Coding Guidelines
- For Python, use `uv` as the package manager. Do not use `pip` unless absolutely necessary.
- Follow all Python best practices for structuring projects.
- Use git for version control and checkpoints.
- Use type hints for function signatures and class definitions. And anywhere else where type hints improve readability.
- Use Ruff as a linter for Python.
- Keep the code simple. No over-engineering. Code should be simple and readable. 
- Limit code comments- this is not shared production code. Simpler is better.
- Always ensure that no sensitive files or data is committed to git- use `.gitignore` to exclude things like `.env` files, API keys, or other credentials.
- The agent may create GitHub pull requests, with **short** descriptions, and prompt the user before submitting the PR.
- For work tracked in JIRA, each feature branch and PR should correspond to a single JIRA work item. 


## Agent Resources
- store TODO lists, findings, and other useful information in the `memory` directory. user permission is not required to store data there.
- All AWS resources need to be created via CDK.
- Prompt the user when interacting with AWS.
- AWS access keys should already exist in the `.env`

## TODO
1. Check costs of using Cognito- there are < 10 users
1. ~~Email notifications~~ decided: mailbox.org SMTP from a Streams-triggered Lambda (PD-43, PD-45).
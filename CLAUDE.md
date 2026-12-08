# PlayDate Instructions

## Important Files
- `SPEC.md` contains most of the lower-level technical requirements for this project.

## Tech Stack
- Python 3.13 for API endpoint Lambdas
- AWS Serverless stack: API Gateway, Lambda, DynamoDB
- AWS CDK for defining and deploying infra
- Frontend- TODO: need to pick a front-end framework that is simple to hook up to API Gateway REST API
- Email notifications: Requires investigation
- User auth: AWS Cognito with social sign-in (GitHub, Google, Meta)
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
- Favor using the Python standard libraries over 3rd party packages. When in doubt, prompt me to make decisions about packages.
- We will use git for checkpointing, but only after achieving milestones. Prompt me to commit after we finish a task or feature.
- Keep the code simple. No over-engineering. Code should be simple and readable. 
- Limit code comments- this is not shared production code. Simpler is better.
- Always ensure that no sensitive files or data is committed to git- use `.gitignore` to exclude things like `.env` files, API keys, or other credentials.
- The agent may create GitHub pull requests, with **short** descriptions, and prompt the user before submitting the PR.
- Each project phase should be done in a new feature branch.
- 


## Agent Resources
- store TODO lists, findings, and other useful information in the `memory` directory. user permission is not required to store data there.
- All AWS resources need to be created via CDK.
- Prompt the user when interacting with AWS.
- AWS access keys should already exist in the `.env`

## TODO
1. Select a frontend framework
1. Check costs of using Cognito- there are < 10 users
1. Email notifications- the options I can think of are AWS SES, using my personal email (mailbox.org) from Lambda, or an offline process that I can invoke locally.
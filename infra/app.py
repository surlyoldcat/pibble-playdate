import os

import aws_cdk as cdk

from stack import PlayDateStack

for name in ("SMTP_USER", "SMTP_FROM"):
    if not os.environ.get(name):
        raise SystemExit(f"{name} is not set; load .env before running cdk")

app = cdk.App()
PlayDateStack(app, "PlayDateStack")
app.synth()

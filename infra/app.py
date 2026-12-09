import aws_cdk as cdk

from stack import PlayDateStack

app = cdk.App()
PlayDateStack(app, "PlayDateStack")
app.synth()

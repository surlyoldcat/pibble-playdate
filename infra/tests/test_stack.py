import aws_cdk as cdk
import pytest
from aws_cdk.assertions import Match, Template

from stack import ROUTES, PlayDateStack


@pytest.fixture(scope="module")
def template() -> Template:
    return Template.from_stack(PlayDateStack(cdk.App(), "Test"))


def test_table(template: Template) -> None:
    template.has_resource_properties(
        "AWS::DynamoDB::Table",
        {
            "TableName": "playdate",
            "BillingMode": "PAY_PER_REQUEST",
            "KeySchema": [
                {"AttributeName": "PK", "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            "GlobalSecondaryIndexes": [
                {
                    "IndexName": "GSI1",
                    "KeySchema": [
                        {"AttributeName": "GSI1PK", "KeyType": "HASH"},
                        {"AttributeName": "GSI1SK", "KeyType": "RANGE"},
                    ],
                    "Projection": {"ProjectionType": "ALL"},
                }
            ],
        },
    )
    template.has_resource("AWS::DynamoDB::Table", {"DeletionPolicy": "Delete"})


def test_lambda(template: Template) -> None:
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Handler": "playdate.router.lambda_handler",
            "Runtime": "python3.13",
            "Environment": {"Variables": {"TABLE_NAME": Match.any_value()}},
        },
    )


def test_routes(template: Template) -> None:
    expected = {f"{m.value} {path}" for path, methods in ROUTES for m in methods}
    assert len(expected) == 10
    routes = template.find_resources("AWS::ApiGatewayV2::Route")
    actual = {r["Properties"]["RouteKey"] for r in routes.values()}
    assert actual == expected


def test_outputs(template: Template) -> None:
    template.has_output("ApiUrl", {})
    template.has_output("TableName", {})


def test_cors(template: Template) -> None:
    template.has_resource_properties(
        "AWS::ApiGatewayV2::Api",
        {
            "CorsConfiguration": {
                "AllowOrigins": ["*"],
                "AllowMethods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                "AllowHeaders": ["Content-Type", "X-User-Id"],
                "MaxAge": 3600,
            }
        },
    )


def test_website_bucket(template: Template) -> None:
    template.has_resource(
        "AWS::S3::Bucket",
        {
            "Properties": {"WebsiteConfiguration": {"IndexDocument": "index.html"}},
            "DeletionPolicy": "Delete",
        },
    )
    template.has_resource_properties(
        "AWS::S3::BucketPolicy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [Match.object_like({"Action": "s3:GetObject", "Effect": "Allow", "Principal": {"AWS": "*"}})]
                )
            }
        },
    )
    template.resource_count_is("Custom::CDKBucketDeployment", 1)
    template.has_output("WebsiteUrl", {})

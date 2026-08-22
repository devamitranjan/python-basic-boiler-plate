import json
import os
import time
import zipfile
import tempfile
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

LOCALSTACK_ENDPOINT = os.getenv("LOCALSTACK_ENDPOINT_URL", "http://localhost:4566")
AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "demo-bucket")
QUEUE_NAME = os.getenv("SQS_QUEUE_NAME", "s3-events-queue")
FUNCTION_NAME = os.getenv("LAMBDA_FUNCTION_NAME", "s3-event-lambda")
LAMBDA_HANDLER = os.getenv("LAMBDA_HANDLER", "app.api.s3_event_lambda.lambda_handler")


def get_client(service: str):
    return boto3.client(
        service,
        region_name=AWS_REGION,
        endpoint_url=LOCALSTACK_ENDPOINT,
        aws_access_key_id="test",
        aws_secret_access_key="test",
        config=Config(signature_version="s3v4"),
    )


def create_lambda_zip() -> bytes:
    repo_root = Path(__file__).resolve().parents[1]
    temp_root = repo_root / ".tmp"
    temp_root.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="lambda-pkg-", dir=str(temp_root)))
    package_dir = tmp_dir / "app"
    package_dir.mkdir(parents=True, exist_ok=True)

    for item in (repo_root / "app").rglob("*"):
        if item.is_file() and not item.name.endswith(".pyc"):
            rel_path = item.relative_to(repo_root / "app")
            target = package_dir / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(item.read_bytes())

    archive_path = tmp_dir / "lambda.zip"
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_path in package_dir.rglob("*"):
            if file_path.is_file():
                archive.write(file_path, arcname=file_path.relative_to(tmp_dir))

    return archive_path.read_bytes()


def ensure_bucket(s3_client: Any) -> None:
    try:
        s3_client.create_bucket(Bucket=BUCKET_NAME)
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "BucketAlreadyOwnedByYou":
            raise


def ensure_queue(sqs_client: Any) -> tuple[str, str]:
    response = sqs_client.create_queue(QueueName=QUEUE_NAME)
    queue_url = response["QueueUrl"]
    attributes = sqs_client.get_queue_attributes(
        QueueUrl=queue_url,
        AttributeNames=["QueueArn"],
    )
    queue_arn = attributes["Attributes"]["QueueArn"]
    return queue_url, queue_arn


def attach_queue_policy(sqs_client: Any, queue_url: str, queue_arn: str) -> None:
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "AllowS3ToSend",
                "Effect": "Allow",
                "Principal": {"Service": "s3.amazonaws.com"},
                "Action": "sqs:SendMessage",
                "Resource": queue_arn,
                "Condition": {
                    "ArnLike": {"aws:SourceArn": f"arn:aws:s3:::{BUCKET_NAME}"},
                    "StringEquals": {"aws:SourceAccount": "000000000000"},
                },
            }
        ],
    }
    sqs_client.set_queue_attributes(
        QueueUrl=queue_url,
        Attributes={"Policy": json.dumps(policy)},
    )


def ensure_lambda(lambda_client: Any, code_zip: bytes) -> None:
    try:
        lambda_client.create_function(
            FunctionName=FUNCTION_NAME,
            Runtime="python3.11",
            Role="arn:aws:iam::000000000000:role/lambda-role",
            Handler=LAMBDA_HANDLER,
            Code={"ZipFile": code_zip},
            Timeout=30,
            Environment={"Variables": {"AWS_DEFAULT_REGION": AWS_REGION}},
        )
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ResourceConflictException":
            raise

        lambda_client.delete_function(FunctionName=FUNCTION_NAME)
        lambda_client.create_function(
            FunctionName=FUNCTION_NAME,
            Runtime="python3.11",
            Role="arn:aws:iam::000000000000:role/lambda-role",
            Handler=LAMBDA_HANDLER,
            Code={"ZipFile": code_zip},
            Timeout=30,
            Environment={"Variables": {"AWS_DEFAULT_REGION": AWS_REGION}},
        )


def ensure_event_source_mapping(lambda_client: Any, queue_arn: str) -> None:
    try:
        lambda_client.create_event_source_mapping(
            EventSourceArn=queue_arn,
            FunctionName=FUNCTION_NAME,
            Enabled=True,
            BatchSize=1,
        )
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") != "ResourceConflictException":
            raise


def configure_bucket_notification(s3_client: Any, queue_arn: str) -> None:
    notification_config = {
        "QueueConfigurations": [
            {
                "QueueArn": queue_arn,
                "Events": ["s3:ObjectCreated:*"],
            }
        ]
    }
    s3_client.put_bucket_notification_configuration(
        Bucket=BUCKET_NAME,
        NotificationConfiguration=notification_config,
    )


def upload_test_object(s3_client: Any) -> None:
    s3_client.put_object(Bucket=BUCKET_NAME, Key="uploads/test.png", Body=b"hello-from-localstack")


def wait_for_sqs_message(sqs_client: Any, queue_url: str, timeout_seconds: int = 15) -> dict[str, Any] | None:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        response = sqs_client.receive_message(
            QueueUrl=queue_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=2,
        )
        messages = response.get("Messages", [])
        if messages:
            sqs_client.delete_message(QueueUrl=queue_url, ReceiptHandle=messages[0]["ReceiptHandle"])
            return messages[0]
        time.sleep(1)
    return None


def main() -> None:
    s3_client = get_client("s3")
    sqs_client = get_client("sqs")
    lambda_client = get_client("lambda")

    ensure_bucket(s3_client)
    queue_url, queue_arn = ensure_queue(sqs_client)
    attach_queue_policy(sqs_client, queue_url, queue_arn)

    code_zip = create_lambda_zip()
    ensure_lambda(lambda_client, code_zip)
    ensure_event_source_mapping(lambda_client, queue_arn)
    configure_bucket_notification(s3_client, queue_arn)
    upload_test_object(s3_client)

    message = wait_for_sqs_message(sqs_client, queue_url)
    if message:
        print("SQS message received:")
        print(message["Body"])
    else:
        print("No SQS message received within the timeout window.")


if __name__ == "__main__":
    main()

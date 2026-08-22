import json
import unittest

from app.api.s3_event_lambda import lambda_handler


class S3EventLambdaTests(unittest.TestCase):
    def test_lambda_handler_logs_s3_metadata(self) -> None:
        event = {
            "Records": [
                {
                    "body": json.dumps(
                        {
                            "Records": [
                                {
                                    "eventName": "ObjectCreated:Put",
                                    "s3": {
                                        "bucket": {"name": "sample-bucket"},
                                        "object": {
                                            "key": "uploads/test.png",
                                            "size": 123,
                                            "eTag": '"abc123"',
                                        },
                                    },
                                }
                            ]
                        }
                    )
                }
            ]
        }

        with self.assertLogs(level="INFO") as captured:
            result = lambda_handler(event)

        self.assertEqual(result["status"], "processed")
        self.assertEqual(len(captured.records), 1)
        self.assertIn("ObjectCreated:Put", captured.output[0])
        self.assertIn("sample-bucket", captured.output[0])

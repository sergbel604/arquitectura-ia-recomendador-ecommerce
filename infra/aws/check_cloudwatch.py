"""Fetch CloudWatch metrics and logs for the deployed AWS SageMaker endpoint."""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone

import boto3


def inspect_cloudwatch(endpoint_name: str, region: str) -> None:
    cw = boto3.client("cloudwatch", region_name=region)
    logs = boto3.client("logs", region_name=region)

    end = datetime.now(timezone.utc)
    start = end - timedelta(hours=1)

    metrics_summary = {}
    for metric_name, stat in [("Invocations", "Sum"), ("ModelLatency", "Average"), ("Invocation4XXErrors", "Sum"), ("Invocation5XXErrors", "Sum")]:
        resp = cw.get_metric_statistics(
            Namespace="AWS/SageMaker",
            MetricName=metric_name,
            Dimensions=[
                {"Name": "EndpointName", "Value": endpoint_name},
                {"Name": "VariantName", "Value": "AllTraffic"},
            ],
            StartTime=start,
            EndTime=end,
            Period=60,
            Statistics=[stat],
        )
        metrics_summary[metric_name] = resp.get("Datapoints", [])

    log_group = f"/aws/sagemaker/Endpoints/{endpoint_name}"
    recent_events = []
    try:
        streams = logs.describe_log_streams(logGroupName=log_group, orderBy="LastEventTime", descending=True, limit=1)
        if streams.get("logStreams"):
            stream_name = streams["logStreams"][0]["logStreamName"]
            ev = logs.get_log_events(logGroupName=log_group, logStreamName=stream_name, limit=20)
            recent_events = [e["message"].strip() for e in ev.get("events", [])]
    except Exception as exc:
        recent_events = [f"Log group no disponible aún: {exc}"]

    print(json.dumps({"metrics": metrics_summary, "recent_logs": recent_events}, indent=2, default=str))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint-name", default=os.getenv("SAGEMAKER_ENDPOINT_NAME", "ep3-recommender-endpoint"))
    parser.add_argument("--region", default=os.getenv("AWS_REGION", "us-east-1"))
    args = parser.parse_args()
    inspect_cloudwatch(args.endpoint_name, args.region)

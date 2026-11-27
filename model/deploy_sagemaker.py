"""Deploy model.tar.gz to AWS S3 + SageMaker Real-Time Endpoint with Auto Scaling and CloudWatch check."""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

ROOT_DIR = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = ROOT_DIR / "artifacts"

# Official AWS Deep Learning Container PyTorch Inference image URI pattern (us-east-1 CPU)
DEFAULT_PYTORCH_INFERENCE_IMAGE = "763104351884.dkr.ecr.{region}.amazonaws.com/pytorch-inference:2.3.0-cpu-py311"


def ensure_bucket(s3_client, bucket: str, region: str) -> None:
    try:
        s3_client.head_bucket(Bucket=bucket)
    except ClientError:
        params = {"Bucket": bucket}
        if region != "us-east-1":
            params["CreateBucketConfiguration"] = {"LocationConstraint": region}
        s3_client.create_bucket(**params)
        s3_client.put_bucket_encryption(
            Bucket=bucket,
            ServerSideEncryptionConfiguration={
                "Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]
            },
        )
        print(f"[S3] Bucket creado con cifrado AES-256: {bucket}")


def deploy(
    bucket: str,
    role_arn: str,
    endpoint_name: str,
    region: str,
    instance_type: str,
    min_capacity: int,
    max_capacity: int,
) -> None:
    tar_path = ARTIFACTS_DIR / "model.tar.gz"
    if not tar_path.exists():
        raise FileNotFoundError(f"No existe {tar_path}. Ejecuta primero python model/train.py")

    s3 = boto3.client("s3", region_name=region)
    sm = boto3.client("sagemaker", region_name=region)
    sm_runtime = boto3.client("sagemaker-runtime", region_name=region)
    aas = boto3.client("application-autoscaling", region_name=region)

    ensure_bucket(s3, bucket, region)
    s3_key = f"models/{endpoint_name}/model.tar.gz"
    s3.upload_file(str(tar_path), bucket, s3_key)
    model_data_url = f"s3://{bucket}/{s3_key}"
    print(f"[S3] Modelo subido a {model_data_url}")

    ts = int(time.time())
    model_name = f"{endpoint_name}-model-{ts}"
    config_name = f"{endpoint_name}-cfg-{ts}"
    image_uri = os.getenv("SAGEMAKER_IMAGE_URI") or DEFAULT_PYTORCH_INFERENCE_IMAGE.format(region=region)

    sm.create_model(
        ModelName=model_name,
        PrimaryContainer={
            "Image": image_uri,
            "ModelDataUrl": model_data_url,
            "Environment": {"SAGEMAKER_PROGRAM": "inference.py"},
        },
        ExecutionRoleArn=role_arn,
    )
    print(f"[SageMaker] Model creado: {model_name}")

    sm.create_endpoint_config(
        EndpointConfigName=config_name,
        ProductionVariants=[
            {
                "VariantName": "AllTraffic",
                "ModelName": model_name,
                "InitialInstanceCount": min_capacity,
                "InstanceType": instance_type,
                "InitialVariantWeight": 1.0,
            }
        ],
    )
    print(f"[SageMaker] EndpointConfig creado: {config_name} ({instance_type})")

    try:
        sm.describe_endpoint(EndpointName=endpoint_name)
        sm.update_endpoint(EndpointName=endpoint_name, EndpointConfigName=config_name)
        print(f"[SageMaker] Actualizando endpoint existente: {endpoint_name}")
    except ClientError:
        sm.create_endpoint(EndpointName=endpoint_name, EndpointConfigName=config_name)
        print(f"[SageMaker] Creando endpoint nuevo: {endpoint_name}")

    print("[SageMaker] Esperando estado InService (puede tardar 3-6 minutos)...")
    waiter = sm.get_waiter("endpoint_in_service")
    waiter.wait(EndpointName=endpoint_name)
    print(f"[SageMaker] Endpoint {endpoint_name} en estado InService!")

    # Configure Auto Scaling
    resource_id = f"endpoint/{endpoint_name}/variant/AllTraffic"
    aas.register_scalable_target(
        ServiceNamespace="sagemaker",
        ResourceId=resource_id,
        ScalableDimension="sagemaker:variant:DesiredInstanceCount",
        MinCapacity=min_capacity,
        MaxCapacity=max_capacity,
    )
    aas.put_scaling_policy(
        PolicyName=f"{endpoint_name}-invocations-scaling",
        ServiceNamespace="sagemaker",
        ResourceId=resource_id,
        ScalableDimension="sagemaker:variant:DesiredInstanceCount",
        PolicyType="TargetTrackingScaling",
        TargetTrackingScalingPolicyConfiguration={
            "TargetValue": 50.0,
            "PredefinedMetricSpecification": {"PredefinedMetricType": "SageMakerVariantInvocationsPerInstance"},
            "ScaleInCooldown": 300,
            "ScaleOutCooldown": 60,
        },
    )
    print(f"[AutoScaling] Política configurada (min={min_capacity}, max={max_capacity})")

    # Smoke test invocation
    payload = {"user_idx": 12, "top_k": 5, "session_categories": ["Electronica"]}
    resp = sm_runtime.invoke_endpoint(
        EndpointName=endpoint_name,
        ContentType="application/json",
        Body=json.dumps(payload).encode("utf-8"),
    )
    result = json.loads(resp["Body"].read().decode("utf-8"))
    print("[Smoke Test SageMaker] Respuesta:", json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Despliega modelo PyTorch en AWS SageMaker con Auto Scaling.")
    parser.add_argument("--bucket", default=os.getenv("AWS_S3_BUCKET", "ep3-ecommerce-recommender-bucket"))
    parser.add_argument("--role-arn", default=os.getenv("SAGEMAKER_ROLE_ARN", ""))
    parser.add_argument("--endpoint-name", default=os.getenv("SAGEMAKER_ENDPOINT_NAME", "ep3-recommender-endpoint"))
    parser.add_argument("--region", default=os.getenv("AWS_REGION", "us-east-1"))
    parser.add_argument("--instance-type", default=os.getenv("SAGEMAKER_INSTANCE_TYPE", "ml.t2.medium"))
    parser.add_argument("--min-capacity", type=int, default=1)
    parser.add_argument("--max-capacity", type=int, default=3)
    args = parser.parse_args()

    if not args.role_arn:
        raise SystemExit("Debes especificar --role-arn o SAGEMAKER_ROLE_ARN en .env")
    deploy(
        bucket=args.bucket,
        role_arn=args.role_arn,
        endpoint_name=args.endpoint_name,
        region=args.region,
        instance_type=args.instance_type,
        min_capacity=args.min_capacity,
        max_capacity=args.max_capacity,
    )

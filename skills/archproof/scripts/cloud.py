"""Find the cloud services and infrastructure a repo uses, and their icons.

Used by scaffold.py (to add services to the map with the line that proves each),
build.py (to embed provider logos) and export.py (to write a Diagrams file).

Icons are named the way the Diagrams library (diagrams.mingrammer.com) names its
node classes, for example "aws.storage.S3" or "onprem.inmemory.Redis". Archproof
ships no logos itself: once setup.py has installed the `diagrams` package, build.py
reads the PNG that package ships for each icon and embeds it in the page. Without
it, the map shows a plain glyph and the provider's name instead.

Run it on its own to see what it finds:  python3 cloud.py <repo>
"""
import base64
import importlib
import json
import os
import re
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deps  # noqa: E402,F401  (puts setup.py's package folder on sys.path)


def _isfile(p):
    """is_file() that treats an unreadable path (permissions, sandbox, broken link) as absent instead of crashing."""
    try:
        return p.is_file()
    except OSError:
        return False

# ---------- the catalogue: what each service is called and which icon it uses ----------

# AWS service names as boto3, the JS SDK v3 (@aws-sdk/client-<name>) and the Go SDK v2 spell them.
AWS = {
    "s3": ("aws.storage.S3", "Amazon S3"),
    "sqs": ("aws.integration.SQS", "Amazon SQS"),
    "sns": ("aws.integration.SNS", "Amazon SNS"),
    "dynamodb": ("aws.database.Dynamodb", "DynamoDB"),
    "lambda": ("aws.compute.Lambda", "AWS Lambda"),
    "kinesis": ("aws.analytics.Kinesis", "Kinesis"),
    "firehose": ("aws.analytics.KinesisDataFirehose", "Firehose"),
    "events": ("aws.integration.Eventbridge", "EventBridge"),
    "eventbridge": ("aws.integration.Eventbridge", "EventBridge"),
    "secretsmanager": ("aws.security.SecretsManager", "Secrets Manager"),
    "secrets-manager": ("aws.security.SecretsManager", "Secrets Manager"),
    "ses": ("aws.engagement.SimpleEmailServiceSes", "Amazon SES"),
    "sesv2": ("aws.engagement.SimpleEmailServiceSes", "Amazon SES"),
    "cognito-idp": ("aws.security.Cognito", "Cognito"),
    "cognito-identity-provider": ("aws.security.Cognito", "Cognito"),
    "stepfunctions": ("aws.integration.StepFunctions", "Step Functions"),
    "sfn": ("aws.integration.StepFunctions", "Step Functions"),
    "rds": ("aws.database.RDS", "Amazon RDS"),
    "rds-data": ("aws.database.RDS", "Amazon RDS"),
    "elasticache": ("aws.database.ElasticacheForRedis", "ElastiCache"),
    "ecs": ("aws.compute.ECS", "Amazon ECS"),
    "ec2": ("aws.compute.EC2", "Amazon EC2"),
    "sagemaker": ("aws.ml.Sagemaker", "SageMaker"),
    "sagemaker-runtime": ("aws.ml.Sagemaker", "SageMaker"),
    "bedrock": ("aws.ml.Bedrock", "Bedrock"),
    "bedrock-runtime": ("aws.ml.Bedrock", "Bedrock"),
    "textract": ("aws.ml.Textract", "Textract"),
    "rekognition": ("aws.ml.Rekognition", "Rekognition"),
    "comprehend": ("aws.ml.Comprehend", "Comprehend"),
    "polly": ("aws.ml.Polly", "Polly"),
    "transcribe": ("aws.ml.Transcribe", "Transcribe"),
    "athena": ("aws.analytics.Athena", "Athena"),
    "glue": ("aws.analytics.Glue", "AWS Glue"),
    "kms": ("aws.security.KMS", "AWS KMS"),
    "ssm": ("aws.management.SystemsManager", "Systems Manager"),
    "cloudwatch": ("aws.management.Cloudwatch", "CloudWatch"),
    "logs": ("aws.management.Cloudwatch", "CloudWatch"),
    "cloudwatch-logs": ("aws.management.Cloudwatch", "CloudWatch"),
    "apigateway": ("aws.network.APIGateway", "API Gateway"),
}

# Packages whose import alone says which service the code talks to (prefix match on the import path).
PACKAGES = [
    # Python
    ("redis", "onprem.inmemory.Redis", "Redis"),
    ("aioredis", "onprem.inmemory.Redis", "Redis"),
    ("psycopg2", "onprem.database.Postgresql", "PostgreSQL"),
    ("psycopg", "onprem.database.Postgresql", "PostgreSQL"),
    ("asyncpg", "onprem.database.Postgresql", "PostgreSQL"),
    ("pymysql", "onprem.database.Mysql", "MySQL"),
    ("MySQLdb", "onprem.database.Mysql", "MySQL"),
    ("mysql.connector", "onprem.database.Mysql", "MySQL"),
    ("pymongo", "onprem.database.Mongodb", "MongoDB"),
    ("motor", "onprem.database.Mongodb", "MongoDB"),
    ("kafka", "onprem.queue.Kafka", "Kafka"),
    ("confluent_kafka", "onprem.queue.Kafka", "Kafka"),
    ("aiokafka", "onprem.queue.Kafka", "Kafka"),
    ("pika", "onprem.queue.Rabbitmq", "RabbitMQ"),
    ("aio_pika", "onprem.queue.Rabbitmq", "RabbitMQ"),
    ("celery", "onprem.queue.Celery", "Celery"),
    ("elasticsearch", "elastic.elasticsearch.Elasticsearch", "Elasticsearch"),
    ("google.cloud.storage", "gcp.storage.GCS", "Cloud Storage"),
    ("google.cloud.pubsub", "gcp.analytics.Pubsub", "Pub/Sub"),
    ("google.cloud.bigquery", "gcp.analytics.Bigquery", "BigQuery"),
    ("google.cloud.firestore", "gcp.database.Firestore", "Firestore"),
    ("azure.storage.blob", "azure.storage.BlobStorage", "Blob Storage"),
    ("azure.servicebus", "azure.integration.ServiceBus", "Service Bus"),
    ("azure.cosmos", "azure.database.CosmosDb", "Cosmos DB"),
    # JavaScript / TypeScript
    ("ioredis", "onprem.inmemory.Redis", "Redis"),
    ("pg", "onprem.database.Postgresql", "PostgreSQL"),
    ("postgres", "onprem.database.Postgresql", "PostgreSQL"),
    ("mysql2", "onprem.database.Mysql", "MySQL"),
    ("mysql", "onprem.database.Mysql", "MySQL"),
    ("mongodb", "onprem.database.Mongodb", "MongoDB"),
    ("mongoose", "onprem.database.Mongodb", "MongoDB"),
    ("kafkajs", "onprem.queue.Kafka", "Kafka"),
    ("amqplib", "onprem.queue.Rabbitmq", "RabbitMQ"),
    ("@google-cloud/storage", "gcp.storage.GCS", "Cloud Storage"),
    ("@google-cloud/pubsub", "gcp.analytics.Pubsub", "Pub/Sub"),
    ("@google-cloud/bigquery", "gcp.analytics.Bigquery", "BigQuery"),
    ("@google-cloud/firestore", "gcp.database.Firestore", "Firestore"),
    ("@azure/storage-blob", "azure.storage.BlobStorage", "Blob Storage"),
    ("@azure/service-bus", "azure.integration.ServiceBus", "Service Bus"),
    ("@azure/cosmos", "azure.database.CosmosDb", "Cosmos DB"),
    ("@elastic/elasticsearch", "elastic.elasticsearch.Elasticsearch", "Elasticsearch"),
    # Go
    ("github.com/redis/go-redis", "onprem.inmemory.Redis", "Redis"),
    ("github.com/go-redis/redis", "onprem.inmemory.Redis", "Redis"),
    ("github.com/jackc/pgx", "onprem.database.Postgresql", "PostgreSQL"),
    ("github.com/lib/pq", "onprem.database.Postgresql", "PostgreSQL"),
    ("go.mongodb.org/mongo-driver", "onprem.database.Mongodb", "MongoDB"),
    ("github.com/segmentio/kafka-go", "onprem.queue.Kafka", "Kafka"),
    ("cloud.google.com/go/storage", "gcp.storage.GCS", "Cloud Storage"),
    ("cloud.google.com/go/pubsub", "gcp.analytics.Pubsub", "Pub/Sub"),
]

# Terraform resource types.
TERRAFORM = {
    "aws_lambda_function": "lambda", "aws_s3_bucket": "s3", "aws_sqs_queue": "sqs", "aws_sns_topic": "sns",
    "aws_dynamodb_table": "dynamodb", "aws_db_instance": "rds", "aws_rds_cluster": "rds",
    "aws_elasticache_cluster": "elasticache", "aws_elasticache_replication_group": "elasticache",
    "aws_api_gateway_rest_api": "apigateway", "aws_apigatewayv2_api": "apigateway",
    "aws_ecs_service": "ecs", "aws_instance": "ec2", "aws_cognito_user_pool": "cognito-idp",
    "aws_kinesis_stream": "kinesis", "aws_sfn_state_machine": "sfn", "aws_cloudwatch_event_rule": "events",
    "aws_secretsmanager_secret": "secretsmanager",
}
TERRAFORM_OTHER = {
    "aws_cloudfront_distribution": ("aws.network.CloudFront", "CloudFront"),
    "aws_lb": ("aws.network.ELB", "Load Balancer"), "aws_alb": ("aws.network.ELB", "Load Balancer"),
    "aws_ecr_repository": ("aws.compute.ECR", "Amazon ECR"), "aws_eks_cluster": ("aws.compute.EKS", "Amazon EKS"),
    "google_storage_bucket": ("gcp.storage.GCS", "Cloud Storage"),
    "google_cloud_run_service": ("gcp.compute.Run", "Cloud Run"), "google_cloud_run_v2_service": ("gcp.compute.Run", "Cloud Run"),
    "google_cloudfunctions_function": ("gcp.compute.Functions", "Cloud Functions"),
    "google_cloudfunctions2_function": ("gcp.compute.Functions", "Cloud Functions"),
    "google_pubsub_topic": ("gcp.analytics.Pubsub", "Pub/Sub"), "google_bigquery_dataset": ("gcp.analytics.Bigquery", "BigQuery"),
    "google_sql_database_instance": ("gcp.database.SQL", "Cloud SQL"), "google_container_cluster": ("gcp.compute.GKE", "GKE"),
    "azurerm_storage_account": ("azure.storage.StorageAccounts", "Storage Account"),
    "azurerm_linux_function_app": ("azure.compute.FunctionApps", "Function App"),
    "azurerm_windows_function_app": ("azure.compute.FunctionApps", "Function App"),
    "azurerm_function_app": ("azure.compute.FunctionApps", "Function App"),
    "azurerm_servicebus_namespace": ("azure.integration.ServiceBus", "Service Bus"),
    "azurerm_cosmosdb_account": ("azure.database.CosmosDb", "Cosmos DB"),
    "azurerm_kubernetes_cluster": ("azure.compute.AKS", "AKS"),
}

# Container images in docker-compose files (substring of the image name).
IMAGES = [
    ("postgres", "onprem.database.Postgresql", "PostgreSQL"), ("redis", "onprem.inmemory.Redis", "Redis"),
    ("mysql", "onprem.database.Mysql", "MySQL"), ("mariadb", "onprem.database.Mariadb", "MariaDB"),
    ("mongo", "onprem.database.Mongodb", "MongoDB"), ("rabbitmq", "onprem.queue.Rabbitmq", "RabbitMQ"),
    ("kafka", "onprem.queue.Kafka", "Kafka"), ("nginx", "onprem.network.Nginx", "nginx"),
    ("elasticsearch", "elastic.elasticsearch.Elasticsearch", "Elasticsearch"),
    ("grafana", "onprem.monitoring.Grafana", "Grafana"), ("prometheus", "onprem.monitoring.Prometheus", "Prometheus"),
    ("memcached", "onprem.inmemory.Memcached", "Memcached"), ("traefik", "onprem.network.Traefik", "Traefik"),
]

PROVIDERS = {"aws": "AWS", "gcp": "Google Cloud", "azure": "Azure", "k8s": "Kubernetes", "elastic": "Elastic",
             "onprem": "", "saas": "", "programming": "", "generic": ""}

# A service in the code and a declaration in Terraform that are the same thing (Redis on ElastiCache).
EQUIVALENT = {"redis": ("elasticacheforredis",), "postgresql": ("rds",), "mysql": ("rds",)}

PY_IMPORT = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))")
JS_IMPORT = re.compile(r"""(?:from\s+|require\(\s*|import\(\s*)['"]([^'"]+)['"]""")
GO_IMPORT = re.compile(r'^\s*(?:import\s+)?(?:\w+\s+)?"([^"]+)"')
BOTO = re.compile(r"""\.(?:client|resource)\(\s*['"]([a-z0-9-]+)['"]""")
AWS_V2 = re.compile(r"\bnew\s+AWS\.(\w+)\(")
TF_RESOURCE = re.compile(r'^\s*resource\s+"([a-z0-9_]+)"\s+"([\w-]+)"')
IMAGE = re.compile(r"^\s*image:\s*['\"]?([\w./:@-]+)")


def provider(icon):
    """'aws.storage.S3' -> 'AWS'; '' for on-prem and generic icons."""
    return PROVIDERS.get(icon.split(".")[0], "")


def key_of(icon, name):
    return re.sub(r"[^a-z0-9]+", "-", (icon.split(".")[-1] + "-" + name).lower()).strip("-") if name else \
        re.sub(r"[^a-z0-9]+", "-", icon.split(".")[-1].lower())


def detect_code(files, text):
    """Services the code itself talks to, each with the first line that proves it.

    Returns {key: {"icon", "label", "uses": {file: {"file", "lines", "match"}}, "packages": set()}}.
    `packages` are the import roots this covers, so the scaffold can drop them from its library list.
    """
    found = {}

    def add(icon, label, f, i, line, package=None):
        k = key_of(icon, "")
        s = found.setdefault(k, {"icon": icon, "label": label, "uses": {}, "packages": set()})
        s["uses"].setdefault(f, {"file": f, "lines": str(i), "match": line.strip()[:120]})
        if package:
            s["packages"].add(package)

    for f in files:
        ext = PurePosixPath(f).suffix
        lines = text[f]
        boto = any(re.search(r"\b(boto3|aioboto3|botocore)\b", l) for l in lines) if ext == ".py" else False
        for i, line in enumerate(lines, 1):
            targets = []
            if ext == ".py":
                m = PY_IMPORT.match(line)
                if m:
                    targets.append(m.group(1) or m.group(2))
                    if m.group(1):  # from google.cloud import storage, pubsub_v1 -> google.cloud.storage, ...
                        names = re.sub(r"#.*", "", line.split(" import ", 1)[1]).strip(" ()\\\n")
                        targets += [m.group(1) + "." + n.split(" as ")[0].strip() for n in names.split(",") if n.strip()]
                if boto:
                    for svc in BOTO.findall(line):
                        if svc in AWS:
                            add(*AWS[svc], f, i, line, "boto3")
            elif ext in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"):
                targets += JS_IMPORT.findall(line)
                for cls in AWS_V2.findall(line):
                    svc = cls.lower()
                    if svc in AWS:
                        add(*AWS[svc], f, i, line, "aws-sdk")
            elif ext == ".go":
                m = GO_IMPORT.match(line)
                if m:
                    targets.append(m.group(1))
            for t in targets:
                aws = re.match(r"@aws-sdk/client-([a-z0-9-]+)$", t) or re.match(r"github\.com/aws/aws-sdk-go-v2/service/([a-z0-9]+)$", t)
                if aws and aws.group(1) in AWS:
                    add(*AWS[aws.group(1)], f, i, line, "/".join(t.split("/")[:2]) if t.startswith("@") else t)
                    continue
                for pkg, icon, label in PACKAGES:
                    if t == pkg or (t.startswith(pkg) and t[len(pkg)] in "._/-"):
                        root = "/".join(t.split("/")[:2]) if t.startswith("@") else t.split("/")[0].split(".")[0]
                        add(icon, label, f, i, line, root)
                        break
    return found


def detect_infra(repo, skip=lambda rel: False):
    """Cloud resources declared in Terraform and services in docker-compose files.

    Returns a list of {"key", "icon", "label", "name", "file", "lines"} where lines is the declaration's range.
    """
    repo = Path(repo)
    out = []
    for p in sorted(repo.rglob("*")):
        rel = p.relative_to(repo).as_posix()
        if not _isfile(p) or skip(rel) or any(part.startswith(".") or part in ("node_modules", "vendor") for part in p.relative_to(repo).parts[:-1]):
            continue
        name = p.name.lower()
        if name.endswith(".tf"):
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
            for i, line in enumerate(lines, 1):
                m = TF_RESOURCE.match(line)
                if not m:
                    continue
                typ, res = m.groups()
                if typ in TERRAFORM:
                    icon, label = AWS[TERRAFORM[typ]]
                elif typ in TERRAFORM_OTHER:
                    icon, label = TERRAFORM_OTHER[typ]
                else:
                    continue
                end = i
                depth = 0
                for j in range(i, len(lines) + 1):  # the resource block ends where its braces balance
                    depth += lines[j - 1].count("{") - lines[j - 1].count("}")
                    if depth <= 0 and "{" in "".join(lines[i - 1:j]):
                        end = j
                        break
                out.append({"key": key_of(icon, ""), "icon": icon, "label": label, "name": res, "file": rel, "lines": f"{i}-{end}"})
        elif re.match(r"(docker-)?compose(\.[\w-]+)?\.ya?ml$", name):
            for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                m = IMAGE.match(line)
                if not m:
                    continue
                image = m.group(1).split(":")[0].split("@")[0].split("/")[-1]
                for sub, icon, label in IMAGES:
                    if sub in image:
                        out.append({"key": key_of(icon, ""), "icon": icon, "label": label, "name": image, "file": rel, "lines": str(i)})
                        break
    return out


def handler_file(repo, decl, files):
    """The repo file a declared function runs (a Lambda's handler = "pkg.mod.fn"), or None."""
    if decl["icon"] not in ("aws.compute.Lambda", "gcp.compute.Functions", "azure.compute.FunctionApps"):
        return None
    a, b = (int(x) for x in (decl["lines"].split("-") + [decl["lines"]])[:2])
    block = (Path(repo) / decl["file"]).read_text(encoding="utf-8", errors="replace").splitlines()[a - 1:b]
    m = next((re.search(r'^\s*(?:handler|entry_point)\s*=\s*"([\w.]+)"', l) for l in block if re.search(r'^\s*(?:handler|entry_point)\s*=', l)), None)
    if not m:
        return None
    parts = m.group(1).split(".")
    for k in range(len(parts) - 1, 0, -1):
        for ext in (".py", ".js", ".ts", ".mjs"):
            cand = "/".join(parts[:k]) + ext
            if cand in files:
                return cand
    return None


# ---------- icons from the Diagrams package ----------

def icon_class(icon):
    """The Diagrams node class for an icon name, or None when Diagrams isn't installed or has no such node."""
    if not re.match(r"^[a-z0-9]+\.[a-z0-9]+\.[A-Za-z0-9_]+$", icon or ""):
        return None
    mod, cls = icon.rsplit(".", 1)
    try:
        return getattr(importlib.import_module("diagrams." + mod), cls, None)
    except Exception:
        return None


def icon_file(icon):
    """Path of the PNG the Diagrams package ships for this icon, or None."""
    cls = icon_class(icon)
    if cls is None or not all(getattr(cls, a, None) for a in ("_icon", "_provider", "_type")):
        return None
    import diagrams  # noqa: imported for its location only
    base = Path(diagrams.__file__).resolve().parent.parent / "resources"
    p = base / cls._provider / cls._type / cls._icon
    return p if _isfile(p) else None


def icon_data(icons):
    """{icon: data URI} for every icon the Diagrams package can supply."""
    out = {}
    for icon in sorted(set(icons)):
        p = icon_file(icon)
        if p:
            out[icon] = "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode("ascii")
    return out


def diagrams_installed():
    try:
        importlib.import_module("diagrams")
        return True
    except Exception:
        return False


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__.strip())
    root = Path(sys.argv[1])
    code_ext = (".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go")
    files = [p.relative_to(root).as_posix() for p in root.rglob("*") if _isfile(p) and p.suffix in code_ext
             and not any(x.startswith(".") or x in ("node_modules", "vendor") for x in p.relative_to(root).parts)]
    text = {f: (root / f).read_text(encoding="utf-8", errors="replace").splitlines() for f in files}
    code = detect_code(files, text)
    infra = detect_infra(root)
    print(json.dumps({"code": {k: {**v, "packages": sorted(v["packages"])} for k, v in code.items()}, "infra": infra,
                      "diagrams_installed": diagrams_installed()}, indent=1))

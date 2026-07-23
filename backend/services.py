import os
import json
import requests
import boto3
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://3.89.69.103:9090")
APP_SERVERS = [ip.strip() for ip in os.getenv("APP_SERVER_IPS", "").split(",") if ip.strip()]
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "amazon.nova-pro-v1:0")

# Boto3 Clients
ec2_client = boto3.client("ec2", region_name=AWS_REGION)
bedrock_client = boto3.client("bedrock-runtime", region_name=AWS_REGION)
pricing_client = boto3.client("pricing", region_name="us-east-1")


def get_instance_type_details(instance_types: list) -> dict:
    """
    Fetches official hardware specs (vCPU, Memory in GiB, CPU Architecture)
    directly from AWS EC2 API for a given list of instance types to avoid LLM hallucinations.
    """
    specs_map = {}
    valid_types = [it for it in instance_types if it and it != "Unknown"]
    if not valid_types:
        return specs_map

    try:
        response = ec2_client.describe_instance_types(InstanceTypes=valid_types)
        for info in response.get("InstanceTypes", []):
            itype = info["InstanceType"]
            vcpus = info["VCpuInfo"]["DefaultVCpus"]
            mem_mib = info["MemoryInfo"]["SizeInMiB"]
            mem_gib = round(mem_mib / 1024, 2)
            archs = info["ProcessorInfo"]["SupportedArchitectures"]

            specs_map[itype] = {
                "vCPU": vcpus,
                "memory_gib": mem_gib,
                "supported_architectures": archs
            }
    except Exception as e:
        print(f"Error describing instance types: {e}")

    return specs_map


def fetch_ec2_metadata(ip_addresses: list) -> dict:
    """
    Dynamically fetches Instance ID, Instance Type, State, Architecture, 
    and Region details for a list of IP addresses from AWS EC2 API.
    """
    metadata_map = {}
    
    try:
        response = ec2_client.describe_instances(
            Filters=[
                {
                    'Name': 'network-interface.addresses.association.public-ip',
                    'Values': ip_addresses
                }
            ]
        )

        for reservation in response.get('Reservations', []):
            for inst in reservation.get('Instances', []):
                pub_ip = inst.get('PublicIpAddress')
                priv_ip = inst.get('PrivateIpAddress')
                
                target_ip = pub_ip if pub_ip in ip_addresses else priv_ip
                if target_ip:
                    metadata_map[target_ip] = {
                        "instance_id": inst.get("InstanceId"),
                        "instance_type": inst.get("InstanceType"),
                        "architecture": inst.get("Architecture"),
                        "availability_zone": inst.get("Placement", {}).get("AvailabilityZone"),
                        "state": inst.get("State", {}).get("Name"),
                        "platform": inst.get("PlatformDetails", "Linux/UNIX"),
                        "launch_time": str(inst.get("LaunchTime")),
                        "tags": {t['Key']: t['Value'] for t in inst.get('Tags', [])}
                    }

        # Fallback placeholder values for missing IPs
        for ip in ip_addresses:
            if ip not in metadata_map:
                metadata_map[ip] = {
                    "instance_id": "Unknown (Non-EC2 / External)",
                    "instance_type": "Unknown",
                    "architecture": "x86_64",
                    "availability_zone": AWS_REGION,
                    "state": "unknown",
                    "platform": "Linux/UNIX",
                    "tags": {}
                }

    except Exception as e:
        print(f"Error fetching EC2 metadata: {e}")
        for ip in ip_addresses:
            metadata_map[ip] = {
                "instance_id": "Access Denied / Error",
                "instance_type": "Unknown",
                "architecture": "x86_64",
                "availability_zone": AWS_REGION,
                "state": "unknown",
                "platform": "Linux/UNIX",
                "tags": {}
            }

    return metadata_map


def fetch_prometheus_metrics(days: int = 1) -> dict:
    """Queries Prometheus metrics per server IP and structures real time-series data for UI graphs."""
    end_time = datetime.now()
    start_time = end_time - timedelta(days=days)
    step = "1h"

    ip_regex = "|".join([f"{ip}:9100" for ip in APP_SERVERS])
    cpu_query = f"100 - (avg by (instance) (irate(node_cpu_seconds_total{{mode='idle', instance=~'{ip_regex}'}}[5m])) * 100)"
    mem_query = f"(1 - (node_memory_MemAvailable_bytes{{instance=~'{ip_regex}'}} / node_memory_MemTotal_bytes{{instance=~'{ip_regex}'}})) * 100"

    metrics_result = {}

    for ip in APP_SERVERS:
        instance_key = f"{ip}:9100"
        
        cpu_res = requests.get(
            f"{PROMETHEUS_URL}/api/v1/query_range",
            params={"query": cpu_query, "start": start_time.timestamp(), "end": end_time.timestamp(), "step": step}
        ).json()

        mem_res = requests.get(
            f"{PROMETHEUS_URL}/api/v1/query_range",
            params={"query": mem_query, "start": start_time.timestamp(), "end": end_time.timestamp(), "step": step}
        ).json()

        cpu_values = [float(v[1]) for r in cpu_res.get("data", {}).get("result", []) if r["metric"].get("instance") == instance_key for v in r["values"]]
        mem_values = [float(v[1]) for r in mem_res.get("data", {}).get("result", []) if r["metric"].get("instance") == instance_key for v in r["values"]]

        # Build real timestamped time-series points for Recharts graph UI
        history_points = []
        for i in range(len(cpu_values)):
            point_time = (start_time + timedelta(hours=i)).strftime("%H:%M")
            history_points.append({
                "time": point_time,
                "cpu": round(cpu_values[i], 2),
                "mem": round(mem_values[i], 2) if i < len(mem_values) else 0.0
            })

        metrics_result[ip] = {
            "cpu_avg_percent": round(sum(cpu_values) / len(cpu_values), 2) if cpu_values else 0.0,
            "cpu_max_percent": round(max(cpu_values), 2) if cpu_values else 0.0,
            "mem_avg_percent": round(sum(mem_values) / len(mem_values), 2) if mem_values else 0.0,
            "mem_max_percent": round(max(mem_values), 2) if mem_values else 0.0,
            "samples_count": len(cpu_values),
            "history": history_points
        }

    return metrics_result


def fetch_aws_instance_pricing(instance_type: str, region_name: str = "US East (N. Virginia)") -> float:
    """Retrieves live On-Demand hourly cost using the official AWS Pricing API."""
    if instance_type == "Unknown":
        return 0.10
    try:
        response = pricing_client.get_products(
            ServiceCode='AmazonEC2',
            Filters=[
                {'Type': 'TERM_MATCH', 'Field': 'instanceType', 'Value': instance_type},
                {'Type': 'TERM_MATCH', 'Field': 'location', 'Value': region_name},
                {'Type': 'TERM_MATCH', 'Field': 'operatingSystem', 'Value': 'Linux'},
                {'Type': 'TERM_MATCH', 'Field': 'preInstalledSw', 'Value': 'NA'},
                {'Type': 'TERM_MATCH', 'Field': 'capacitystatus', 'Value': 'Used'},
            ],
            MaxResults=1
        )
        price_item = json.loads(response['PriceList'][0])
        terms = price_item['terms']['OnDemand']
        price_dimension = list(terms.values())[0]['priceDimensions']
        price_per_hour = list(price_dimension.values())[0]['pricePerUnit']['USD']
        return float(price_per_hour)
    except Exception:
        return 0.10


def run_llm_cost_analysis(metrics: dict, ec2_metadata: dict, headroom_percent: int = 30) -> str:
    """Sends telemetry + dynamic metadata + official instance specs to Bedrock Nova."""
    
    # Extract current instance types
    current_types = list(set([m.get("instance_type") for m in ec2_metadata.values() if m.get("instance_type")]))
    
    # Candidate reference pool to query official specs for
    target_candidates = [
        "t4g.nano", "t4g.micro", "t4g.small", "t4g.medium", "t4g.large", 
        "t3.nano", "t3.micro", "t3.small", "t3.medium", "t3.large"
    ]
    all_types = list(set(current_types + target_candidates))
    
    # Fetch official vCPU and RAM from AWS EC2 Describe API
    official_specs = get_instance_type_details(all_types)
    
    server_profiles = []
    for ip, data in metrics.items():
        meta = ec2_metadata.get(ip, {})
        inst_type = meta.get("instance_type", "Unknown")
        curr_price = fetch_aws_instance_pricing(inst_type)
        monthly_cost = round(curr_price * 730, 2)
        
        server_profiles.append({
            "ip": ip,
            "instance_id": meta.get("instance_id"),
            "current_instance_type": inst_type,
            "current_hardware_specs": official_specs.get(inst_type, {}),
            "architecture": meta.get("architecture"),
            "availability_zone": meta.get("availability_zone"),
            "current_hourly_cost_usd": curr_price,
            "current_estimated_monthly_cost_usd": monthly_cost,
            "telemetry_summary": data
        })

    prompt = f"""
You are an expert AWS Cloud Architect and Financial Operations (FinOps) Specialist.

### Input Data:

1. **Current Server Telemetry & Specs**:
{json.dumps(server_profiles, indent=2)}

2. **Official AWS Instance Hardware Reference Catalog (TRUTH SOURCE FOR VCPU & MEMORY)**:
{json.dumps(official_specs, indent=2)}

---

### Strict Guidelines:
1. **Zero-Hallucination Specs**: You MUST use the vCPU and memory_gib values provided in the "Official AWS Instance Hardware Reference Catalog" for all recommended instance types. Do NOT state incorrect RAM sizes.
2. **Architecture Compatibility Warning**: If recommending a Graviton instance (e.g., `t4g.*`, `c7g.*`, `m7g.*`) for a server currently running on `x86_64` architecture, explicitly state in the analysis that application binaries/containers must be recompiled for Arm64 architecture.
3. **Capacity & Safety Headroom**: Maintain a {headroom_percent}% safety headroom above peak CPU and memory usage when rightsizing (Multiplier = {round(1 + (headroom_percent / 100), 2)}x).
4. **Calculations**: Monthly cost = Hourly Rate * 730. Show dollar savings and percentage changes clearly.
5. **Output Structure**:
   - **Utilization Summary**
   - **Rightsizing Recommendations**
   - **Official Cost Breakdown**
   - **Actionable Markdown Summary Table**
"""

    response = bedrock_client.converse(
        modelId=BEDROCK_MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"temperature": 0.1, "maxTokens": 2048}
    )

    return response['output']['message']['content'][0]['text']
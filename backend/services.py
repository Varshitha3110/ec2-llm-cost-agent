import os
import json
import requests
import boto3
import numpy as np
from datetime import datetime, timedelta
from functools import lru_cache
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://3.89.69.103:9090")
APP_SERVERS = [ip.strip() for ip in os.getenv("APP_SERVER_IPS", "").split(",") if ip.strip()]
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "amazon.nova-pro-v1:0")

# Candidate families for rightsizing recommendations
TARGET_INSTANCE_FAMILIES = ["t3", "t4g", "m6g", "c6g"]

# Regional mapping helper for AWS Pricing API
REGION_LOCATION_MAP = {
    "us-east-1": "US East (N. Virginia)",
    "us-east-2": "US East (Ohio)",
    "us-west-1": "US West (N. California)",
    "us-west-2": "US West (Oregon)",
    "eu-west-1": "EU (Ireland)",
    "eu-central-1": "EU (Frankfurt)",
    "ap-south-1": "Asia Pacific (Mumbai)",
    "ap-southeast-1": "Asia Pacific (Singapore)",
    "ap-northeast-1": "Asia Pacific (Tokyo)",
}

# Fallback prices to protect against pricing API rate-limits/failures
FALLBACK_PRICES = {
    "t3.nano": 0.0052,
    "t3.micro": 0.0104,
    "t3.small": 0.0208,
    "t3.medium": 0.0416,
    "t3.large": 0.0832,
    "t3.xlarge": 0.1664,
    "t3.2xlarge": 0.3328,
    "t4g.nano": 0.0042,
    "t4g.micro": 0.0084,
    "t4g.small": 0.0168,
    "t4g.medium": 0.0336,
    "t4g.large": 0.0672,
}

# AWS Clients
ec2_client = boto3.client("ec2", region_name=AWS_REGION)
bedrock_client = boto3.client("bedrock-runtime", region_name=AWS_REGION)
pricing_client = boto3.client("pricing", region_name="us-east-1")


@lru_cache(maxsize=128)
def fetch_aws_instance_pricing(instance_type: str, region_code: str = AWS_REGION) -> float:
    """Retrieves live On-Demand hourly cost using cached AWS Pricing API lookup mapped to deployment region."""
    if not instance_type or instance_type == "Unknown":
        return FALLBACK_PRICES.get("t3.medium", 0.0416)

    location_name = REGION_LOCATION_MAP.get(region_code, "US East (N. Virginia)")

    try:
        response = pricing_client.get_products(
            ServiceCode='AmazonEC2',
            Filters=[
                {'Type': 'TERM_MATCH', 'Field': 'instanceType', 'Value': instance_type},
                {'Type': 'TERM_MATCH', 'Field': 'location', 'Value': location_name},
                {'Type': 'TERM_MATCH', 'Field': 'operatingSystem', 'Value': 'Linux'},
                {'Type': 'TERM_MATCH', 'Field': 'preInstalledSw', 'Value': 'NA'},
                {'Type': 'TERM_MATCH', 'Field': 'capacitystatus', 'Value': 'Used'},
                {'Type': 'TERM_MATCH', 'Field': 'tenancy', 'Value': 'Shared'}
            ],
            MaxResults=1
        )
        if response.get('PriceList'):
            price_item = json.loads(response['PriceList'][0])
            terms = price_item['terms']['OnDemand']
            price_dimension = list(terms.values())[0]['priceDimensions']
            price_per_hour = list(price_dimension.values())[0]['pricePerUnit']['USD']
            val = float(price_per_hour)
            if val > 0.0:
                return val
    except Exception as e:
        print(f"Warning: AWS Pricing API lookup failed for {instance_type} in {location_name}: {e}")

    return FALLBACK_PRICES.get(instance_type, 0.0416)


def get_instance_type_details(instance_types: list) -> dict:
    """Queries EC2 API for hardware specifications (vCPU, RAM, Architecture)."""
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
        print(f"Error fetching instance type details: {e}")

    return specs_map


def get_dynamic_candidate_catalog(families: list = TARGET_INSTANCE_FAMILIES) -> list:
    """Dynamically retrieves catalog specs and cached prices for target instance families."""
    catalog = []

    try:
        filters = [{'Name': 'instance-type', 'Values': [f"{fam}.*" for fam in families]}]
        paginator = ec2_client.get_paginator('describe_instance_types')

        for page in paginator.paginate(Filters=filters):
            for info in page.get("InstanceTypes", []):
                itype = info["InstanceType"]
                vcpus = info["VCpuInfo"]["DefaultVCpus"]
                mem_mib = info["MemoryInfo"]["SizeInMiB"]
                mem_gib = round(mem_mib / 1024, 2)
                archs = info["ProcessorInfo"]["SupportedArchitectures"]

                hourly_usd = fetch_aws_instance_pricing(itype, region_code=AWS_REGION)

                if hourly_usd > 0.0:
                    catalog.append({
                        "instance_type": itype,
                        "vCPU": vcpus,
                        "memory_gib": mem_gib,
                        "architectures": archs,
                        "hourly_cost_usd": hourly_usd,
                        "monthly_cost_usd": round(hourly_usd * 730, 2)
                    })
    except Exception as e:
        print(f"Error building candidate catalog: {e}")

    # Sort candidates strictly by cost (ascending)
    catalog.sort(key=lambda x: x["hourly_cost_usd"])
    return catalog


def fetch_ec2_metadata(ip_addresses: list) -> dict:
    """Fetches EC2 metadata and attached specs for target IPs."""
    metadata_map = {}

    try:
        response = ec2_client.describe_instances(
            Filters=[{'Name': 'network-interface.addresses.association.public-ip', 'Values': ip_addresses}]
        )

        instance_types_found = set()

        for reservation in response.get('Reservations', []):
            for inst in reservation.get('Instances', []):
                pub_ip = inst.get('PublicIpAddress')
                priv_ip = inst.get('PrivateIpAddress')

                target_ip = pub_ip if pub_ip in ip_addresses else priv_ip
                if target_ip:
                    itype = inst.get("InstanceType")
                    instance_types_found.add(itype)

                    hourly_cost = fetch_aws_instance_pricing(itype, region_code=AWS_REGION)
                    monthly_cost = round(hourly_cost * 730, 2)

                    metadata_map[target_ip] = {
                        "instance_id": inst.get("InstanceId"),
                        "instance_type": itype,
                        "architecture": inst.get("Architecture", "x86_64"),
                        "availability_zone": inst.get("Placement", {}).get("AvailabilityZone"),
                        "state": inst.get("State", {}).get("Name"),
                        "platform": inst.get("PlatformDetails", "Linux/UNIX"),
                        "launch_time": str(inst.get("LaunchTime")),
                        "current_hourly_cost_usd": hourly_cost,
                        "current_estimated_monthly_cost_usd": monthly_cost,
                        "tags": {t['Key']: t['Value'] for t in inst.get('Tags', [])}
                    }

        specs_map = get_instance_type_details(list(instance_types_found))
        for ip, meta in metadata_map.items():
            meta["hardware_specs"] = specs_map.get(meta.get("instance_type"), {"vCPU": 2, "memory_gib": 4.0})

        for ip in ip_addresses:
            if ip not in metadata_map:
                metadata_map[ip] = {
                    "instance_id": f"i-fallback-{ip.replace('.', '')}",
                    "instance_type": "t3.medium",
                    "architecture": "x86_64",
                    "availability_zone": AWS_REGION,
                    "state": "running",
                    "platform": "Linux/UNIX",
                    "current_hourly_cost_usd": 0.0416,
                    "current_estimated_monthly_cost_usd": 30.37,
                    "hardware_specs": {"vCPU": 2, "memory_gib": 4.0},
                    "tags": {}
                }

    except Exception as e:
        print(f"Error fetching EC2 metadata: {e}")
        for ip in ip_addresses:
            metadata_map[ip] = {
                "instance_id": "Error fetching metadata",
                "instance_type": "t3.medium",
                "architecture": "x86_64",
                "current_hourly_cost_usd": 0.0416,
                "current_estimated_monthly_cost_usd": 30.37,
                "hardware_specs": {"vCPU": 2, "memory_gib": 4.0},
            }

    return metadata_map


def fetch_prometheus_metrics(days: int = 1, step: str = "1h") -> dict:
    """Queries Prometheus metrics per server IP and calculates percentiles with exact timestamp alignment."""
    end_time = datetime.now()
    start_time = end_time - timedelta(days=days)

    ip_regex = "|".join([f"{ip}:9100" for ip in APP_SERVERS])
    cpu_query = f"100 - (avg by (instance) (irate(node_cpu_seconds_total{{mode='idle', instance=~'{ip_regex}'}}[5m])) * 100)"
    mem_query = f"(1 - (node_memory_MemAvailable_bytes{{instance=~'{ip_regex}'}} / node_memory_MemTotal_bytes{{instance=~'{ip_regex}'}})) * 100"

    metrics_result = {}

    for ip in APP_SERVERS:
        instance_key = f"{ip}:9100"

        try:
            cpu_res = requests.get(
                f"{PROMETHEUS_URL}/api/v1/query_range",
                params={"query": cpu_query, "start": start_time.timestamp(), "end": end_time.timestamp(), "step": step},
                timeout=5
            ).json()

            mem_res = requests.get(
                f"{PROMETHEUS_URL}/api/v1/query_range",
                params={"query": mem_query, "start": start_time.timestamp(), "end": end_time.timestamp(), "step": step},
                timeout=5
            ).json()

            # Map values by exact Unix timestamp to prevent time drift
            cpu_dict = {}
            for r in cpu_res.get("data", {}).get("result", []):
                if r["metric"].get("instance") == instance_key:
                    for ts, val in r["values"]:
                        cpu_dict[ts] = float(val)

            mem_dict = {}
            for r in mem_res.get("data", {}).get("result", []):
                if r["metric"].get("instance") == instance_key:
                    for ts, val in r["values"]:
                        mem_dict[ts] = float(val)

            cpu_values = list(cpu_dict.values())
            mem_values = list(mem_dict.values())

            history_points = []
            all_timestamps = sorted(list(set(cpu_dict.keys()).union(set(mem_dict.keys()))))
            for ts in all_timestamps:
                point_time = datetime.fromtimestamp(ts).strftime("%H:%M")
                history_points.append({
                    "time": point_time,
                    "cpu": round(cpu_dict.get(ts, 0.0), 2),
                    "mem": round(mem_dict.get(ts, 0.0), 2)
                })

            metrics_result[ip] = {
                "cpu_avg_percent": round(float(np.mean(cpu_values)), 2) if cpu_values else 0.0,
                "cpu_p95_percent": round(float(np.percentile(cpu_values, 95)), 2) if cpu_values else 0.0,
                "cpu_max_percent": round(max(cpu_values), 2) if cpu_values else 0.0,
                "mem_avg_percent": round(float(np.mean(mem_values)), 2) if mem_values else 0.0,
                "mem_p99_percent": round(float(np.percentile(mem_values, 99)), 2) if mem_values else 0.0,
                "mem_max_percent": round(max(mem_values), 2) if mem_values else 0.0,
                "samples_count": len(cpu_values),
                "history": history_points
            }
        except Exception as e:
            print(f"Prometheus connection error for {ip}: {e}")
            metrics_result[ip] = {
                "cpu_avg_percent": 0.0,
                "cpu_p95_percent": 0.0,
                "cpu_max_percent": 0.0,
                "mem_avg_percent": 0.0,
                "mem_p99_percent": 0.0,
                "mem_max_percent": 0.0,
                "samples_count": 0,
                "history": []
            }

    return metrics_result


def get_adaptive_telemetry_thresholds(cpu_values: list, mem_values: list, days: int) -> dict:
    """
    Dynamically adjusts metric evaluation strategy based on lookback window size (days).
    Aligns with AWS Compute Optimizer, Datadog, and GCP Rightsizing standards.
    """
    if not cpu_values or not mem_values:
        return {
            "effective_cpu_pct": 0.0,
            "effective_mem_pct": 0.0,
            "cpu_p95_pct": 0.0,
            "mem_p99_pct": 0.0,
            "cpu_max_pct": 0.0,
            "mem_max_pct": 0.0,
        }

    cpu_max = float(max(cpu_values))
    mem_max = float(max(mem_values))
    
    cpu_p95 = float(np.percentile(cpu_values, 95))
    mem_p99 = float(np.percentile(mem_values, 99))
    
    if days <= 2:
        # SHORT WINDOW (1 - 2 Days):
        # Sample size is too small. P95 CPU ignores ~1.2 hrs of data which is dangerous.
        # RAM: Memory crashes are fatal (OOM). Use highest of P99 or 90% of MAX.
        # CPU: Use highest of P95 or 85% of MAX.
        effective_cpu = max(cpu_p95, cpu_max * 0.85)
        effective_mem = max(mem_p99, mem_max * 0.90)

    elif days <= 7:
        # MEDIUM WINDOW (3 - 7 Days):
        # P95 CPU + P99 RAM with mild peak preservation.
        effective_cpu = max(cpu_p95, cpu_max * 0.75)
        effective_mem = max(mem_p99, mem_max * 0.85)

    else:
        # LONG WINDOW (14+ Days - AWS Compute Optimizer Standard):
        # 14+ days provides enough statistical density for pure high percentiles (P95/P99.5).
        cpu_p99 = float(np.percentile(cpu_values, 99))
        effective_cpu = cpu_p99  # Standard AWS Compute Optimizer behavior
        effective_mem = mem_p99

    return {
        "effective_cpu_pct": round(effective_cpu, 2),
        "effective_mem_pct": round(effective_mem, 2),
        "cpu_p95_pct": round(cpu_p95, 2),
        "mem_p99_pct": round(mem_p99, 2),
        "cpu_max_pct": round(cpu_max, 2),
        "mem_max_pct": round(mem_max, 2),
    }

def run_llm_cost_analysis(metrics: dict, ec2_metadata: dict, headroom_percent: int = 20, days: int = 1) -> dict:
    """Calculates rightsizing recommendations accurately using dynamic window-based percentiles."""
    candidate_catalog = get_dynamic_candidate_catalog(families=TARGET_INSTANCE_FAMILIES)

    precomputed_analysis = []
    headroom_multiplier = 1.0 + (headroom_percent / 100.0)

    for ip, data in metrics.items():
        meta = ec2_metadata.get(ip, {})
        curr_type = meta.get("instance_type", "t3.medium")
        curr_arch = meta.get("architecture", "x86_64")
        curr_specs = meta.get("hardware_specs", {})
        inst_id = meta.get("instance_id")

        curr_mem_gib = curr_specs.get("memory_gib", 4.0)
        curr_vcpu = curr_specs.get("vCPU", 2)

        # Retrieve raw samples or compute metrics dynamically
        history = data.get("history", [])
        cpu_values = [pt["cpu"] for pt in history] if history else []
        mem_values = [pt["mem"] for pt in history] if history else []

        # Calculate standard dynamic percentiles based on lookback days
        if cpu_values and mem_values:
            eval_metrics = get_adaptive_telemetry_thresholds(cpu_values, mem_values, days=days)
            cpu_target_pct = eval_metrics["effective_cpu_pct"]
            mem_target_pct = eval_metrics["effective_mem_pct"]
            cpu_p95_pct = eval_metrics["cpu_p95_pct"]
            mem_p99_pct = eval_metrics["mem_p99_pct"]
            cpu_max_pct = eval_metrics["cpu_max_pct"]
            mem_max_pct = eval_metrics["mem_max_pct"]
        else:
            # Fallback to pre-calculated stats if history array isn't populated
            cpu_p95_pct = data.get("cpu_p95_percent", 0.0)
            mem_p99_pct = data.get("mem_p99_percent", 0.0)
            cpu_max_pct = data.get("cpu_max_percent", 0.0)
            mem_max_pct = data.get("mem_max_percent", 0.0)
            
            # Apply safety fallback for short lookback windows
            if days <= 2:
                cpu_target_pct = max(cpu_p95_pct, cpu_max_pct * 0.85)
                mem_target_pct = max(mem_p99_pct, mem_max_pct * 0.90)
            else:
                cpu_target_pct = cpu_p95_pct
                mem_target_pct = mem_p99_pct

        # Calculate effective target usage (accounting for window adaptivity)
        effective_mem_gib = round((mem_target_pct / 100.0) * curr_mem_gib, 2)
        effective_vcpu_used = round((cpu_target_pct / 100.0) * curr_vcpu, 2)

        # Apply headroom buffer
        required_mem_gib = round(effective_mem_gib * headroom_multiplier, 2)
        required_vcpu = round(effective_vcpu_used * headroom_multiplier, 2)

        curr_hourly = meta.get("current_hourly_cost_usd") or fetch_aws_instance_pricing(curr_type, region_code=AWS_REGION)
        curr_monthly = round(curr_hourly * 730, 2)

        # Candidate Matching: Safe Same-Arch Candidate vs. Optional Graviton Modernization Candidate
        recommended_candidate = None
        graviton_candidate = None

        for candidate in candidate_catalog:
            if candidate["monthly_cost_usd"] <= 0:
                continue

            meets_capacity = (
                candidate["vCPU"] >= required_vcpu and
                candidate["memory_gib"] >= required_mem_gib
            )

            if meets_capacity:
                # 1. Primary choice: Safe matching architecture
                if (curr_arch in candidate["architectures"]) and not recommended_candidate:
                    recommended_candidate = candidate

                # 2. Modernization choice: ARM64 Graviton candidate (if running on x86)
                if ("arm64" in candidate["architectures"]) and (curr_arch != "arm64") and not graviton_candidate:
                    graviton_candidate = candidate

        if not recommended_candidate:
            recommended_candidate = {
                "instance_type": curr_type,
                "vCPU": curr_vcpu,
                "memory_gib": curr_mem_gib,
                "hourly_cost_usd": curr_hourly,
                "monthly_cost_usd": curr_monthly,
                "architectures": [curr_arch]
            }

        rec_type = recommended_candidate["instance_type"]
        rec_monthly = recommended_candidate["monthly_cost_usd"]

        # Determine Action Type & Savings
        savings_usd = round(curr_monthly - rec_monthly, 2)

        if savings_usd > 0:
            action_type = "DOWNSIZE"
            savings_pct = round((savings_usd / curr_monthly) * 100, 2)
        elif savings_usd < 0:
            action_type = "UPSIZE"
            savings_pct = round((savings_usd / curr_monthly) * 100, 2)
        else:
            action_type = "NO_CHANGE"
            savings_pct = 0.0

        # Optional Graviton Advisory Note
        graviton_advisory = None
        if graviton_candidate and (graviton_candidate["monthly_cost_usd"] < rec_monthly):
            extra_sav = round(rec_monthly - graviton_candidate["monthly_cost_usd"], 2)
            graviton_advisory = (
                f"Optional Modernization: Migrating to Graviton ({graviton_candidate['instance_type']}) "
                f"would save an additional ${extra_sav}/mo, provided your application supports ARM64 architecture."
            )

        is_safe = (recommended_candidate["memory_gib"] >= effective_mem_gib) and (recommended_candidate["vCPU"] >= effective_vcpu_used)

        precomputed_analysis.append({
            "ip": ip,
            "instance_id": inst_id,
            "lookback_period_days": days,
            "current_instance": {
                "type": curr_type,
                "architecture": curr_arch,
                "vCPU": curr_vcpu,
                "memory_gib": curr_mem_gib,
                "monthly_cost_usd": curr_monthly
            },
            "telemetry_stats": {
                "cpu_p95_percent": cpu_p95_pct,
                "mem_p99_percent": mem_p99_pct,
                "cpu_max_percent": cpu_max_pct,
                "mem_max_percent": mem_max_pct,
                "adaptive_cpu_target_percent": cpu_target_pct,
                "adaptive_mem_target_percent": mem_target_pct,
                "effective_mem_gib_used": effective_mem_gib,
                "effective_vcpu_used": effective_vcpu_used
            },
            "calculated_headroom_needs": {
                "required_vcpu": required_vcpu,
                "required_mem_gib": required_mem_gib,
                "headroom_percent": headroom_percent
            },
            "recommendation": {
                "action": action_type,
                "type": rec_type,
                "vCPU": recommended_candidate["vCPU"],
                "memory_gib": recommended_candidate["memory_gib"],
                "monthly_cost_usd": rec_monthly,
                "monthly_savings_usd": savings_usd,
                "savings_percentage": savings_pct,
                "graviton_advisory_note": graviton_advisory
            },
            "safety_validation_passed": is_safe
        })

    prompt = f"""
You are an expert AWS Cloud Architect and FinOps Specialist.

Generate an in-depth, mathematically transparent rightsizing report using strictly the precomputed analysis JSON payload provided below.

### Analysis Payload:
{json.dumps(precomputed_analysis, indent=2)}

### REPORTING INSTRUCTIONS:
Make the report **highly explanatory** by explicitly showing the math behind every decision. 

For **EACH** instance, you MUST include a dedicated **"Math & Logic Breakdown"** section covering:
1. **Telemetry Base & Lookback Window:** Show total vCPU, total RAM, window duration ({days} day(s)), CPU p95 %, Memory p99 %, Max CPU, Max RAM, and Adaptive Evaluation Targets used.
2. **Effective Consumption Formula:** Show how `Effective RAM = (Adaptive Memory Target % / 100) * Base RAM` and `Effective vCPU = (Adaptive CPU Target % / 100) * Base vCPU`.
3. **Headroom Buffer Formula:** Show how `Required Resource = Effective Resource * (1 + Headroom % / 100)` (e.g., multiplier of 1.20 for 20% headroom).
4. **Candidate Matching Thresholds:** State the exact capacity required (`Required vCPU` and `Required RAM`).
5. **Right-sizing Justification:**
   - If `NO_CHANGE`: Explicitly detail why downsizing is blocked (e.g., "Memory required is 3.02 GiB. Downsizing to t3.small only offers 2.0 GiB RAM, which would cause an Out-Of-Memory / OOM crash. Therefore, t3.medium is retained."). Do NOT say it "perfectly balances cost and capacity."
   - If `DOWNSIZE`: Show current cost vs recommended cost, calculate savings, and state why the candidate tier satisfies all required thresholds. Include any Graviton modernization notes if present.

### REQUIRED SECTIONS:
1. **Executive Summary**
2. **Deep-Dive Instance Analysis (With Step-by-Step Math)**
3. **Official Portfolio Cost & Savings Breakdown**
   - Explicitly label the overall portfolio metric as **"Total Portfolio Savings Percentage"** (calculated as `(Total Monthly Savings / Total Current Monthly Cost) * 100`).
4. **Actionable Summary Table**
   - Use column header **"Instance Savings %"** for single-instance savings percentages.
"""

    report_text = ""
    try:
        response = bedrock_client.converse(
            modelId=BEDROCK_MODEL_ID,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"temperature": 0.0, "maxTokens": 2048}
        )
        report_text = response['output']['message']['content'][0]['text']
    except Exception as e:
        print(f"Bedrock invocation error: {e}")
        report_text = "Error generating LLM report text."

    return {
        "report_markdown": report_text,
        "structured_data": precomputed_analysis
    }

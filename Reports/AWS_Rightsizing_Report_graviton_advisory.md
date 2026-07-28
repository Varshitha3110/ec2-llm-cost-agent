## Rightsizing Report

### Executive Summary

This report provides an in-depth analysis of the rightsizing opportunities for the given EC2 instances. The analysis is based on precomputed telemetry data, including CPU and memory utilization metrics. The report includes a detailed breakdown of the math and logic behind each recommendation, ensuring transparency and clarity. 

### Deep-Dive Instance Analysis (With Step-by-Step Math)

#### Instance 1: `i-0d3327f08aa2c3f82`

**Telemetry Base:**
- Total vCPU: 2
- Total RAM: 4.0 GiB
- CPU (p95 %): 4.27%
- Memory (p99 %): 62.84%

**Effective Consumption Formula:**
- Effective RAM = (Memory p99 % / 100) * Base RAM
  - Effective RAM = (62.84 / 100) * 4.0 GiB = 2.51 GiB
- Effective vCPU = (CPU p95 % / 100) * Base vCPU
  - Effective vCPU = (4.27 / 100) * 2 = 0.09 vCPU

**Headroom Buffer Formula:**
- Required Resource = Effective Resource * (1 + Headroom % / 100)
  - Required RAM = 2.51 GiB * (1 + 20 / 100) = 3.01 GiB
  - Required vCPU = 0.09 vCPU * (1 + 20 / 100) = 0.11 vCPU

**Candidate Matching Thresholds:**
- Required vCPU: 0.11
- Required RAM: 3.01 GiB

**Right-sizing Justification:**
- **NO_CHANGE**: Memory required is 3.01 GiB. Downsizing to `t3.small` only offers 2.0 GiB RAM, which would cause an Out-Of-Memory (OOM) crash. Therefore, `t3.medium` is retained.

**Graviton Advisory Note:**
- Optional Modernization: Migrating to Graviton (`t4g.medium`) would save an additional $5.84/mo, provided your application supports ARM64 architecture.

#### Instance 2: `i-053abdc5f0001d4cc`

**Telemetry Base:**
- Total vCPU: 2
- Total RAM: 1.0 GiB
- CPU (p95 %): 60.22%
- Memory (p99 %): 65.24%

**Effective Consumption Formula:**
- Effective RAM = (Memory p99 % / 100) * Base RAM
  - Effective RAM = (65.24 / 100) * 1.0 GiB = 0.65 GiB
- Effective vCPU = (CPU p95 % / 100) * Base vCPU
  - Effective vCPU = (60.22 / 100) * 2 = 1.2 vCPU

**Headroom Buffer Formula:**
- Required Resource = Effective Resource * (1 + Headroom % / 100)
  - Required RAM = 0.65 GiB * (1 + 20 / 100) = 0.78 GiB
  - Required vCPU = 1.2 vCPU * (1 + 20 / 100) = 1.44 vCPU

**Candidate Matching Thresholds:**
- Required vCPU: 1.44
- Required RAM: 0.78 GiB

**Right-sizing Justification:**
- **NO_CHANGE**: Current instance type `t3.micro` meets the required thresholds. Downsizing is not possible as it would not satisfy the required vCPU and RAM.

**Graviton Advisory Note:**
- Optional Modernization: Migrating to Graviton (`t4g.micro`) would save an additional $1.46/mo, provided your application supports ARM64 architecture.

### Official Portfolio Cost & Savings Breakdown

**Total Current Monthly Cost:**
- Instance 1: $30.37
- Instance 2: $7.59
- **Total:** $37.96

**Total Monthly Savings:**
- Instance 1: $0.00
- Instance 2: $0.00
- **Total:** $0.00

**Total Portfolio Savings Percentage:**
- (Total Monthly Savings / Total Current Monthly Cost) * 100
  - (0.00 / 37.96) * 100 = 0.00%

### Actionable Summary Table

| Instance ID          | Current Type | Recommended Action | Current Monthly Cost (USD) | Recommended Monthly Cost (USD) | Monthly Savings (USD) | Instance Savings % |
|----------------------|--------------|--------------------|----------------------------|--------------------------------|-----------------------|--------------------|
| i-0d3327f08aa2c3f82  | t3.medium    | NO_CHANGE          | 30.37                      | 30.37                          | 0.00                  | 0.00%              |
| i-053abdc5f0001d4cc  | t3.micro     | NO_CHANGE          | 7.59                       | 7.59                           | 0.00                  | 0.00%              |

### Conclusion

Based on the analysis, no immediate rightsizing actions are recommended for the given instances. However, optional modernization to Graviton instances could provide additional cost savings if the applications support ARM64 architecture.
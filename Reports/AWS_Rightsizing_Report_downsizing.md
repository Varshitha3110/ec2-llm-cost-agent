## Rightsizing Report

### Executive Summary
This report provides a detailed analysis of the rightsizing opportunities for two EC2 instances within your AWS environment. The analysis is based on precomputed telemetry data and includes explicit mathematical breakdowns to justify each recommendation. The goal is to optimize costs while ensuring that instances have sufficient capacity to handle their workloads.

### Deep-Dive Instance Analysis (With Step-by-Step Math)

#### Instance 1: `i-0d3327f08aa2c3f82`

**Telemetry Base:**
- Total vCPU: 2
- Total RAM: 4.0 GiB
- CPU (p95 %): 4.07%
- Memory (p99 %): 62.33%

**Effective Consumption Formula:**
- Effective RAM = (Memory p99 % / 100) * Base RAM
  - Effective RAM = (62.33 / 100) * 4.0 GiB = 2.49 GiB
- Effective vCPU = (CPU p95 % / 100) * Base vCPU
  - Effective vCPU = (4.07 / 100) * 2 = 0.08 vCPU

**Headroom Buffer Formula:**
- Required Resource = Effective Resource * (1 + Headroom % / 100)
  - Required RAM = 2.49 GiB * (1 + 20 / 100) = 2.99 GiB
  - Required vCPU = 0.08 vCPU * (1 + 20 / 100) = 0.1 vCPU

**Candidate Matching Thresholds:**
- Required vCPU: 0.1
- Required RAM: 2.99 GiB

**Right-sizing Justification:**
- **NO_CHANGE**: Memory required is 2.99 GiB. Downsizing to smaller instance types like `t3.small` would not provide sufficient RAM, risking Out-Of-Memory (OOM) crashes. Therefore, `t3.medium` is retained.

**Graviton Advisory Note:**
- Optional Modernization: Migrating to Graviton (`t4g.medium`) would save an additional $5.84/mo, provided your application supports ARM64 architecture.

#### Instance 2: `i-053abdc5f0001d4cc`

**Telemetry Base:**
- Total vCPU: 2
- Total RAM: 1.0 GiB
- CPU (p95 %): 0.13%
- Memory (p99 %): 41.06%

**Effective Consumption Formula:**
- Effective RAM = (Memory p99 % / 100) * Base RAM
  - Effective RAM = (41.06 / 100) * 1.0 GiB = 0.41 GiB
- Effective vCPU = (CPU p95 % / 100) * Base vCPU
  - Effective vCPU = (0.13 / 100) * 2 = 0.0 vCPU

**Headroom Buffer Formula:**
- Required Resource = Effective Resource * (1 + Headroom % / 100)
  - Required RAM = 0.41 GiB * (1 + 20 / 100) = 0.49 GiB
  - Required vCPU = 0.0 vCPU * (1 + 20 / 100) = 0.0 vCPU

**Candidate Matching Thresholds:**
- Required vCPU: 0.0
- Required RAM: 0.49 GiB

**Right-sizing Justification:**
- **DOWNSIZE**: Current instance type is `t3.micro` with a monthly cost of $7.59. The recommended instance type is `t3.nano` with a monthly cost of $3.80.
  - Monthly Savings = $7.59 - $3.80 = $3.79
  - Savings Percentage = (3.79 / 7.59) * 100 = 49.93%
- The `t3.nano` instance type satisfies the required thresholds (0.5 GiB RAM, 2 vCPUs) and provides sufficient headroom.

**Graviton Advisory Note:**
- Optional Modernization: Migrating to Graviton (`t4g.nano`) would save an additional $0.73/mo, provided your application supports ARM64 architecture.

### Official Portfolio Cost & Savings Breakdown

**Total Current Monthly Cost:**
- Instance 1: $30.37
- Instance 2: $7.59
- **Total:** $37.96

**Total Monthly Savings:**
- Instance 1: $0.00
- Instance 2: $3.79
- **Total:** $3.79

**Total Portfolio Savings Percentage:**
- (Total Monthly Savings / Total Current Monthly Cost) * 100
  - (3.79 / 37.96) * 100 = 10.00%

### Actionable Summary Table

| Instance ID          | Current Type | Recommended Type | Current Cost (USD) | Recommended Cost (USD) | Monthly Savings (USD) | Instance Savings % |
|----------------------|--------------|------------------|--------------------|------------------------|-----------------------|---------------------|
| i-0d3327f08aa2c3f82  | t3.medium    | t3.medium        | 30.37              | 30.37                  | 0.00                  | 0.00%               |
| i-053abdc5f0001d4cc  | t3.micro     | t3.nano          | 7.59               | 3.80                   | 3.79                  | 49.93%              |

### Conclusion
By following the recommendations in this report, you can achieve a total portfolio savings percentage of 10.00%, primarily driven by the downsize opportunity for instance `i-053abdc5f0001d4cc`. Additionally, consider the Graviton modernization notes for further potential savings.
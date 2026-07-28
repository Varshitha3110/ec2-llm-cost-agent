### Executive Summary

This rightsizing report evaluates the current AWS EC2 instances to determine if they are appropriately sized for their workloads. The analysis is based on precomputed telemetry data and includes detailed mathematical breakdowns to justify each recommendation. The report concludes with a cost and savings analysis for the entire portfolio.

### Deep-Dive Instance Analysis (With Step-by-Step Math)

#### Instance 1: `i-0d3327f08aa2c3f82`

**Telemetry Base:**
- Total vCPU: 2
- Total RAM: 4.0 GiB
- CPU (p95 %): 4.23%
- Memory (p99 %): 62.92%

**Effective Consumption Formula:**
- Effective RAM = (Memory p99 % / 100) * Base RAM
  = (62.92 / 100) * 4.0 GiB
  = 2.52 GiB
- Effective vCPU = (CPU p95 % / 100) * Base vCPU
  = (4.23 / 100) * 2
  = 0.08 vCPU

**Headroom Buffer Formula:**
- Required RAM = Effective RAM * (1 + Headroom % / 100)
  = 2.52 GiB * (1 + 20 / 100)
  = 2.52 GiB * 1.20
  = 3.02 GiB
- Required vCPU = Effective vCPU * (1 + Headroom % / 100)
  = 0.08 vCPU * (1 + 20 / 100)
  = 0.08 vCPU * 1.20
  = 0.1 vCPU

**Candidate Matching Thresholds:**
- Required vCPU: 0.1
- Required RAM: 3.02 GiB

**Right-sizing Justification:**
- **NO_CHANGE**: Memory required is 3.02 GiB. Downsizing to `t3.small` only offers 2.0 GiB RAM, which would cause an Out-Of-Memory (OOM) crash. Therefore, `t3.medium` is retained.

**Graviton Advisory Note:**
- Optional Modernization: Migrating to Graviton (`t4g.medium`) would save an additional $5.84/mo, provided your application supports ARM64 architecture.

---

#### Instance 2: `i-053abdc5f0001d4cc`

**Telemetry Base:**
- Total vCPU: 2
- Total RAM: 1.0 GiB
- CPU (p95 %): 0.33%
- Memory (p99 %): 47.82%

**Effective Consumption Formula:**
- Effective RAM = (Memory p99 % / 100) * Base RAM
  = (47.82 / 100) * 1.0 GiB
  = 0.48 GiB
- Effective vCPU = (CPU p95 % / 100) * Base vCPU
  = (0.33 / 100) * 2
  = 0.01 vCPU

**Headroom Buffer Formula:**
- Required RAM = Effective RAM * (1 + Headroom % / 100)
  = 0.48 GiB * (1 + 20 / 100)
  = 0.48 GiB * 1.20
  = 0.58 GiB
- Required vCPU = Effective vCPU * (1 + Headroom % / 100)
  = 0.01 vCPU * (1 + 20 / 100)
  = 0.01 vCPU * 1.20
  = 0.01 vCPU

**Candidate Matching Thresholds:**
- Required vCPU: 0.01
- Required RAM: 0.58 GiB

**Right-sizing Justification:**
- **NO_CHANGE**: Current instance `t3.micro` already meets the required thresholds with sufficient headroom. Therefore, no change is recommended.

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
  = ($0.00 / $37.96) * 100
  = 0.00%

### Actionable Summary Table

| Instance ID          | Current Type | Recommended Action | Current Monthly Cost (USD) | Recommended Type | Recommended Monthly Cost (USD) | Monthly Savings (USD) | Instance Savings % |
|----------------------|--------------|--------------------|----------------------------|------------------|--------------------------------|-----------------------|---------------------|
| i-0d3327f08aa2c3f82  | t3.medium    | NO_CHANGE          | 30.37                      | t3.medium        | 30.37                          | 0.00                  | 0.00%               |
| i-053abdc5f0001d4cc  | t3.micro     | NO_CHANGE          | 7.59                       | t3.micro         | 7.59                           | 0.00                  | 0.00%               |

### Conclusion

Based on the detailed analysis, no changes are recommended for the current instances. Both instances meet their required resource thresholds with the necessary headroom, and therefore, no cost savings can be achieved through rightsizing. However, optional modernization to Graviton instances could provide additional savings if the applications support ARM64 architecture.
# STRIDE Threat Model

## 1. Executive Summary

This document presents the threat model for the IP Detector
application using the STRIDE methodology.

The objective is to identify security threats, evaluate
potential impacts, document implemented countermeasures,
and identify residual risks.

The assessment covers application execution, external API
communication, credential handling, report storage,
software dependencies, and the CI development environment.

Assessment date: December 9, 2026.

Assessment type: architecture-based threat modeling,
supported by source code review, automated testing,
security scanning, and integration testing.

This assessment does not constitute an independent
penetration test or formal security certification.

## 2. Assessment Scope

### 2.1. In Scope

- Python command-line application.
- Public IPv4 address detection.
- IP geolocation.
- OAuth credential management.
- HTTP request and response processing.
- In-memory JSON report generation.
- Yandex Disk directory management and file upload.
- Post-upload integrity verification.
- Application logging and error handling.
- Runtime and development dependencies.
- Git repository and GitHub Actions workflow.

### 2.2. Out of Scope

- Internal infrastructure of external API providers.
- Operating system security assessment.
- Physical workstation security.
- Penetration testing of third-party services.
- Enterprise identity and access management.
- Availability guarantees provided by external services.

External systems remain relevant as trust dependencies,
even when their internal implementation is outside scope.

## 3. Threat Modeling Methodology

STRIDE categorizes threats according to the security
properties they may compromise.

| Category | Description | Security Property |
|---|---|---|
| Spoofing | Impersonation of a trusted identity or service | Authenticity |
| Tampering | Unauthorized modification of data or software | Integrity |
| Repudiation | Inability to establish accountability for actions | Non-repudiation |
| Information Disclosure | Unauthorized exposure of sensitive information | Confidentiality |
| Denial of Service | Disruption of legitimate application operation | Availability |
| Elevation of Privilege | Unauthorized acquisition of additional capabilities | Authorization |

The assessment process consists of:

1. Identify assets and security objectives.
2. Identify application components and data flows.
3. Establish trust boundaries.
4. Identify applicable STRIDE threats.
5. Estimate inherent risk.
6. Evaluate implemented security controls.
7. Estimate residual risk.
8. Document recommended risk treatment.
9. Review the model when the architecture changes.

## 4. Risk Assessment Methodology

Risk is evaluated using a qualitative likelihood
and impact scoring model.

    Risk Score = Likelihood x Impact

Each factor is rated on a scale from 1 to 5.

### 4.1. Likelihood

| Score | Rating | Description |
|---:|---|---|
| 1 | Rare | Requires exceptional circumstances |
| 2 | Unlikely | Requires significant prerequisites |
| 3 | Possible | Credible under realistic conditions |
| 4 | Likely | Can occur under common conditions |
| 5 | Almost Certain | Expected to occur frequently |

### 4.2. Impact

| Score | Rating | Description |
|---:|---|---|
| 1 | Negligible | Minimal operational impact |
| 2 | Minor | Limited disruption or data exposure |
| 3 | Moderate | Significant application or report impact |
| 4 | Major | Sensitive credential or data compromise |
| 5 | Severe | Extensive compromise of trusted execution or account access |

### 4.3. Risk Classification

| Score | Risk Rating |
|---:|---|
| 1-4 | Low |
| 5-9 | Medium |
| 10-16 | High |
| 17-25 | Critical |

The following terms are used throughout this document:

- Inherent risk: estimated exposure before the listed
  countermeasures are applied.
- Residual risk: estimated exposure after considering
  implemented controls.
- Risk treatment: proposed action for managing the
  remaining exposure.

Scores represent engineering judgment for this educational
application. They are not statistically measured probabilities
or externally certified risk ratings.

## 5. Asset Inventory

| Asset ID | Asset | Classification | Primary Security Objective |
|---|---|---|---|
| A-01 | Yandex Disk OAuth token | Secret | Confidentiality |
| A-02 | Temporary upload URL | Sensitive | Confidentiality |
| A-03 | Public IPv4 address | Privacy-sensitive | Confidentiality and integrity |
| A-04 | City information | Privacy-sensitive | Integrity |
| A-05 | JSON report | Privacy-sensitive | Confidentiality and integrity |
| A-06 | Application source code | Controlled | Integrity |
| A-07 | Python dependencies | Trusted execution artifacts | Integrity |
| A-08 | Git history | Development records | Integrity and privacy |
| A-09 | CI workflow | Trusted execution configuration | Integrity |
| A-10 | Operational logs | Operational metadata | Confidentiality and accountability |
| A-11 | File size and SHA-256 metadata | Integrity metadata | Integrity |
| A-12 | Application availability | Operational asset | Availability |

The OAuth token is the most sensitive application asset.

The application does not store credentials in dedicated
local files or intentionally include them in reports.

## 6. System Context and Trust Boundaries

```mermaid
flowchart LR
    U["User"]

    subgraph LOCAL["TB-01: Local Execution"]
        C["Credential Handling"]
        A["Application and API Clients"]
        R["In-memory JSON Report"]
        L["Operational Logging"]

        C -->|OAuth token| A
        A --> R
        R --> A
        A --> L
    end

    subgraph IP["TB-02: ipify"]
        P["Public IP API"]
    end

    subgraph GEO["TB-03: IPinfo"]
        G["Geolocation API"]
    end

    subgraph DISK["TB-04: Yandex Disk"]
        D["REST API"]
        E["Upload Endpoint"]
        S[("Remote Reports")]

        E --> S
    end

    U --> C
    A <-->|HTTPS| P
    A <-->|HTTPS and IP data| G
    A <-->|HTTPS and OAuth| D
    A -->|HTTPS and JSON| E
    L --> U
```

### 6.1. Trust Boundary Inventory

| ID | Trust Boundary | Principal Concerns |
|---|---|---|
| TB-01 | User and local application | Credential exposure and local execution trust |
| TB-02 | Application and ipify | Service authenticity and response integrity |
| TB-03 | Application and IPinfo | Data disclosure and untrusted responses |
| TB-04 | Application and Yandex Disk | OAuth protection, destination validation, report integrity |
| TB-05 | Developer environment and GitHub | Repository integrity and secret exposure |
| TB-06 | CI environment and software sources | Software supply chain compromise |

Detailed data flows and component responsibilities are
documented in [ARCHITECTURE.md](ARCHITECTURE.md).

### 6.2. Trust Assumptions

The application assumes:

- The local operating system is reasonably trusted.
- Users are authorized to access their Yandex Disk account.
- TLS certificate trust infrastructure is reliable.
- DNS resolution operates as expected.
- External services return reasonably accurate information.
- Yandex Disk reports accurate file integrity metadata.
- Initially approved software artifacts are trustworthy.

A compromise of these assumptions may reduce the
effectiveness of application-level security controls.

## 7. Threat Sources

| Threat Source | Potential Impact |
|---|---|
| Untrusted external response | Invalid data or resource exhaustion |
| Compromised network infrastructure | Communication integrity or confidentiality loss |
| Unauthorized local process | Credential or report exposure |
| Compromised software dependency | Unauthorized code execution |
| Unauthorized repository modification | Source code or workflow tampering |
| Accidental developer error | Secret exposure or insecure configuration |
| External service outage | Application execution failure |

The application does not expose an inbound network listener.

Its primary attack surface consists of outbound API
communication, local credential handling, dependency
installation, and repository automation.

## 8. STRIDE Threat Register

### 8.1. Spoofing

| ID | Threat | Boundary | Inherent | Implemented Controls | Residual |
|---|---|---|---|---|---|
| S-01 | Impersonation of an external API | TB-02, TB-03, TB-04 | 3x4=12 High | HTTPS, certificate validation, redirect protection | 1x4=4 Low |
| S-02 | Untrusted upload destination presented as Yandex Disk | TB-04 | 3x4=12 High | HTTPS enforcement, hostname allowlist, URL validation | 1x4=4 Low |
| S-03 | Unauthorized use of a stolen OAuth token | TB-01, TB-04 | 4x5=20 Critical | Hidden input, sanitized errors, no credential files, secret scanning | 2x5=10 High |

S-03 remains significant because the application cannot
prevent misuse of credentials stolen outside its control.

Token revocation and least-privilege permissions remain
important operational safeguards.

### 8.2. Tampering

| ID | Threat | Boundary | Inherent | Implemented Controls | Residual |
|---|---|---|---|---|---|
| T-01 | Invalid or inconsistent IP information | TB-02, TB-03 | 4x3=12 High | Public IPv4 validation and response IP consistency checks | 2x3=6 Medium |
| T-02 | Invalid or malformed geographic information | TB-03 | 4x3=12 High | JSON structure, type, length, and character validation | 2x2=4 Low |
| T-03 | Corruption of uploaded JSON content | TB-04 | 3x3=9 Medium | File size and SHA-256 verification | 1x3=3 Low |
| T-04 | Modification of approved dependency artifacts | TB-06 | 3x5=15 High | Version pinning, runtime SHA-256 hashes, wheel-only installation | 1x5=5 Medium |
| T-05 | Unauthorized source code or CI workflow changes | TB-05 | 3x5=15 High | Repository access controls, Git history, CI validation | 2x5=10 High |
| T-06 | Accidental overwriting of an existing report | TB-04 | 3x2=6 Medium | UUID4 filenames and overwrite=false | 1x2=2 Low |

Input validation establishes structural correctness,
not the factual accuracy of information supplied by
a trusted external provider.

File integrity verification relies on remote metadata
and does not independently validate the storage provider.

### 8.3. Repudiation

| ID | Threat | Boundary | Inherent | Implemented Controls | Residual |
|---|---|---|---|---|---|
| R-01 | Insufficient evidence of application execution | TB-01 | 3x2=6 Medium | Timestamped operational logging and exit codes | 2x2=4 Low |
| R-02 | Insufficient evidence of report upload | TB-04 | 3x3=9 Medium | Unique filename and verified remote metadata | 2x3=6 Medium |
| R-03 | Insufficient traceability of development changes | TB-05 | 3x3=9 Medium | Git history and CI execution records | 2x3=6 Medium |

The application does not implement digitally signed
audit records or tamper-resistant centralized logging.

Git history and operational logs improve traceability,
but they do not provide cryptographic non-repudiation.

### 8.4. Information Disclosure

| ID | Threat | Boundary | Inherent | Implemented Controls | Residual |
|---|---|---|---|---|---|
| I-01 | OAuth token exposed through application output | TB-01 | 4x5=20 Critical | Hidden input and controlled error messages | 1x5=5 Medium |
| I-02 | Credentials accidentally committed to Git | TB-05 | 4x5=20 Critical | Git ignore rules, Gitleaks history and file scanning | 2x5=10 High |
| I-03 | Temporary upload URL disclosed | TB-04 | 3x4=12 High | In-memory handling and sanitized errors | 1x4=4 Low |
| I-04 | Local JSON report exposed | TB-01 | 3x3=9 Medium | In-memory JSON serialization | 1x3=3 Low |
| I-05 | Report data exposed in transit | TB-02, TB-03, TB-04 | 3x3=9 Medium | HTTPS and certificate verification | 1x3=3 Low |
| I-06 | Unauthorized access to stored remote reports | TB-04 | 3x3=9 Medium | Data minimization and provider-managed access controls | 2x3=6 Medium |
| I-07 | Personal email exposed through Git metadata | TB-05 | 4x2=8 Medium | GitHub noreply email and historical metadata remediation | 1x2=2 Low |
| I-08 | Data exposure through environment-based network configuration | TB-02, TB-03, TB-04 | 3x4=12 High | Yandex Disk environment trust disabled; HTTPS | 2x3=6 Medium |

Secret scanning is a detection mechanism and does not
guarantee prevention of an initial secret disclosure.

Local process memory, environment variables, and external
storage remain subject to their respective security controls.

### 8.5. Denial of Service

| ID | Threat | Boundary | Inherent | Implemented Controls | Residual |
|---|---|---|---|---|---|
| D-01 | Oversized HTTP response | TB-02, TB-03, TB-04 | 4x3=12 High | Streaming responses and 64 KiB processing limit | 1x3=3 Low |
| D-02 | Excessive decompression resource consumption | TB-02, TB-03, TB-04 | 3x3=9 Medium | Unexpected content encoding rejected | 1x3=3 Low |
| D-03 | Prolonged network response | TB-02, TB-03, TB-04 | 4x3=12 High | Explicit connection and read timeouts | 3x3=9 Medium |
| D-04 | External API outage or rate limitation | TB-02, TB-03, TB-04 | 4x3=12 High | Controlled errors and explicit timeouts | 4x3=12 High |
| D-05 | Repeated metadata verification attempts | TB-04 | 3x2=6 Medium | Maximum five attempts with bounded retry delays | 1x2=2 Low |
| D-06 | HTTP resource leakage | TB-02, TB-03, TB-04 | 3x3=9 Medium | Response and session cleanup | 1x3=3 Low |
| D-07 | Excessively large upload content | TB-01, TB-04 | 3x3=9 Medium | Maximum payload size of 64 KiB | 1x3=3 Low |
| D-08 | Excessively large OAuth token input | TB-01 | 2x2=4 Low | Character validation; no explicit length limit | 2x2=4 Low |

The application does not implement an absolute
end-to-end execution deadline.

External service availability remains outside the
application's direct control.

### 8.6. Elevation of Privilege

| ID | Threat | Boundary | Inherent | Implemented Controls | Residual |
|---|---|---|---|---|---|
| E-01 | Excessive OAuth permissions | TB-04 | 3x5=15 High | Least-privilege guidance; provider-enforced authorization | 2x5=10 High |
| E-02 | Compromised development dependency | TB-06 | 3x5=15 High | Primary tool version pinning, wheel-only installation, vulnerability scanning | 2x5=10 High |
| E-03 | Compromised CI action or container reference | TB-06 | 3x5=15 High | Action commit SHA pinning and container digest pinning | 1x5=5 Medium |
| E-04 | Excessive GitHub Actions token privileges | TB-05 | 3x4=12 High | Read-only repository permissions and disabled checkout credential persistence | 1x4=4 Low |

The application does not validate the complete permission
scope of the supplied OAuth token.

The user remains responsible for granting appropriately
restricted permissions.

## 9. Risk Assessment Summary

The threat register contains 32 identified threat scenarios.

| STRIDE Category | Identified Threats |
|---|---:|
| Spoofing | 3 |
| Tampering | 6 |
| Repudiation | 3 |
| Information Disclosure | 8 |
| Denial of Service | 8 |
| Elevation of Privilege | 4 |
| Total | 32 |

Risk scores are evaluated individually. They must not be
added together to produce an overall security percentage.

### 9.1. Priority Residual Risks

The following residual risks require particular attention.

| Threat ID | Remaining Risk | Rating |
|---|---|---|
| S-03 | Unauthorized use of a stolen OAuth token | High |
| T-05 | Unauthorized repository or workflow modification | High |
| I-02 | Accidental credential disclosure through Git | High |
| D-04 | External API outage or rate limitation | High |
| E-01 | Excessive OAuth permissions | High |
| E-02 | Compromised development dependency | High |

These risks remain relevant despite the implemented
security controls.

They are not confirmed exploitable vulnerabilities.

## 10. Risk Treatment Plan

| Reference | Residual Risk | Proposed Treatment |
|---|---|---|
| SEC-004 | No absolute HTTP execution deadline | Consider a total execution deadline for production use |
| SEC-005 | Reliance on trusted DNS | Review additional destination and network controls |
| SEC-006 | No OAuth token length limit | Consider an explicit maximum input length |
| SEC-007 | Default environment trust in IP clients | Review proxy and environment trust requirements |
| SEC-008 | No universal log redaction filter | Consider centralized redaction before expanding logging |
| SUP-001 | Development dependencies not fully hash-locked | Generate and maintain a complete development lock file |
| PRIV-001 | Remote report retention | Apply user-managed retention and deletion |
| CI-001 | Branch protection not enforced at baseline | Enable enforcement when repository capabilities permit |
| EXT-001 | External service availability | Consider provider monitoring and appropriate retry policies |
| S-03, E-01 | OAuth credential compromise and permissions | Apply least privilege and revoke exposed credentials |
| I-02 | Accidental secret disclosure | Continue pre-push scanning and review credential exposure procedures |

The proposed treatment options are recommendations
for future improvement.

They are not additional mandatory requirements for the
current educational project.

Formal production risk acceptance has not been performed.

## 11. Security Control Verification

| Control | Verification Method | Baseline Result |
|---|---|---|
| Public IPv4 validation | Positive and negative unit tests | Passed |
| IPinfo response validation | Unit tests with controlled responses | Passed |
| Upload destination validation | Trusted and untrusted URL test cases | Passed |
| Redirect protection | HTTP session and client unit tests | Passed |
| HTTP response size limit | Oversized response tests | Passed |
| Compression rejection | Unexpected encoding tests | Passed |
| HTTP resource cleanup | Mocked response lifecycle assertions | Passed |
| OAuth input validation | Configuration unit tests | Passed |
| Sensitive error handling | Network failure and logging tests | Passed |
| In-memory report generation | Serialization and application tests | Passed |
| File size validation | Remote metadata unit tests | Passed |
| SHA-256 verification | Unit tests and real synthetic upload | Passed |
| Dependency integrity | Positive and negative package hash tests | Passed |
| Static security analysis | Bandit | No issues identified |
| Dependency vulnerability analysis | pip-audit | No known vulnerabilities found |
| Secret scanning | Gitleaks | No leaks detected |
| Workflow static analysis | actionlint | Passed |
| Cross-platform regression testing | Pytest on Windows and Ubuntu | 177 passed on each |
| CI quality gates | GitHub Actions execution | Passed |

Verification results apply to the tested baseline.

They do not establish complete resistance to all
identified threats.

## 12. Threat Model Maintenance

The threat model should be reviewed when:

- External API endpoints or authentication methods change.
- New data fields are added to reports.
- Credential storage mechanisms change.
- HTTP processing or upload behavior changes.
- Runtime or development dependencies change substantially.
- CI permissions or external actions change.
- New vulnerabilities or security incidents are identified.
- The project is adapted for production use.

New threats should be linked to appropriate controls,
tests, and remediation decisions.

## 13. Assessment Conclusion

The IP Detector application implements multiple
security controls appropriate to its educational scope.

The principal improvements include:

- Secure OAuth credential handling.
- Validated HTTPS communication.
- Restricted upload destinations.
- Bounded HTTP response processing.
- In-memory report generation.
- SHA-256 upload integrity verification.
- Runtime dependency hash verification.
- Automated security and quality validation.

Residual risks remain associated with external services,
credential misuse, dependency trust, repository protection,
and operating system security.

These risks are documented rather than represented as
fully eliminated.

The current validation baseline demonstrates the
effectiveness of the tested controls within their defined
scope, while recognizing the limits of automated testing
and architecture-based risk assessment.

## 14. References

- [Microsoft Security Development Lifecycle - Secure by Design](https://www.microsoft.com/en-us/securityengineering/sdl/practices/secure-by-design)
- [Microsoft Threat Modeling Tool - STRIDE Threats](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats)
- [Project Architecture](ARCHITECTURE.md)
- [Security Policy](../SECURITY.md)
- [Security Audit Report](SECURITY_AUDIT.md)
- [Project README](../README.md)

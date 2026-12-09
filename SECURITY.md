# Security Policy

## 1. Overview

IP Detector is an educational Python application developed
with an emphasis on secure software development, defense
in depth, and DevSecOps practices.

This document describes the application's security controls,
security assumptions, data handling practices, and known
limitations.

The application is not intended to be an enterprise-grade
security product or a production geolocation platform.

## 2. Security Objectives

The primary security objectives are:

- Protect OAuth credentials from unauthorized disclosure.
- Minimize the collection and exposure of user data.
- Validate information received from external services.
- Restrict communication to expected API destinations.
- Reduce exposure to malicious HTTP responses.
- Verify the integrity of uploaded reports.
- Reduce software supply chain risks.
- Detect security and quality issues during development.
- Prevent accidental disclosure of secrets through Git.

These objectives are based on the confidentiality,
integrity, and availability principles of information
security.

## 3. Secret Management

### 3.1. OAuth Token Handling

The application retrieves the Yandex Disk OAuth token
using one of the following methods:

- The YANDEX_DISK_TOKEN environment variable.
- A secure interactive prompt using Python's getpass module.

Interactive input is recommended for manual execution.

The application rejects missing, empty, or improperly
formatted tokens before initiating external API requests.

If secure interactive input is unavailable, the application
fails rather than intentionally falling back to visible
token entry.

### 3.2. Credential Protection

The OAuth token must never be:

- Hardcoded in application source code.
- Committed to Git.
- Included in documentation or screenshots.
- Passed as a command-line argument.
- Written to application logs.
- Included in generated JSON reports.
- Shared with unauthorized individuals.

OAuth authorization headers are used for authenticated
Yandex Disk REST API requests.

The OAuth authorization header is not forwarded to the
temporary file upload endpoint.

### 3.3. Least Privilege

Users should grant only the permissions required to:

- Create the application directory.
- Upload report files.
- Retrieve resource metadata.
- Verify uploaded file integrity.

OAuth credentials should be revoked and replaced if
unauthorized disclosure is suspected.

### 3.4. Secret Storage Limitations

The application does not provide a dedicated secrets vault.

Environment variables and process memory remain subject
to operating system security controls.

The application does not guarantee secure erasure of
credential material from process memory.

## 4. Network Security

### 4.1. Transport Layer Security

External API communication uses HTTPS.

TLS certificate verification remains enabled.

The application does not intentionally disable certificate
validation or permit insecure HTTP upload destinations.

Network security depends on trusted certificate authorities,
DNS infrastructure, and the security of external providers.

### 4.2. HTTP Redirect Protection

Automatic HTTP redirect following and redirect resolution
are disabled through the shared NoRedirectSession class.

Unexpected redirect responses are treated as unsuccessful
API responses.

This reduces the risk of unexpected destination changes,
credential exposure, and unintended response buffering.

### 4.3. Upload Destination Validation

Temporary Yandex Disk upload URLs are validated before use.

The validation process enforces:

- HTTPS scheme.
- Default HTTPS port or explicit port 443.
- Expected Yandex upload hostname patterns.
- Presence of a URL path.
- Absence of embedded user credentials.
- Absence of URL fragments.
- Rejection of whitespace and invalid characters.

Unexpected destinations are rejected before an upload
request is initiated.

These controls reduce server-side request forgery and
destination manipulation risks but do not eliminate all
DNS-related risks.

### 4.4. Proxy and Environment Trust

Environment-based network configuration is disabled for
Yandex Disk HTTP sessions through:

    session.trust_env = False

This reduces the risk of unintended proxy or environment
credential use for authenticated requests.

The ipify and IPinfo clients retain the default Requests
environment trust behavior.

Users should execute the application in a trusted network
and operating system environment.

### 4.5. Network Timeouts

All external API requests use explicit connection and
read timeouts.

Timeout values:

| API Client | Connect Timeout | Read Timeout |
|---|---:|---:|
| IpifyClient | 3.05 seconds | 10 seconds |
| IPInfoClient | 3.05 seconds | 10 seconds |
| YandexDiskClient | 3.05 seconds | 15 seconds |

These timeouts limit certain network delays but do not
establish an absolute deadline for an entire HTTP request
or application execution.

## 5. Input and Response Validation

### 5.1. IP Address Validation

The application uses Python's ipaddress module to validate
IPv4 addresses.

The following inputs are rejected:

- Invalid IPv4 addresses.
- IPv6 addresses.
- Private and non-global IPv4 addresses.
- Loopback addresses.
- Multicast addresses.
- Reserved documentation addresses.

Only validated public IPv4 addresses are submitted to
the geolocation service.

The IP address returned by IPinfo must match the requested
IP address.

### 5.2. Geographic Information Validation

City information must be a non-empty string.

The application rejects:

- Missing city information.
- Unexpected data types.
- Empty or whitespace-only values.
- Values exceeding 200 characters.
- Non-printable characters.

IP geolocation is approximate and must not be interpreted
as an exact physical location.

### 5.3. HTTP Response Size Protection

All API clients use streaming HTTP requests.

Successful API response bodies that require processing
are limited to 64 KiB.

Response content is processed in chunks rather than being
loaded without an application-defined size limit.

Unexpected compressed response bodies are rejected
before their content is consumed.

Unnecessary response bodies are not intentionally read.

HTTP responses and sessions are closed after processing,
including when exceptions occur.

These controls reduce memory exhaustion and decompression
risks but do not provide complete denial-of-service
protection.

## 6. Data Protection and Privacy

### 6.1. Data Inventory

| Data | Purpose | Handling |
|---|---|---|
| Public IPv4 address | IP detection and geolocation | Process memory and remote report |
| City | Approximate geographic information | Process memory and remote report |
| OAuth token | Yandex Disk authorization | Environment variable or interactive input |
| Temporary upload URL | File upload authorization | Process memory |
| Report SHA-256 | Integrity verification | Process memory and remote metadata |
| Operational messages | Application diagnostics | Standard error output |

### 6.2. Data Minimization

Generated reports contain only two fields:

- Public IPv4 address.
- City.

The application does not intentionally collect additional
user profile information, device identifiers, or account
details.

Although external API responses may contain additional
information, only the required report fields are retained
for report generation.

### 6.3. Local Data Handling

JSON reports are serialized into UTF-8 bytes in memory.

The application does not intentionally create:

- Local JSON report files.
- Local application log files.
- Local OAuth credential files.

This reduces unnecessary local exposure but does not
prevent operating system paging, memory inspection,
terminal recording, or other system-level data retention.

### 6.4. External Data Processing

The application communicates with three external services:

| Service | Purpose |
|---|---|
| ipify | Public IPv4 detection |
| IPinfo | Approximate city-level geolocation |
| Yandex Disk | Report storage and integrity verification |

The public IP address is transmitted to IPinfo.

The generated JSON report is uploaded to Yandex Disk.

Users should review the applicable privacy policies of
these services before running the application.

### 6.5. Remote Data Retention

Reports are stored in the dedicated IP-Detector directory.

Each report receives a unique UUID4-based filename.

Existing reports are not intentionally overwritten.

The application does not implement automatic retention
or remote report deletion.

Users are responsible for managing access permissions,
retention periods, and deletion of stored reports.

## 7. Data Integrity

### 7.1. Upload Integrity Verification

Before uploading a report, the application calculates:

- The expected file size in bytes.
- The expected SHA-256 digest.

After uploading, the application retrieves remote metadata
from the Yandex Disk REST API.

The verification process checks:

- The resource type is a file.
- The reported file size is an integer.
- The reported file size matches the original content.
- The reported SHA-256 digest matches the original digest.

The application reports successful completion only after
these checks pass.

Temporary metadata unavailability is handled through a
limited verification retry mechanism.

### 7.2. Integrity Assurance Limitations

SHA-256 verification provides evidence that the uploaded
content matches the digest reported by Yandex Disk.

It does not independently authenticate the storage provider
or protect against a malicious provider returning false
metadata.

The integrity mechanism therefore depends on trusted HTTPS
communication and accurate remote metadata.

## 8. Secure Logging and Error Handling

The application uses centralized operational logging.

Expected configuration and API errors are represented
by application-specific exceptions.

Operational error messages are designed to avoid exposing:

- OAuth credentials.
- Raw HTTP response bodies.
- Temporary upload URLs.
- Sensitive underlying exception details.
- Actual IP addresses and city information.

The generated report filename may be returned as part
of normal application output.

Unexpected failures are handled using a generic error
message rather than a detailed traceback during normal
application execution.

A universal redaction filter for arbitrary log messages
is not currently implemented.

Debugging tools and third-party instrumentation may
introduce additional data exposure risks.

## 9. Software Supply Chain Security

### 9.1. Runtime Dependency Management

Runtime dependencies are explicitly version-pinned.

The requirements.lock.txt file contains:

- Five pinned runtime packages.
- SHA-256 hashes for approved wheel artifacts.

The validated baseline contains 175 package hashes.

The recommended installation command enables mandatory
hash verification and prohibits source distributions:

    python -m pip install --require-hashes --only-binary=:all: -r requirements.lock.txt

Both successful package verification and rejection of
an incorrect SHA-256 hash have been tested.

### 9.2. Dependency Vulnerability Management

The project uses pip-audit to identify known vulnerabilities
in Python dependencies.

Dependency consistency is checked using pip check.

Dependencies should be reviewed and updated when relevant
security advisories become available.

Package hashes must be reviewed and regenerated whenever
locked dependency versions change.

Hash verification does not establish the trustworthiness
of the original package publisher.

### 9.3. Development Dependencies

Primary development tools are version-pinned.

Development dependencies and their transitive dependencies
are not fully hash-locked.

This remains a software supply chain limitation.

## 10. Secure Development Lifecycle

The project incorporates security activities throughout
the software development lifecycle.

| Activity | Implementation |
|---|---|
| Security requirements | Application security objectives |
| Secure architecture | Modular API clients and trust boundaries |
| Secure implementation | Input validation and credential handling |
| Unit testing | Pytest |
| Security regression testing | Negative and failure-path tests |
| Code quality analysis | Ruff |
| Static security analysis | Bandit |
| Dependency vulnerability analysis | pip-audit |
| Secret scanning | Gitleaks |
| CI workflow validation | actionlint |
| Continuous integration | GitHub Actions |
| Threat modeling | STRIDE |

## 11. CI/CD Security

The GitHub Actions workflow implements:

- Read-only repository permissions.
- GitHub Actions pinned to full commit SHAs.
- A Gitleaks container image pinned to a SHA-256 digest.
- Network isolation for Gitleaks containers.
- Read-only source directory mounts.
- An isolated Python virtual environment.
- Mandatory runtime package hash verification.
- Static security and dependency analysis.
- Automated regression testing.
- A minimum test coverage threshold of 90%.
- A 15-minute job execution timeout.

Real OAuth credentials are not required by the CI workflow.

Automated tests use controlled HTTP mocks and do not
intentionally perform live application API requests.

Changes should be submitted through feature branches
and pull requests.

All CI checks should pass before changes are merged
into the main branch.

At the validation baseline, mandatory branch protection
was deferred because of repository visibility and GitHub
plan limitations.

Until enforcement is enabled, the merge policy is followed
manually.

## 12. Security Validation Baseline

Validation date: December 9, 2026.

| Security Metric | Result |
|---|---|
| Automated tests | 177 passed |
| Statement coverage | 100% |
| Branch coverage | 100% |
| Windows automated testing | Passed |
| Linux automated testing | Passed |
| External API integration on Windows | Passed |
| Bandit | No issues identified |
| pip-audit | No known vulnerabilities found |
| Gitleaks | No secrets detected |
| Ruff | All checks passed |
| actionlint | Passed |
| GitHub Actions | Passed |
| Dependency hash negative test | Passed |

These results represent a point-in-time validation baseline.

Automated analysis and full code coverage do not establish
that the application is free of vulnerabilities.

Detailed findings are documented in:

[Security Audit Report](docs/SECURITY_AUDIT.md)

## 13. Residual Risks

The following risks and limitations remain within the
current educational project scope.

| ID | Residual Risk | Existing Mitigation |
|---|---|---|
| SEC-004 | No absolute HTTP execution deadline | Explicit connection and read timeouts |
| SEC-005 | Reliance on trusted DNS infrastructure | HTTPS validation and destination allowlisting |
| SEC-006 | No explicit maximum OAuth token length | Token format and character validation |
| SEC-007 | Default environment trust for non-authenticated API clients | Environment trust disabled for Yandex Disk |
| SEC-008 | No universal log redaction filter | Controlled application error messages |
| SUP-001 | Development dependencies not fully hash-locked | Version pinning of primary tools and vulnerability scanning |
| PRIV-001 | Remote report retention | Data minimization and user-managed deletion |
| CI-001 | Branch protection not enforced at baseline | Manual pull request and CI validation policy |
| EXT-001 | External API availability and rate limits | Timeouts and controlled error handling |

These limitations should be reviewed before adapting the
application for production use.

Additional analysis is available in:

[STRIDE Threat Model](docs/THREAT_MODEL.md)

## 14. Security Incident Response

If credential exposure or another security incident is
suspected:

1. Stop affected application executions.
2. Revoke exposed OAuth credentials.
3. Review relevant Yandex Disk account activity.
4. Identify potentially affected reports and repositories.
5. Remove exposed information where appropriate.
6. Investigate the cause of the exposure.
7. Implement corrective security controls.
8. Repeat the relevant security scans and regression tests.
9. Document the incident and remediation results.

Removing a secret from the latest Git commit does not
necessarily remove it from repository history.

Exposed credentials must be revoked rather than relying
solely on repository cleanup.

## 15. Responsible Vulnerability Reporting

Security findings should be reported privately to the
project maintainer through an appropriate private channel.

Reports should include:

- A description of the security issue.
- The affected application component.
- Potential security impact.
- Safe reproduction steps using synthetic data.
- Suggested remediation, where available.

Do not include real OAuth credentials, actual user IP
reports, or other sensitive information in public issues.

Security testing must be limited to systems and accounts
for which the tester has appropriate authorization.

## 16. Security Documentation

| Document | Purpose |
|---|---|
| [README.md](README.md) | Application overview and usage |
| [Architecture](docs/ARCHITECTURE.md) | Components and trust boundaries |
| [Threat Model](docs/THREAT_MODEL.md) | STRIDE threat analysis |
| [Security Audit](docs/SECURITY_AUDIT.md) | Security findings and validation results |

---

Security is an ongoing process. The controls described in
this policy reduce identified risks but do not guarantee
absolute application security.

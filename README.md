# IP Detector

**English** | [Русский](README_RU.md)

A security-focused Python command-line application that detects the current public IPv4 address, retrieves its approximate geographic location, and uploads a verified JSON report to Yandex Disk.

The project was developed as a final assignment for the Netology AI program, with additional emphasis on secure software development, automated testing, and DevSecOps practices.

## Project Status

| Metric | Result |
|---|---|
| Application status | Functional |
| Python version tested | 3.14.4 |
| Tested platforms | Windows and Ubuntu 24.04 |
| Automated tests | 177 passed |
| Statement coverage | 100% (319/319) |
| Branch coverage | 100% (96/96) |
| Static security analysis | No issues identified |
| Dependency vulnerability audit | No known vulnerabilities found |
| Secret scanning | No leaks detected |
| GitHub Actions CI | Passed |

Validation baseline: December 9, 2026.

Security scan results reflect the findings at the time of testing
and do not guarantee the absence of vulnerabilities.

## Table of Contents

- [IP Detector](#ip-detector)
  - [Project Status](#project-status)
  - [Table of Contents](#table-of-contents)
  - [Features](#features)
  - [Assignment Requirements](#assignment-requirements)
  - [Architecture](#architecture)
    - [Application Workflow](#application-workflow)
  - [Project Structure](#project-structure)
    - [Core Components](#core-components)
  - [Prerequisites](#prerequisites)
  - [Installation](#installation)
    - [Windows — PowerShell](#windows--powershell)
    - [Linux](#linux)
    - [Dependency Management](#dependency-management)
  - [Configuration](#configuration)
  - [Usage](#usage)
    - [Windows](#windows)
    - [Linux](#linux-1)
  - [Example Report](#example-report)
  - [Security Controls](#security-controls)
  - [Automated Testing](#automated-testing)
    - [Install Development Dependencies](#install-development-dependencies)
    - [Run Unit Tests](#run-unit-tests)
    - [Run Tests with Coverage](#run-tests-with-coverage)
    - [Test Coverage Summary](#test-coverage-summary)
    - [Security Testing](#security-testing)
  - [Continuous Integration](#continuous-integration)
    - [CI Security and Quality Gates](#ci-security-and-quality-gates)
  - [Error Handling](#error-handling)
  - [Limitations](#limitations)
  - [Documentation](#documentation)
  - [External Services](#external-services)

## Features

- Public IPv4 address detection using the ipify API.
- Approximate city-level geolocation using the IPinfo API.
- JSON report serialization entirely in memory.
- Automatic creation and verification of a dedicated Yandex Disk
  directory.
- Unique report filenames generated using UUID4.
- Secure upload through the Yandex Disk REST API.
- Post-upload file size and SHA-256 integrity verification.
- Secure OAuth token handling.
- Input and HTTP response validation.
- Structured logging with sanitized error messages.
- Automated security and quality checks through GitHub Actions.

## Assignment Requirements

The following table maps the original assignment requirements
to the application implementation.

| Requirement | Implementation | Status |
|---|---|---|
| Detect the current public IP address | IpifyClient | Implemented |
| Retrieve the city associated with the IP address | IPInfoClient | Implemented |
| Generate a JSON report | report.py | Implemented |
| Upload the report to Yandex Disk | YandexDiskClient | Implemented |
| Use a dedicated remote directory | IP-Detector | Implemented |
| Avoid leaving a local JSON report | In-memory serialization | Implemented |
| Implement a separate class for each API service | clients/ package | Implemented |
| Maintain a separate Git repository | Git and GitHub | Implemented |
| Provide application dependencies | requirements.txt | Implemented |
| Follow Python coding conventions | PEP 8 and Ruff checks | Implemented |

The project also includes security controls and automated
validation beyond the original assignment requirements.

## Architecture

The application uses a modular architecture with separate
responsibilities for API communication, configuration, report
generation, and application orchestration.

```mermaid
flowchart TD
    U[User] --> M[Main Application]
    M --> C[Secure Configuration]
    M --> I[IpifyClient]
    I <-->|HTTPS| A[ipify API]
    M --> G[IPInfoClient]
    G <-->|HTTPS| B[IPinfo API]
    M --> R[In-memory JSON Report]
    R --> Y[YandexDiskClient]
    Y <-->|HTTPS and OAuth| D[Yandex Disk REST API]
    Y <-->|HTTPS and JSON upload| E[Trusted Upload Endpoint]
    Y --> V[File Size and SHA-256 Verification]
    M --> L[Sanitized Application Logging]
    I -.-> H[HTTP Security Utilities]
    G -.-> H
    Y -.-> H
```

### Application Workflow

1. Retrieve the OAuth token from the configured environment
   variable or a secure interactive prompt.
2. Request the current public IPv4 address from ipify.
3. Validate the returned IP address.
4. Retrieve and validate city information from IPinfo.
5. Serialize the report into UTF-8 JSON bytes in memory.
6. Create or verify the application directory on Yandex Disk.
7. Request and validate a temporary upload URL.
8. Upload the JSON report without creating a local report file.
9. Verify the uploaded file size and SHA-256 hash.
10. Return the generated filename and application exit status.

## Project Structure

```text
ip-detector/
├── .github/
│   └── workflows/
│       └── ci.yml
├── clients/
│   ├── __init__.py
│   ├── http_utils.py
│   ├── ipify.py
│   ├── ipinfo.py
│   └── yandex_disk.py
├── docs/
│   ├── ARCHITECTURE.md
│   ├── THREAT_MODEL.md
│   └── SECURITY_AUDIT.md
├── tests/
│   ├── conftest.py
│   ├── test_config.py
│   ├── test_http_session.py
│   ├── test_http_utils.py
│   ├── test_ipify.py
│   ├── test_ipinfo.py
│   ├── test_logging.py
│   ├── test_main.py
│   ├── test_report.py
│   └── test_yandex_disk.py
├── .gitignore
├── config.py
├── exceptions.py
├── logging_config.py
├── main.py
├── report.py
├── requirements.txt
├── requirements-dev.txt
├── requirements.lock.txt
├── README.md
└── SECURITY.md
```

### Core Components

| Component | Responsibility |
|---|---|
| main.py | Application orchestration and exit codes |
| config.py | Secure OAuth token retrieval and validation |
| exceptions.py | Application-specific exceptions |
| logging_config.py | Centralized application logging |
| report.py | In-memory JSON serialization |
| clients/ipify.py | Public IPv4 detection |
| clients/ipinfo.py | IP geolocation |
| clients/yandex_disk.py | Remote directory management, upload, and integrity verification |
| clients/http_utils.py | Shared HTTP security controls |
| tests/ | Automated unit and security regression tests |
| .github/workflows/ci.yml | Continuous integration and security checks |

## Prerequisites

- Python 3.14.4, the version used during validation.
- Git.
- Internet access to the required external API services.
- A Yandex account with access to Yandex Disk.
- A valid OAuth token with the permissions required to create
  directories, upload files, and read file metadata.

Other Python versions have not been formally validated.

## Installation

Clone the repository:

```bash
git clone https://github.com/byrovik777/ip-detector.git
cd ip-detector
```

Repository access is required while the repository is private.

### Windows — PowerShell

Create a virtual environment:

```powershell
python -m venv .venv
```

Install verified runtime dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install --require-hashes --only-binary=:all: -r requirements.lock.txt
```

Verify dependency consistency:

```powershell
.\.venv\Scripts\python.exe -m pip check
```

### Linux

Create a virtual environment:

```bash
python3 -m venv .venv
```

Install verified runtime dependencies:

```bash
.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r requirements.lock.txt
```

Verify dependency consistency:

```bash
.venv/bin/python -m pip check
```

### Dependency Management

| File | Purpose |
|---|---|
| requirements.txt | Pinned runtime dependencies |
| requirements.lock.txt | Runtime dependencies with SHA-256 hashes |
| requirements-dev.txt | Development and security testing tools |

Installation from the hashed lock file is recommended.

The runtime lock file contains five pinned packages and 175
SHA-256 hashes covering eligible wheel distributions.

Hash verification protects against unexpected changes to
approved package artifacts. It does not independently establish
that the original packages are trustworthy.

## Configuration

The application supports two methods of OAuth token retrieval:

1. The `YANDEX_DISK_TOKEN` environment variable.
2. A secure interactive prompt if the environment variable
   is not configured.

Interactive token entry is recommended for manual execution.

The token must not be committed to Git, embedded in source code,
included in screenshots, or shared in application logs.

Use a token with the minimum permissions required for the
application workflow.

See [SECURITY.md](SECURITY.md) for additional guidance.

## Usage

### Windows

```powershell
.\.venv\Scripts\python.exe -B main.py
```

### Linux

```bash
.venv/bin/python -B main.py
```

The -B option prevents Python from writing bytecode cache files during application execution.

If no token is configured, the application requests it:

```text
Enter Yandex Disk OAuth token:
```

Token input is hidden during supported interactive execution.

After successful execution, the JSON report is available in
the following Yandex Disk directory:

```text
IP-Detector/
```

Example filename:

```text
ip_report_0123456789abcdef0123456789abcdef.json
```

Each execution generates a unique filename.

The application does not intentionally create a local JSON
report or a local application log file.

## Example Report

```json
{
    "ip": "203.0.113.10",
    "city": "Example City"
}
```

This example uses a reserved documentation IP address and
synthetic city information. It does not contain actual user data
and is not intended as a valid public-IP input for the application.

The generated report contains only the IP address and city.

## Security Controls

The application implements defense-in-depth principles across
its configuration, network communication, data processing,
and development workflow.

| Security Control | Implementation |
|---|---|
| Secret Management | Environment variable or hidden interactive input |
| Transport Security | HTTPS with certificate verification |
| Input Validation | Public IPv4 and city validation |
| Redirect Protection | Redirect following and resolution disabled |
| SSRF Mitigation | Strict upload URL validation and trusted hostname allowlist |
| Proxy Risk Mitigation | Environment trust disabled for Yandex Disk sessions |
| Response Size Limitation | Maximum 64 KiB for processed HTTP response bodies |
| Compression Protection | Unexpected compressed response bodies rejected |
| Upload Size Limitation | Maximum 64 KiB |
| Resource Management | Explicit HTTP response and session cleanup |
| File Integrity | Post-upload SHA-256 verification |
| Metadata Validation | Strict resource type and file size validation |
| Data Minimization | Only IP address and city included in the report |
| Local Data Exposure | In-memory report generation |
| Secure Logging | Sanitized operational messages |
| Dependency Integrity | SHA-256 package hash verification |
| Static Security Analysis | Bandit |
| Dependency Vulnerability Scanning | pip-audit |
| Secret Detection | Gitleaks |
| CI Least Privilege | Read-only repository permissions |
| CI Supply Chain Security | GitHub Actions pinned to commit SHAs and Gitleaks image pinned to a digest |

Additional security details are available in
[SECURITY.md](SECURITY.md).

## Automated Testing

The project includes unit tests, security-focused tests,
and regression tests.

The test suite uses mocked HTTP responses and does not
require actual API credentials.

### Install Development Dependencies

First install runtime dependencies using the verified lock
file as described in the installation section.

Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements-dev.txt
```

Linux:

```bash
.venv/bin/python -m pip install --only-binary=:all: -r requirements-dev.txt
```

Development dependencies are not fully hash-locked.

### Run Unit Tests

Windows:

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests/ -v -p no:cacheprovider
```

Linux:

```bash
.venv/bin/python -B -m pytest tests/ -v -p no:cacheprovider
```

### Run Tests with Coverage

Using Python from the activated virtual environment:

```bash
python -B -m pytest tests/ --cov=clients --cov=config --cov=exceptions --cov=logging_config --cov=main --cov=report --cov-branch --cov-report=term-missing --cov-fail-under=90 -p no:cacheprovider
```

### Test Coverage Summary

| Component | Tests |
|---|---:|
| Configuration and secret management | 12 |
| HTTP session security | 2 |
| HTTP security utilities | 18 |
| IpifyClient | 24 |
| IPInfoClient | 30 |
| YandexDiskClient | 71 |
| Logging | 8 |
| Main application | 9 |
| JSON serialization | 3 |
| **Total** | **177** |

The validated baseline achieved 100% statement and branch
coverage on Windows and Linux.

### Security Testing

The test suite covers scenarios including:

- Invalid, private, reserved, and multicast IP addresses.
- Unexpected HTTP responses and redirects.
- Invalid JSON and unexpected response structures.
- Oversized and compressed HTTP response bodies.
- Network failures and TLS-related exceptions.
- Untrusted upload destinations.
- Invalid uploaded file metadata.
- Incorrect SHA-256 hashes.
- Missing or invalid OAuth tokens.
- Sensitive information exposure in error messages.
- HTTP resource cleanup.

Manual integration testing against the three external API
services was completed successfully on Windows.

## Continuous Integration

GitHub Actions automatically runs the DevSecOps workflow
for pushes to the main branch, pull requests targeting
the main branch, and manual workflow dispatches.

```mermaid
flowchart TD
    A[Push or Pull Request] --> B[Repository Checkout]
    B --> C[Whitespace and Secret Checks]
    C --> D[Python Environment Setup]
    D --> E[Verified Runtime Dependencies]
    E --> F[Dependency Consistency Check]
    F --> G[Ruff Code Quality]
    G --> H[Bandit Security Analysis]
    H --> I[pip-audit Dependency Analysis]
    I --> J[Pytest and Branch Coverage]
    J --> K[CI Result]
```

### CI Security and Quality Gates

| Check | Tool |
|---|---|
| Git history and source secret scanning | Gitleaks |
| Dependency integrity | pip with require-hashes |
| Dependency consistency | pip check |
| Code quality | Ruff |
| Static application security testing | Bandit |
| Dependency vulnerability analysis | pip-audit |
| Unit and regression testing | Pytest |
| Minimum test coverage | 90% |

The workflow fails if a required step returns a non-zero
exit status.

The CI workflow does not require the Yandex Disk OAuth token
or perform live application report uploads.

The first CI execution completed successfully on Ubuntu
24.04 in 43 seconds, with all 177 tests passing and 100%
code coverage.

Mandatory branch protection is subject to repository
visibility and GitHub plan capabilities.

## Error Handling

The application uses dedicated exceptions for configuration
and external API errors.

| Exit Code | Meaning |
|---|---|
| 0 | Successful execution |
| 1 | Configuration or API error |
| 2 | Unexpected application error |
| 130 | Execution interrupted by the user |

Operational error messages are designed to avoid exposing
OAuth credentials, raw HTTP responses, and temporary
upload URLs.

## Limitations

- Only public IPv4 addresses are supported.
- IP-based geolocation is approximate and does not provide
  an exact physical location.
- External API availability and rate limits may affect
  application execution.
- HTTPS communication and upload destination validation
  depend on trusted DNS and certificate infrastructure.
- HTTP connection and read timeouts do not establish an
  absolute end-to-end execution deadline.
- Runtime dependencies are hash-locked, but development
  dependencies are not fully hash-locked.
- Automated security scans and full code coverage do not
  prove that the application is free of vulnerabilities.
- Live API integration has been validated on Windows;
  Linux validation covers dependency installation and
  automated testing.
- Reports remain on Yandex Disk until removed by the user.

## Documentation

| Document | Description |
|---|---|
| [SECURITY.md](SECURITY.md) | Security controls and responsible vulnerability reporting |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Application architecture, data flows, and trust boundaries |
| [THREAT_MODEL.md](docs/THREAT_MODEL.md) | STRIDE threat analysis and residual risks |
| [SECURITY_AUDIT.md](docs/SECURITY_AUDIT.md) | Security audit results and findings register |

## External Services

- [ipify](https://www.ipify.org/) — public IP detection.
- [IPinfo](https://ipinfo.io/) — IP geolocation.
- [Yandex Disk REST API](https://yandex.com/dev/disk/rest/) —
  remote file management and upload.

The application sends the public IP address to IPinfo for
geolocation and stores the generated report on Yandex Disk.
Users should understand this data flow before running the
application.

---

Developed as an educational information security project
with an emphasis on secure coding, defense in depth,
automated validation, and DevSecOps practices.

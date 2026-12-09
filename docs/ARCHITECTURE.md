# Application Architecture

## 1. Overview

IP Detector is a modular Python command-line application
that retrieves the current public IPv4 address, determines
its approximate city-level geographic location, and uploads
a verified JSON report to Yandex Disk.

The architecture emphasizes separation of concerns,
data minimization, secure external communication,
testability, and defense in depth.

The application operates as a single Python process.
It does not require a local database, web server,
or persistent application storage.

## 2. Architecture Principles

| Principle | Implementation |
|---|---|
| Separation of concerns | Dedicated modules and API clients |
| Single responsibility | Each API client manages one external service |
| Defense in depth | Multiple independent validation controls |
| Least privilege | Restricted OAuth permissions recommended |
| Data minimization | Reports contain only IP address and city |
| Fail-safe behavior | Invalid responses prevent successful completion |
| Secure defaults | HTTPS, certificate validation, and redirect protection |
| Testability | Isolated components and mocked HTTP communication |
| Maintainability | Shared HTTP utilities and centralized error handling |

## 3. Component Architecture

```mermaid
flowchart TB
    U[User]

    subgraph APP["Local Python Application"]
        M["main.py"]
        C["config.py"]
        L["logging_config.py"]
        R["report.py"]
        X["exceptions.py"]

        subgraph CLIENTS["API Clients"]
            I["IpifyClient"]
            G["IPInfoClient"]
            Y["YandexDiskClient"]
            H["HTTP Security Utilities"]
        end

        M --> C
        M --> L
        M --> R
        M --> I
        M --> G
        M --> Y
        R -->|JSON bytes| M

        I -.-> H
        G -.-> H
        Y -.-> H

        C -.-> X
        I -.-> X
        G -.-> X
        Y -.-> X
        H -.-> X
    end

    subgraph EXT["External API Services"]
        A["ipify API"]
        B["IPinfo API"]
        D["Yandex Disk REST API"]
        E["Yandex Upload Endpoint"]
    end

    U -->|Application execution| M
    I <-->|HTTPS| A
    G <-->|HTTPS| B
    Y <-->|HTTPS and OAuth| D
    Y -->|HTTPS and JSON bytes| E
    M -->|Filename and exit status| U
```

### 3.1. Component Responsibilities

| Component | Responsibility |
|---|---|
| main.py | Application orchestration and exit status |
| config.py | OAuth token retrieval and validation |
| logging_config.py | Centralized operational logging |
| exceptions.py | Application-specific exception types |
| report.py | UTF-8 JSON serialization in memory |
| IpifyClient | Public IPv4 retrieval and validation |
| IPInfoClient | Geographic information retrieval and validation |
| YandexDiskClient | Directory management, file upload, and integrity verification |
| NoRedirectSession | Prevent automatic redirect resolution |
| read_limited_body | Enforce bounded HTTP response processing |

The main application coordinates the workflow without
implementing service-specific HTTP communication.

Shared HTTP controls are centralized in
clients/http_utils.py to reduce code duplication.

## 4. Application Execution Sequence

```mermaid
sequenceDiagram
    actor User
    participant Main
    participant Config
    participant IpifyClient
    participant ipify
    participant IPInfoClient
    participant IPinfo
    participant Report
    participant YandexDiskClient
    participant DiskAPI as Yandex Disk API
    participant Upload as Upload Endpoint

    User->>Main: Execute application
    Main->>Config: Retrieve OAuth token
    Config-->>Main: Validated token

    Main->>IpifyClient: get_public_ip()
    IpifyClient->>ipify: HTTPS GET
    ipify-->>IpifyClient: JSON response
    IpifyClient->>IpifyClient: Validate public IPv4
    IpifyClient-->>Main: Public IPv4

    Main->>IPInfoClient: get_geo_info(ip)
    IPInfoClient->>IPinfo: HTTPS GET
    IPinfo-->>IPInfoClient: Geolocation JSON
    IPInfoClient->>IPInfoClient: Validate IP and city
    IPInfoClient-->>Main: City information

    Main->>Report: build_report(ip, city)
    Report-->>Main: UTF-8 JSON bytes

    Main->>YandexDiskClient: Initialize with token
    Main->>YandexDiskClient: create_folder()
    YandexDiskClient->>DiskAPI: Authenticated PUT

    alt Directory created
        DiskAPI-->>YandexDiskClient: HTTP 201
    else Resource already exists
        DiskAPI-->>YandexDiskClient: HTTP 409
        YandexDiskClient->>DiskAPI: Request resource metadata
        DiskAPI-->>YandexDiskClient: Resource type
        YandexDiskClient->>YandexDiskClient: Verify directory
    end

    Main->>YandexDiskClient: upload_json(content)
    YandexDiskClient->>YandexDiskClient: Calculate size and SHA-256
    YandexDiskClient->>DiskAPI: Request temporary upload URL
    DiskAPI-->>YandexDiskClient: Upload URL metadata
    YandexDiskClient->>YandexDiskClient: Validate upload destination
    YandexDiskClient->>Upload: PUT JSON bytes
    Upload-->>YandexDiskClient: HTTP 201 or 202

    loop Up to five verification attempts
        YandexDiskClient->>DiskAPI: Request file metadata
        DiskAPI-->>YandexDiskClient: Type, size, SHA-256 or HTTP error
        Note over YandexDiskClient: Retry only when metadata returns HTTP 404
    end

    YandexDiskClient->>YandexDiskClient: Verify size and digest
    YandexDiskClient-->>Main: Generated filename
    Main-->>User: Filename and exit code 0
```

The sequence diagram illustrates successful execution
and the expected existing-directory condition.

Unexpected HTTP responses, invalid data, and verification
failures interrupt normal execution through controlled
application exceptions.

Verification stops immediately when valid metadata is
received or an unexpected error occurs.

## 5. Data Flow Diagram

### 5.1. Level 1 Data Flow

```mermaid
flowchart LR
    U["User"]

    subgraph LOCAL["TB-01: Local Execution Environment"]
        C["1.0 Retrieve Credentials"]
        P["2.0 Detect Public IPv4"]
        G["3.0 Retrieve City"]
        R["4.0 Generate Report"]
        D["5.0 Manage Remote Directory"]
        Y["6.0 Upload and Verify Report"]
        L["7.0 Operational Logging"]

        C -->|OAuth token| D
        C -->|OAuth token| Y
        P -->|Validated IPv4| G
        P -->|Validated IPv4| R
        G -->|Validated city| R
        R -->|In-memory JSON bytes| Y
        D -->|Verified directory| Y
    end

    subgraph IP["TB-02: ipify Service"]
        A["Public IP API"]
    end

    subgraph GEO["TB-03: IPinfo Service"]
        B["Geolocation API"]
    end

    subgraph CLOUD["TB-04: Yandex Disk Service"]
        F["Authenticated REST API"]
        E["Temporary Upload Endpoint"]
        S[("Remote JSON Reports")]
    end

    U -->|Environment variable or hidden input| C
    P <-->|HTTPS request and IP response| A
    G <-->|Public IPv4 and city response| B
    D <-->|OAuth and directory metadata| F
    Y <-->|OAuth, upload URL and file metadata| F
    Y -->|HTTPS JSON upload| E
    E --> S
    S -.->|File metadata| F
    Y -->|Generated filename| U
    Y -.->|Operational status| L
    L -->|Sanitized messages| U
```

### 5.2. Data Classification

The following classification is specific to this
educational project's security model.

| Data Asset | Classification | Storage |
|---|---|---|
| OAuth token | Secret | Environment or process memory |
| Temporary upload URL | Sensitive credential-like data | Process memory |
| Public IPv4 address | Privacy-sensitive | Process memory and remote report |
| City information | Privacy-sensitive | Process memory and remote report |
| JSON report | Privacy-sensitive | Process memory and Yandex Disk |
| SHA-256 digest | Integrity metadata | Process memory and remote metadata |
| Generated filename | Operational metadata | Console and Yandex Disk |
| Source code | Non-secret, controlled by repository access | Git repository |
| Application logs | Operational information | Standard error output |

The application intentionally avoids writing local
report files and credential files.

External providers and the operating system may retain
information independently of the application.

## 6. Trust Boundaries

A trust boundary represents a point where information
moves between environments with different security
responsibilities or trust assumptions.

| ID | Boundary | Security Controls |
|---|---|---|
| TB-01 | User and local execution environment | Hidden token input, format validation, sanitized logging |
| TB-02 | Local application and ipify | HTTPS, public IPv4 validation, bounded response processing |
| TB-03 | Local application and IPinfo | HTTPS, IP consistency validation, city validation |
| TB-04 | Local application and Yandex Disk | HTTPS, OAuth, restricted destination validation, SHA-256 verification |
| TB-05 | Developer environment and GitHub | Secret scanning, private repository access, sanitized Git metadata |
| TB-06 | GitHub Runner and external software sources | Pinned Actions, container digest, package hashes |

External service responses are treated as untrusted input
and validated before they are used by the application.

### 6.1. Trust Assumptions

The architecture assumes:

- A reasonably trusted local operating system.
- Valid TLS certificate trust infrastructure.
- Trusted DNS resolution for approved API destinations.
- Correct operation of external API providers.
- Authorized access to the user's Yandex Disk account.
- Accurate file metadata reported by Yandex Disk.
- Integrity of initially approved software artifacts.

These assumptions are not independently guaranteed
by the application.

## 7. HTTP Security Architecture

```mermaid
flowchart TD
    A["API Client"]
    B["NoRedirectSession"]
    C["HTTPS Request with Explicit Timeouts"]
    D{"Expected HTTP Status?"}
    E{"Response Body Required?"}
    F{"Identity Content Encoding?"}
    G["Read Response in Bounded Chunks"]
    H{"Body Within 64 KiB?"}
    I["Close Response and Session"]
    J["Parse and Validate JSON"]
    K["Continue Application Workflow"]
    X["Controlled API Error"]
    Z["Close Network Resources"]

    A --> B --> C --> D
    D -->|No| X
    D -->|Yes| E
    E -->|No| I
    E -->|Yes| F
    F -->|No| X
    F -->|Yes| G
    G --> H
    H -->|No| X
    H -->|Yes| I
    I -->|JSON required| J
    I -->|Status only| K
    J -->|Valid| K
    J -->|Invalid| X
    X --> Z
```

### 7.1. HTTP Security Parameters

| Parameter | Value |
|---|---|
| Maximum processed HTTP body | 64 KiB |
| Response reading chunk size | 8 KiB |
| Maximum upload payload | 64 KiB |
| Connection timeout | 3.05 seconds |
| ipify and IPinfo read timeout | 10 seconds |
| Yandex Disk read timeout | 15 seconds |
| Automatic redirects | Disabled |
| Redirect resolution | Disabled |
| Requested response encoding | Identity |
| TLS certificate verification | Enabled |
| Yandex Disk environment trust | Disabled |

The body size limit applies to response bodies that the
application explicitly processes.

Unnecessary response bodies are not intentionally read.

Explicit timeouts and bounded response processing reduce
resource exhaustion risks but do not provide a strict
end-to-end execution deadline.

## 8. Report Lifecycle

```mermaid
flowchart LR
    A["Validated IPv4 and City"]
    B["JSON Serialization"]
    C["UTF-8 Bytes in Memory"]
    D["Calculate Size and SHA-256"]
    E["Generate UUID4 Filename"]
    F["Validate Upload URL"]
    G["Upload JSON"]
    H["Retrieve Remote Metadata"]
    I{"Size and SHA-256 Match?"}
    J["Successful Completion"]
    K["Controlled Failure"]

    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|Yes| J
    I -->|No| K
```

### 8.1. Report Format

The report contains exactly two fields.

```json
{
    "ip": "203.0.113.10",
    "city": "Example City"
}
```

The example contains synthetic data and a reserved
documentation IP address.

### 8.2. Remote Storage

Reports are stored under:

```text
disk:/IP-Detector/
```

Filename convention:

```text
ip_report_<uuid4_hex>.json
```

The application requests non-overwriting upload behavior.

It does not automatically delete existing reports or
remove uploaded files following a verification failure.

Remote report retention is managed by the user.

### 8.3. Upload Integrity Verification

The following conditions must be satisfied before the
application reports successful upload completion:

- Remote resource type is file.
- Remote file size is an integer.
- Remote file size matches the expected size.
- Remote SHA-256 digest matches the calculated digest.

Metadata verification is attempted up to five times.

A two-second delay is used between retry attempts when
the remote metadata is temporarily unavailable with
HTTP status 404.

The verification relies on metadata returned by Yandex Disk
rather than independently downloading the remote file.

## 9. Error Handling Architecture

```mermaid
flowchart TD
    A["Application Execution"]
    B{"Execution Result"}
    C["Successful Execution"]
    D["ConfigurationError or ApiError"]
    E["Unexpected Exception"]
    F["KeyboardInterrupt"]

    A --> B
    B --> C
    B --> D
    B --> E
    B --> F

    C --> G["Exit Code 0"]
    D --> H["Controlled Message and Exit Code 1"]
    E --> I["Generic Message and Exit Code 2"]
    F --> J["Exit Code 130"]
```

The main application handles expected configuration
and API exceptions.

Unexpected exceptions are handled using a generic
operational error message.

Sensitive underlying exception details are not
intentionally exposed during normal application execution.

## 10. DevSecOps Architecture

### 10.1. Continuous Integration Pipeline

```mermaid
flowchart TD
    A["Push to main, Pull Request or Manual Dispatch"]

    subgraph CI["GitHub Actions - Ubuntu 24.04"]
        B["Checkout Repository"]
        C["Git Whitespace Validation"]
        D["Gitleaks - Git History"]
        E["Gitleaks - Tracked Files"]
        F["Python 3.14.4 and Virtual Environment"]
        G["Install Pinned pip"]
        H["Install Hash-Verified Runtime Dependencies"]
        I["Install Development Dependencies"]
        J["Dependency Consistency Check"]
        K["Ruff"]
        L["Bandit SAST"]
        M["pip-audit SCA"]
        N["Pytest and Branch Coverage"]
        O{"All Checks Passed?"}

        B --> C --> D --> E --> F --> G
        G --> H --> I --> J --> K --> L
        L --> M --> N --> O
    end

    A --> B
    O -->|Yes| P["Successful CI Result"]
    O -->|No| Q["Failed CI Result"]
```

### 10.2. CI Security Controls

| Control | Implementation |
|---|---|
| Repository permissions | contents: read |
| Credential persistence | Disabled during checkout |
| Git history scanning | Full history checkout |
| GitHub Actions integrity | Full commit SHA references |
| Gitleaks container integrity | SHA-256 image digest |
| Gitleaks network access | Disabled |
| Source directory access | Read-only container mounts |
| Python environment | Dedicated virtual environment |
| Runtime package integrity | Mandatory SHA-256 verification |
| Package format | Wheel-only installation |
| Minimum code coverage | 90% |
| Job timeout | 15 minutes |
| Application credentials | Not required |

Development dependencies and pip are not fully
hash-locked. This is a documented supply chain
limitation.

### 10.3. Development Workflow

```mermaid
flowchart LR
    A["Feature Branch"]
    B["Local Validation"]
    C["Git Commit"]
    D["Push Branch"]
    E["Pull Request"]
    F["DevSecOps CI"]
    G{"CI Passed?"}
    H["Review and Merge"]
    I["Remediate Findings"]

    A --> B --> C --> D --> E --> F --> G
    G -->|Yes| H
    G -->|No| I
    I --> B
```

The project follows a feature branch and pull request
workflow.

Changes should only be merged following successful
CI execution and review.

At the validation baseline, mandatory branch protection
was deferred because of private repository plan limitations.

The merge policy is therefore enforced manually until
repository-level enforcement becomes available.

## 11. Deployment Architecture

The application runs locally within a Python virtual
environment.

```mermaid
flowchart TB
    subgraph DEVICE["User Workstation"]
        OS["Windows or Linux"]
        PY["Python 3.14.4"]
        V["Virtual Environment"]
        APP["IP Detector"]
        OS --> PY --> V --> APP
    end

    subgraph INTERNET["External Services"]
        A["ipify"]
        B["IPinfo"]
        C["Yandex Disk API"]
        D["Yandex Upload Endpoint"]
    end

    APP <-->|HTTPS| A
    APP <-->|HTTPS| B
    APP <-->|HTTPS and OAuth| C
    APP -->|HTTPS upload| D
```

No inbound network listener, database, web server,
or application hosting platform is required.

GitHub Actions provides automated validation rather
than production application hosting or deployment.

## 12. Architecture Validation

Validation baseline: December 9, 2026.

| Validation Activity | Result |
|---|---|
| Automated tests on Windows | 177 passed |
| Automated tests on Ubuntu | 177 passed |
| Statement coverage | 100% |
| Branch coverage | 100% |
| External API integration on Windows | All three services passed |
| Runtime dependency hash verification | Passed |
| Negative dependency hash test | Passed |
| GitHub Actions execution | Passed |
| GitHub Actions execution time | 43 seconds |
| Static security analysis | No issues identified |
| Dependency vulnerability analysis | No known vulnerabilities found |
| Secret scanning | No secrets detected |

These results validate the tested implementation
and do not constitute a guarantee of security.

Live API integration on Linux was not included
in the validation baseline.

## 13. Architectural Limitations

The current architecture does not implement:

- A dedicated credential vault.
- An absolute application execution deadline.
- Independent verification by downloading uploaded files.
- Automatic remote report retention or deletion.
- Universal logging redaction.
- Full dependency hashing for development tools.
- Enterprise-grade monitoring or incident detection.
- Distributed execution or high availability.

These capabilities are outside the scope of the
current educational project.

## 14. Related Documentation

- [Project README](../README.md)
- [Security Policy](../SECURITY.md)
- [STRIDE Threat Model](THREAT_MODEL.md)
- [Security Audit Report](SECURITY_AUDIT.md)

---

The architecture prioritizes a small application footprint,
clear security boundaries, controlled data handling,
and repeatable development validation.

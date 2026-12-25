# Security Policy for `dedlin`

## Introduction

Thank you for your interest in the security of this project. As an open-source side project maintained by a single
individual, I take security seriously and appreciate the community's help in keeping it safe.

This document outlines how to report vulnerabilities and provides guidance on how you can manage security in your own
usage of this tool. Please understand that this is not a commercial product, so there is no dedicated security team on
standby. Reports are handled on a best-effort basis, similar to any other bug report.

## Supported Versions

Security updates will only be applied to the **most recent major/minor version** available on PyPI. Please ensure you
are using the latest release to receive security patches.

| Version | Supported |
|---------|----------------------|
| `2.x.x` | :white_check_mark: |
| `< 2.0` | :x: |

## Reporting a Vulnerability

If you discover a security vulnerability, please report it privately. **Do not create a public GitHub issue.**

### GitHub Private Vulnerability Reporting

The preferred way to report a vulnerability is through GitHub's [Private Vulnerability Reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-post-processing-security-vulnerabilities/privately-reporting-a-security-vulnerability). This allows you to report security issues directly to the maintainers in a secure and private manner.

To report a vulnerability:

1. On GitHub.com, navigate to the main page of the repository.
1. Under the repository name, click **Security**.
1. In the left sidebar, under "Reporting", click **Advisories**.
1. Click **Report a vulnerability**.

### Email

Alternatively, you can email me at **`matthewdeanmartin@gmail.com`**.

When reporting, please include the following to help me understand and address the issue quickly:

- The version of the tool you are using.
- A clear description of the vulnerability.
- Steps to reproduce the vulnerability, if possible.
- Any potential impact you've identified.

I will do my best to acknowledge your report within a few days and keep you updated on the progress of any fix. Once a
fix is released, I will credit you for the discovery unless you prefer to remain anonymous.

## Dependency Management

This tool, like most Python projects, relies on third-party libraries.

### For Library Users

If you are using this project as a library, you are responsible for managing and auditing your own dependencies. Tools
like `pip-audit`, `snyk`, or GitHub's Dependabot can help you identify known vulnerabilities in your dependency tree.

### For Application Users (CLI)

The application may ship with pinned dependencies for reproducibility. If you discover that a pinned *transitive
dependency* (a dependency of one of our dependencies) has a known vulnerability, you have a few options:

1. **Override the Dependency:** In your own Python environment, you can force an upgrade of the vulnerable
   sub-dependency. For example, if a library `some-lib` is vulnerable, you can create a `requirements.txt` file with
   `some-lib>=1.2.4` and install it alongside this tool.
1. **Submit an Issue or Pull Request:** Please open an issue on the GitHub repository notifying me of the vulnerability.
   A pull request that updates the dependency and confirms that all tests still pass is the fastest way to get it fixed
   and is greatly appreciated.

## Secure Usage Recommendations

Dedlin reads and writes files with your permissions, and does not use the network. A macro can change any file you can,
so read macros from other people before running them.

`--untrusted` limits a session to the file named on the command line. It restricts Dedlin's own commands. It is not a
sandbox, so use your operating system's tools if you need real isolation.

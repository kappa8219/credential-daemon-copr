# AWS Credential Daemon COPR packaging

This repository packages the upstream AWS Credential Daemon (`credsd`) v0.3.0
TPM-enabled Linux archives as an RPM for x86_64 and aarch64. It does not rebuild
the upstream binaries. The spec verifies the AWS release signature against the
pinned key fingerprint and checks the published SHA-256 digest and each binary's
archive checksum.

> **Preview software:** upstream labels `credsd` a pre-release preview. Commands,
> configuration, APIs, and on-disk formats can change between releases, possibly
> without a migration path.

## Platform and backend notes

The package is built for Fedora 45 and Rawhide. The v0.3.0 Linux binaries link
against OpenSSL 4 (`libcrypto.so.4`), which Fedora 43 and 44 do not provide. The
TPM-enabled archive also needs the `tpm2-tss` runtime libraries; DNF installs
that dependency with the package.

This RPM installs the `creds` and `credsd` binaries only. It deliberately does
not run `credsd install` during RPM installation: that command creates a service
account and systemd socket/service, initializes the selected storage backend,
and should be run explicitly by an administrator.

With a working TPM, initialize the system service with:

```bash
sudo credsd install
```

The TPM archive also supports the file backend. Selecting it explicitly uses a
file-based master key; upstream marks this backend insecure, so use full-disk
encryption:

```bash
sudo credsd install --storage-backend file
```

After upgrading the RPM, run `sudo credsd install` again to refresh and restart
the installed service. Before removing the RPM, uninstall the service with
`sudo credsd uninstall`. Upstream leaves credential data in place when the
service is uninstalled; remove credentials separately with the `creds` commands
if that is intended.

## Update procedure

1. Choose an upstream release and verify its detached signatures using the
   fingerprint recorded in `.copr/KEYS`.
2. Update `Version`, source URLs, and the per-architecture SHA-256 digests in
   `aws-credential-daemon.spec`; update `version` and source names in
   `.copr/Makefile`.
3. Check upstream's Linux dependency and platform requirements before changing
   the Fedora chroots in `.github/workflows/copr.yml`.
4. Build from SCM in COPR. The workflow targets Fedora 45 and Rawhide for both
   x86_64 and aarch64.

Once the GitHub Actions COPR secrets (`COPR_LOGIN`, `COPR_TOKEN`, and
`COPR_USERNAME`) are configured and this repository is pushed to GitHub, pushes
to `main` create/update the `aws-credential-daemon` COPR project and submit
builds.

## Install from COPR

After the COPR project has been created and its build succeeds:

```bash
sudo dnf copr enable ok8219/aws-credential-daemon
sudo dnf install aws-credential-daemon
```

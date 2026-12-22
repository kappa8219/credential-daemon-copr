# AWS Credential Daemon COPR packaging

[![AWS Credential Daemon COPR build status](https://copr.fedorainfracloud.org/coprs/ok8219/aws-credential-daemon/package/aws-credential-daemon/status_image/last_build.png)](https://copr.fedorainfracloud.org/coprs/ok8219/aws-credential-daemon/package/aws-credential-daemon/)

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

This RPM installs the client as `aws-creds` (to avoid colliding with Fedora's
separate `creds` package) and the daemon as `credsd`. It deliberately does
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
service is uninstalled; remove credentials separately with the `aws-creds` CLI
if that is intended.

## Upstream release updates

A daily GitHub Actions workflow checks for a newer stable upstream release. It
verifies both architecture-specific PGP signatures against the pinned key in
`.copr/KEYS`, checks the archive and embedded binary digests, then opens or
updates a pull request with the version and checksum changes. Review and merge
that PR to trigger the COPR builds for Fedora 45 and Rawhide on x86_64 and
aarch64. The release check can also be run manually from the Actions tab.

If upstream rotates its signing key, the updater fails closed; review the new
key and update the pinned key/fingerprint before accepting release updates.

For a manual packaging update, update `Version`, the per-architecture hashes in
`aws-credential-daemon.spec`, and `version` in `.copr/Makefile` after verifying
the upstream release assets. Check Linux runtime requirements before changing
the Fedora chroots in `.github/workflows/copr.yml`.

On pushes to `main`, the GitHub Actions workflow creates or updates the
`aws-credential-daemon` COPR project and submits builds.

## Install from COPR

After the COPR project has been created and its build succeeds:

```bash
sudo dnf copr enable ok8219/aws-credential-daemon
sudo dnf install aws-credential-daemon
```

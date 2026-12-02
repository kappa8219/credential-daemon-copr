%global debug_package %{nil}
%global __strip /bin/true

Name:           aws-credential-daemon
Version:        0.3.0
Release:        2%{?dist}
Summary:        Local daemon for encrypted AWS credentials
License:        Apache-2.0
URL:            https://github.com/aws/credential-daemon

Source0:        https://github.com/aws/credential-daemon/releases/download/v%{version}/credsd-linux-x64-tpm.tar.gz
Source1:        https://github.com/aws/credential-daemon/releases/download/v%{version}/credsd-linux-x64-tpm.tar.gz.sig
Source2:        https://github.com/aws/credential-daemon/releases/download/v%{version}/credsd-linux-aarch64-tpm.tar.gz
Source3:        https://github.com/aws/credential-daemon/releases/download/v%{version}/credsd-linux-aarch64-tpm.tar.gz.sig
Source4:        KEYS

ExclusiveArch:  x86_64 aarch64

BuildRequires:  gnupg2
BuildRequires:  openssl-libs >= 1:4.0.0
BuildRequires:  tar
BuildRequires:  tpm2-tss
Requires:       openssl-libs >= 1:4.0.0
Requires:       tpm2-tss

%description
AWS Credential Daemon (credsd) is a local service that stores credentials in
an encrypted backend and vends short-lived credentials over a local socket.
This package contains the upstream TPM-enabled Linux binaries for x86_64 and
aarch64. The daemon service is installed separately by running `credsd install`
so the administrator can choose and initialize the storage backend explicitly.

%prep
%ifarch x86_64
%global upstream_archive %{SOURCE0}
%global upstream_signature %{SOURCE1}
%global upstream_sha256 c337b74c92f27ce39f89faac63f1b96df8446ba8e2322d6d102c47460ef3c314
%else
%global upstream_archive %{SOURCE2}
%global upstream_signature %{SOURCE3}
%global upstream_sha256 04a865ec2227d2f8e37cd2e14d56a260b7aa66d2b94d82a3aad1fa384f817ae6
%endif

mkdir -m 0700 .gnupg
gpg --no-options --homedir .gnupg --batch --import %{SOURCE4}
fingerprint=$(gpg --no-options --homedir .gnupg --with-colons --fingerprint | awk -F: '$1 == "fpr" { print $10; exit }')
test "$fingerprint" = "91AA53FE815B7D0DC20D1467189A6EBAE4B4D2A4"
echo "%{upstream_sha256}  %{upstream_archive}" | sha256sum --check
gpg --no-options --homedir .gnupg --batch --verify "%{upstream_signature}" "%{upstream_archive}"

mkdir payload
tar -xzf "%{upstream_archive}" --strip-components=1 -C payload
(cd payload && sha256sum --check creds.sha256 credsd.sha256)

%install
install -Dpm 0755 payload/creds %{buildroot}%{_bindir}/aws-creds
install -Dpm 0755 payload/credsd %{buildroot}%{_bindir}/credsd
install -Dpm 0644 payload/LICENSE %{buildroot}%{_licensedir}/%{name}/LICENSE
install -Dpm 0644 payload/NOTICE %{buildroot}%{_licensedir}/%{name}/NOTICE
install -Dpm 0644 payload/THIRD-PARTY-LICENSES.md %{buildroot}%{_licensedir}/%{name}/THIRD-PARTY-LICENSES.md

%check
%{buildroot}%{_bindir}/aws-creds --version | grep -Fx "creds %{version}"
%{buildroot}%{_bindir}/credsd --version | grep -Fx "credsd %{version}"

%files
%license %{_licensedir}/%{name}/LICENSE
%license %{_licensedir}/%{name}/NOTICE
%license %{_licensedir}/%{name}/THIRD-PARTY-LICENSES.md
%{_bindir}/aws-creds
%{_bindir}/credsd

%changelog
* Wed Dec 02 2026 AWS Credential Daemon COPR <noreply@github.com> - 0.3.0-2
- Rename the client command to aws-creds to avoid Fedora's creds package conflict

* Wed Dec 02 2026 AWS Credential Daemon COPR <noreply@github.com> - 0.3.0-1
- Package the upstream TPM-enabled Linux archives for x86_64 and aarch64
- Verify upstream PGP signatures and pinned SHA-256 digests

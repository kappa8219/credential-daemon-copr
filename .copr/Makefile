spec := ../aws-credential-daemon.spec
version := 0.3.0
release_url := https://github.com/aws/credential-daemon/releases/download/v$(version)
outdir ?= $(CURDIR)
sources := credsd-linux-x64-tpm.tar.gz credsd-linux-x64-tpm.tar.gz.sig credsd-linux-aarch64-tpm.tar.gz credsd-linux-aarch64-tpm.tar.gz.sig

.PHONY: srpm
srpm:
	for source in $(sources); do curl --fail --location --output $$source $(release_url)/$$source; done
	rpmbuild -bs --define "_sourcedir $(CURDIR)" --define "_srcrpmdir $(outdir)" $(spec)

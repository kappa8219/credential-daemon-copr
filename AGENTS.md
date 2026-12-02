# Repository instructions

- Never put COPR credentials, tokens, secret environment-variable names, or secret setup instructions in `README.md`. Never commit secret values to any tracked file. Keep public documentation generic and store credentials only in GitHub Actions repository secrets.
- Keep the upstream client installed as `/usr/bin/aws-creds`; do not install it as `/usr/bin/creds`, which conflicts with Fedora's separate `creds` package.

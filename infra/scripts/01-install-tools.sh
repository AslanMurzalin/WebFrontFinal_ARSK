#!/usr/bin/env bash
# Устанавливает terraform и helm в ~/bin (для AWS CloudShell). kubectl и aws уже есть в CloudShell.
set -euo pipefail
mkdir -p "$HOME/bin"
export PATH="$HOME/bin:$PATH"
grep -q 'HOME/bin' "$HOME/.bashrc" 2>/dev/null || echo 'export PATH="$HOME/bin:$PATH"' >> "$HOME/.bashrc"

TF_VERSION="${TF_VERSION:-1.9.8}"
if ! command -v terraform >/dev/null; then
  ARCH=$(uname -m); [ "$ARCH" = "aarch64" ] && ARCH=arm64 || ARCH=amd64
  curl -fsSL "https://releases.hashicorp.com/terraform/${TF_VERSION}/terraform_${TF_VERSION}_linux_${ARCH}.zip" -o /tmp/tf.zip
  unzip -qo /tmp/tf.zip -d "$HOME/bin" terraform
fi
if ! command -v helm >/dev/null; then
  curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | USE_SUDO=false HELM_INSTALL_DIR="$HOME/bin" bash
fi
terraform version | head -1
helm version --short
kubectl version --client | head -1
aws --version

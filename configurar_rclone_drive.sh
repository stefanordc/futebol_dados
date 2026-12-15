#!/usr/bin/env bash
# Configura o remote rclone 'futebol_drive' com um client_id/client_secret próprio
# do projeto GCP 'futebol-515411' e atualiza o secret RCLONE_CONF no GitHub Actions.
set -euo pipefail

REMOTE_NAME="futebol_drive"
ROOT_FOLDER_ID="${DRIVE_ROOT_FOLDER_ID:-1uEjJO06qFo_TFEu7G_KIFE3zwTkEIUNb}"
REPO="${GITHUB_REPO:-stefanordc/futebol_dados}"

if ! command -v rclone >/dev/null 2>&1; then
  echo "rclone não encontrado. Instale com:"
  echo "  curl -fsSL https://rclone.org/install.sh | sudo bash"
  exit 1
fi

CLIENT_ID="${1:-${RCLONE_DRIVE_CLIENT_ID:-}}"
CLIENT_SECRET="${2:-${RCLONE_DRIVE_CLIENT_SECRET:-}}"

if [ -z "$CLIENT_ID" ]; then
  read -r -p "Cole o Google OAuth Client ID (termina em .apps.googleusercontent.com): " CLIENT_ID
fi
if [ -z "$CLIENT_SECRET" ]; then
  read -r -s -p "Cole o Google OAuth Client Secret: " CLIENT_SECRET
  echo
fi

if [ -z "$CLIENT_ID" ] || [ -z "$CLIENT_SECRET" ]; then
  echo "Erro: client_id e client_secret são obrigatórios."
  exit 1
fi

echo "==> Autorizando remote '$REMOTE_NAME' (pasta $ROOT_FOLDER_ID) no navegador..."
rclone config create "$REMOTE_NAME" drive \
  client_id "$CLIENT_ID" \
  client_secret "$CLIENT_SECRET" \
  scope drive \
  root_folder_id "$ROOT_FOLDER_ID"

echo "==> Testando conexão com ${REMOTE_NAME}: ..."
python3 backup_bigquery_drive.py --testar-drive

if command -v gh >/dev/null 2>&1 && gh auth status >/dev/null 2>&1; then
  echo "==> Atualizando secret RCLONE_CONF no repositório $REPO ..."
  rclone config show "$REMOTE_NAME" | gh secret set RCLONE_CONF --repo "$REPO"
  echo "==> Secret RCLONE_CONF atualizado com sucesso!"
else
  echo "==> gh CLI não autenticado. Copie a saída de 'rclone config show $REMOTE_NAME' para o secret RCLONE_CONF no GitHub."
fi

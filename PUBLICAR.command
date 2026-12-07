#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v gh >/dev/null; then
  echo 'Instale o GitHub CLI em https://cli.github.com/ (gratuito) e execute este arquivo novamente.'
  exit 1
fi
if ! gh auth status --hostname github.com >/dev/null 2>&1; then
  gh auth login --hostname github.com --web --git-protocol https
fi
user=$(gh api user --jq .login)
repo=photo-radar-jp
printf '\nEste processo criará o repositório PÚBLICO %s/%s e publicará somente o painel e dados de anúncios públicos. Não há assinatura paga.\n' "$user" "$repo"
read -r -p 'Digite SIM para publicar: ' confirm
[[ "$confirm" == SIM ]] || exit 0
if gh repo view "$user/$repo" >/dev/null 2>&1; then
  echo 'Já existe um repositório com esse nome. Para não sobrescrevê-lo, use o manual README.md.'
  exit 1
fi
if [[ -d .git ]]; then echo 'Já existe um repositório local. Use o manual README.md.'; exit 1; fi
git init -b main
git add .
git -c user.name='Photo Radar' -c user.email="$user@users.noreply.github.com" commit -m 'Photo Radar JP 3.0 Free'
gh repo create "$user/$repo" --public --source=. --remote=origin --push
if ! gh api --method POST "repos/$user/$repo/pages" -f build_type=workflow >/dev/null; then
  echo "Ative Settings > Pages > Source > GitHub Actions em https://github.com/$user/$repo/settings/pages"
fi
echo "Painel (após a primeira publicação bem-sucedida): https://$user.github.io/$repo/"
echo "Para iniciar a primeira busca, abra https://github.com/$user/$repo/actions e escolha Photo Radar JP > Run workflow."
open "https://github.com/$user/$repo/actions" || true

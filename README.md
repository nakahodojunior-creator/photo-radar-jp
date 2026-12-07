# Photo Radar JP 3.0 — Free Cloud Edition

Painel estático em português, pensado para iPhone e Mac. O GitHub Actions executa o coletor a cada seis horas e publica o resultado no GitHub Pages. Não há servidor pago ou computador ligado. Não precisa cadastrar cartão para o fluxo GitHub Free com repositório público e runner padrão.

## Critérios

- Emprego fixo (正社員 / 正職員): salário mínimo explícito de ¥350.000 mensais.
- Freelance (業務委託 / フリーランス): mínimo explícito de ¥16.000 por trabalho ou diária.
- Região: Tóquio, Kanagawa, Kanto e anúncios nacionais identificados pelo texto.
- Faixas: exige que o limite inferior atinja o mínimo; não converte hora em diária ou salário anual em mensal.
- 13 fontes configuradas; apenas os 3 portais de vagas públicas têm extratores de anúncios nesta versão. As demais têm monitor de mudanças e link para cadastro/diretório, sem acesso a propostas privadas.

## Publicação pelo Mac

1. Crie uma conta gratuita em https://github.com/ se necessário.
2. Instale o GitHub CLI (gratuito) em https://cli.github.com/. Se já usa Homebrew, `brew install gh` é uma opção. Confirme que `git` também está instalado.
3. Descompacte o ZIP. Abra o Terminal, digite `cd ` (com espaço), arraste a pasta descompactada para o Terminal e pressione Enter.
4. Execute `bash PUBLICAR.command`. O script solicita login no navegador, confirma a publicação pública, cria o repositório e tenta ativar GitHub Pages. Não sobrescreve repositório existente. Se o GitHub pedir autorização adicional para workflows, siga a autorização oficial no navegador; nunca compartilhe token por chat.
5. No repositório, abra Settings > Pages > Build and deployment > Source > GitHub Actions. Se já estiver selecionado, não altere. Se a opção não estiver disponível, confirme que o repositório é público.
6. Abra Actions > Photo Radar JP > Run workflow > Run workflow (branch main). Se Actions estiver desativado, habilite-o nas configurações do repositório. Se o botão não aparecer imediatamente, recarregue a página após o push inicial.
7. Verifique a execução. Quando o job Publish estiver verde, o endereço estará em Settings > Pages e no resultado do job Publish: `https://SEU-USUARIO.github.io/photo-radar-jp/` (exemplo de formato, não URL já publicada).

### Alternativa sem GitHub CLI

Crie um repositório público vazio chamado `photo-radar-jp` no GitHub e, com Git instalado, use estes comandos dentro da pasta descompactada (troque SEU-USUARIO pela sua conta):

```sh
git init -b main
git add .
git commit -m 'Photo Radar JP 3.0'
git remote add origin https://github.com/SEU-USUARIO/photo-radar-jp.git
git push -u origin main
```

A autenticação HTTPS exige um método oficial do GitHub, como GitHub CLI ou Git Credential Manager. Não use senha comum da conta como senha Git. Depois siga os passos 5–7 acima. O diretório oculto `.github/workflows` precisa estar no repositório; não envie somente a pasta `site`.

## Acesso no iPhone

Safari > abrir o endereço publicado > Compartilhar > Adicionar à Tela de Início. O botão Recarregar resultados apenas lê o último arquivo publicado; para disparar uma pesquisa imediata use Actions > Run workflow. A atualização está prevista para 02:17, 08:17, 14:17 e 20:17 JST (cron em UTC); GitHub pode atrasar ou deixar de executar eventos agendados. O horário de próxima busca mostrado é estimado.

## O que muda na edição gratuita

- Repositório e resultados públicos: NÃO coloque currículo, dados pessoais, senhas, tokens ou favoritos nos arquivos do projeto.
- Favoritos ficam no localStorage do navegador, não são sincronizados entre aparelhos.
- O histórico público é limitado a 1.000 resultados e preservado no JSON do repositório. Vagas não confirmadas em fontes com falha aparecem como desatualizadas.
- As páginas de cadastro são acompanhadas por alterações no conteúdo visível; isso não comprova novas oportunidades.
- A coleta respeita robots.txt e limites de acesso, mas sites podem bloquear a consulta, alterar layout ou exigir JavaScript/login. Não há garantia de cobertura integral; confirme vagas nas fontes originais.
- O GitHub pode desativar agendamentos de repositórios públicos sem atividade por 60 dias. Se ocorrer, reative o workflow no painel Actions. O fluxo registra cada consulta em commit, sujeito às regras do GitHub.
- Não há alertas push nem envio automático de candidaturas. Os resultados começam vazios até a primeira execução real.

## Teste local

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest -v
python3 app.py
python3 -m http.server 8765 --directory site
```

Abra http://localhost:8765. A execução de `app.py` é uma consulta real que requer acesso à internet. Foram testados filtros e comportamento de falha com dados sintéticos, além da sintaxe JavaScript. Não foi validada a coleta ao vivo em todos os 13 sites ou a execução em uma conta GitHub.

Documentação: https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site e https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site

## Tratamento de falhas

As consultas fazem até três tentativas com espera para falhas de conexão e respostas HTTP 403, 408, 429 e erros temporários de servidor. Nenhum proxy, troca de identidade ou contorno de robots.txt é utilizado. Se o site continuar bloqueando o GitHub, o painel mostra Acesso bloqueado, preserva resultados anteriores como desatualizados e informa o último acesso bem-sucedido quando disponível. Bloqueios externos podem exigir consulta manual pelo link da fonte; a atualização automática daquela fonte permanece suspensa até o acesso voltar. O resumo de cada execução no Actions lista a situação das 13 fontes, separando publicação bem-sucedida de cobertura da coleta.

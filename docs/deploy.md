# Deploy em VPS (produção)

Guia para colocar o FinCore no ar numa VPS Linux com Docker, HTTPS automático e backups. O
ensaio completo deste roteiro foi executado localmente em 2026-12-07 (veja `docs/progress.md`).

```text
internet ──80/443──▶ proxy (Caddy, HTTPS) ──rede frontend──▶ app (Robyn) ──rede backend──▶ db (PostgreSQL)
                                                                         migrate (roda e termina)
```

- Só o Caddy publica portas (80 e 443). O app não publica a 8080 e o banco fica numa rede
  interna, sem saída para a internet.
- O app roda com `APP_ENV=production` e **recusa subir** sem `SECURE_COOKIES=true`, sem
  `TRUSTED_PROXIES`, com `AUTH_SECRET` fraco ou com senhas do `.env.example`.
- Cadastro público fechado (`ALLOW_REGISTRATION=false`): o primeiro proprietário é criado
  pelo terminal; os demais usuários entram por **Membros** (`/members`).

## 1. Requisitos

- VPS com Ubuntu 24.04 LTS (ou Debian 12), 2 GB de RAM e 20 GB de disco como ponto de
  partida. O build da imagem (Python + Node) é a etapa que mais consome memória; com 1 GB,
  crie swap antes.
- Um domínio com registro **A** apontando para o IPv4 da VPS (ex.: `financeiro.suaempresa.com.br`).
  Só crie registro AAAA (IPv6) se configurar IPv6 no Docker (veja [Limitações](#limitações-conhecidas)).
- Acesso SSH com chave.

## 2. Preparar o servidor (uma vez)

```bash
# Atualizações automáticas de segurança
sudo apt update && sudo apt -y upgrade
sudo apt -y install unattended-upgrades git curl ufw
sudo dpkg-reconfigure -plow unattended-upgrades

# Firewall: só SSH, HTTP e HTTPS
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw allow 443/udp
sudo ufw enable

# Docker Engine + Compose v2 (repositório oficial: https://docs.docker.com/engine/install/ubuntu/)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"   # saia e entre de novo no SSH
```

Recomendado em `/etc/ssh/sshd_config`: `PasswordAuthentication no` e `PermitRootLogin no`
(teste um novo login com chave antes de fechar a sessão atual).

> Portas publicadas pelo Docker não passam pelas regras do `ufw`. Por isso o
> `compose.prod.yaml` publica apenas 80/443 do Caddy; não publique outras portas.

## 3. Primeiro deploy

```bash
git clone <url-do-repositório> FinCore
cd FinCore
python3 scripts/init-production-env.py --domain financeiro.suaempresa.com.br --email ti@suaempresa.com.br
docker compose up -d --build --wait
docker compose ps        # migrate "exited (0)"; db, app e proxy "healthy"/"running"
```

O `init-production-env.py` cria o `.env` (permissão 600) com senhas e `AUTH_SECRET`
aleatórios e `COMPOSE_FILE=compose.yaml:compose.prod.yaml`; por isso todo `docker compose`
nesse diretório já usa a configuração de produção. **Guarde uma cópia do `.env` num cofre de
senhas.**

Na primeira requisição o Caddy obtém o certificado do Let's Encrypt (o DNS já precisa apontar
para a VPS e as portas 80/443 precisam estar abertas). Confira:

```bash
curl https://financeiro.suaempresa.com.br/health   # {"status": "ok", "database": "connected"}
docker compose logs proxy | grep -i certificate
```

Crie o primeiro proprietário (a senha é pedida sem eco):

```bash
docker compose exec app fincore-create-owner
```

Entre em `https://<domínio>/login`. Outros usuários: **Membros** → adicionar, com o perfil
Proprietário, Financeiro ou Somente leitura.

## 4. Backups

`scripts/backup.sh` gera um `pg_dump` (formato custom) em `BACKUP_DIR`, confere o arquivo com
`pg_restore --list` e apaga dumps com mais de `BACKUP_KEEP_DAYS` dias (padrão 30; `0` mantém
todos). Não para a aplicação.

```bash
./scripts/backup.sh
crontab -e
# 30 3 * * * cd /home/<usuário>/FinCore && ./scripts/backup.sh >> backups/backup.log 2>&1
```

**Copie os backups para fora da VPS** (outro servidor, storage de objetos com `rclone`,
snapshot do provedor). Um backup no mesmo disco não protege contra perda do servidor. Os
dumps contêm dados financeiros: guarde-os criptografados e com acesso restrito.

### Testar a restauração (faça periodicamente)

Restaura num banco temporário, sem tocar no banco em uso:

```bash
docker compose exec -T db sh -c 'createdb -U "$POSTGRES_USER" fincore_restore_test'
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d fincore_restore_test --no-owner --exit-on-error' < backups/fincore-AAAAMMDDTHHMMSSZ.dump
docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d fincore_restore_test -c "select count(*) from financialtransaction"'
docker compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" fincore_restore_test'
```

### Restaurar em produção (desastre)

Substitui os dados atuais pelos do backup. Faça um backup do estado atual antes.

```bash
./scripts/backup.sh                       # guarda o estado atual
docker compose stop proxy app
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --exit-on-error' < backups/<arquivo>.dump
docker compose up -d --wait               # migrate reaplica permissões do usuário restrito
```

Em servidor novo: copie o repositório, o `.env` guardado no cofre e o dump; rode
`docker compose up -d db --wait`, restaure como acima e depois `docker compose up -d --build --wait`.

## 5. Atualizar a versão

```bash
./scripts/deploy.sh
```

O script recusa rodar com alterações locais em arquivos versionados e então: faz backup,
`git pull --ff-only`, reconstrói a imagem, roda o `migrate` (o app só sobe se as migrations
passarem), espera os serviços ficarem saudáveis e consulta `https://<domínio>/health`.

### Rollback

As migrations do FinCore são aditivas, então a versão anterior do código continua
funcionando com o schema novo na maioria dos casos:

```bash
git log --oneline -5
git checkout <commit-anterior>
docker compose up -d --build --wait
```

Se a versão nova tiver gravado dados incompatíveis, restaure o backup feito pelo
`deploy.sh` (seção 4). Volte para a branch principal com `git checkout main` antes do
próximo deploy.

## 6. Operação

```bash
docker compose ps
docker compose logs -f app            # logs rotacionados: 5 arquivos de 10 MB por serviço
docker compose logs -f proxy          # acessos em JSON
docker compose restart app
docker system df                      # espaço usado por imagens antigas
docker image prune                    # remove imagens antigas sem uso (não toca em volumes)
```

**Nunca** rode `docker compose down -v`, `docker volume rm` ou `docker system prune --volumes`
na VPS: os volumes `pgdata` (banco) e `caddy_data` (certificados) são o estado da aplicação.

Monitoramento recomendado: um verificador externo de disponibilidade (UptimeRobot, Healthchecks
etc.) chamando `https://<domínio>/health`, e alerta de disco cheio no provedor.

## Variáveis de produção

| Variável | Onde | Uso |
|---|---|---|
| `COMPOSE_FILE` | `.env` | `compose.yaml:compose.prod.yaml`; ativa Caddy e o modo produção |
| `DOMAIN` / `ACME_EMAIL` | `.env` | Domínio do certificado e e-mail de avisos do Let's Encrypt |
| `APP_ENV` | `compose.prod.yaml` | `production`: liga as checagens de inicialização |
| `SECURE_COOKIES` | `compose.prod.yaml` | `true`: cookies só por HTTPS e HSTS |
| `TRUSTED_PROXIES` | `compose.prod.yaml` | `172.30.0.10`, IP fixo do Caddy na rede `frontend` (aceita IP ou CIDR) |
| `ALLOW_REGISTRATION` | `.env` | `false` por padrão em produção |
| `BACKUP_DIR` / `BACKUP_KEEP_DAYS` | `.env` | Destino e retenção do `scripts/backup.sh` |

## Limitações conhecidas

- **IPv6:** sem IPv6 habilitado na rede do Docker, conexões IPv6 chegam ao Caddy com o IP do
  gateway da rede (proxy do Docker). O limite de 20 falhas de login por IP passaria a valer
  para todos os clientes IPv6 juntos. Mantenha só o registro DNS A ou habilite IPv6 no
  Docker (`"ipv6": true` e `"ip6tables": true` no `daemon.json`, mais uma sub-rede IPv6 na
  rede `frontend`).
- **Um servidor só:** banco e aplicação no mesmo host; não há alta disponibilidade. Para
  isso, use PostgreSQL gerenciado (mantendo os dois usuários e TLS na conexão) e mais de uma
  instância do app atrás do proxy.
- **E-mail e senha esquecida:** não há envio de e-mail, convite nem recuperação de senha pela
  interface. Membros são cadastrados pelo proprietário com senha inicial na página Membros.
- **Integrações** (Pix, boletos, Open Finance) continuam simuladas; nenhuma credencial
  bancária deve ser colocada no servidor.

# ЛР № 8, вариант 8

Кластер ejabberd с общей PostgreSQL. Хост управляет тремя ВМ Debian 13 через Vagrant и Ansible.

| Узел | Адрес | Назначение |
|---|---|---|
| `db-01` | `192.168.56.80` | PostgreSQL |
| `xmpp-01` | `192.168.56.81` | ejabberd |
| `xmpp-02` | `192.168.56.82` | ejabberd |

## Запуск

На хосте нужны VirtualBox, Vagrant, Ansible, Python 3 и OpenSSL. Адрес хоста в сети host-only — `192.168.56.1`.

```bash
ansible-galaxy collection install -r requirements.yml -p .ansible/collections
vagrant up --provider=virtualbox --no-parallel
```

> [!NOTE]
> Секреты создаются в `~/.config/lab8-xmpp` вне проекта. Другой каталог можно задать переменной `LAB8_SECRETS_DIR`.

Пароли пользователей находятся в Vault:

```bash
ansible-vault view --vault-password-file "${LAB8_SECRETS_DIR:-$HOME/.config/lab8-xmpp}/vault-password" "${LAB8_SECRETS_DIR:-$HOME/.config/lab8-xmpp}/vault.yml"
```

Для повторного применения конфигурации:

```bash
vagrant provision xmpp-02
```

## Клиенты

Домен — `chat.lab.test`, порт — `5222`, используется STARTTLS. Подключи `alice@chat.lab.test` к `192.168.56.81`, а `bob@chat.lab.test` к `192.168.56.82`. Для проверки сертификата добавь в клиент `lab-ca.crt` из каталога секретов. При отказе второго узла переподключи Bob к первому.

## Проверки

На чистых ВМ до основного развёртывания установи `ansible-lint` и Molecule с поддержкой Ansible-native, затем выполни:

```bash
export LAB8_SECRETS_DIR="${LAB8_SECRETS_DIR:-$HOME/.config/lab8-xmpp}"
python3 scripts/init-secrets.py --ensure
ANSIBLE_VAULT_PASSWORD_FILE="$LAB8_SECRETS_DIR/vault-password" ansible-lint --project-dir "$PWD"
vagrant up --provider=virtualbox --no-parallel --no-provision
molecule test -s ejabberd
```

> [!NOTE]
> Molecule применяет конфигурацию к запущенным ВМ и проверяет её повторное применение.

> [!TIP]
> Для проверки идемпотентности рабочего стенда повторно запусти `vagrant provision xmpp-02` и убедись, что на всех узлах `changed=0`.

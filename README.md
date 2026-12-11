# ЛР № 8, вариант 8. Кластер ejabberd

Vagrant поднимает три ВМ с Debian 13 без графической среды. Управляющий узел — хост с Vagrant и Ansible. У каждой ВМ один виртуальный процессор. PostgreSQL выделено 512 МБ памяти, двум узлам ejabberd — по 768 МБ. Общая папка Vagrant отключена. NAT используется для загрузки пакетов, сеть VirtualBox host-only — для управления, кластерного и клиентского трафика.

| ВМ | IP | Назначение |
|---|---|---|
| `db-01` | `192.168.56.80` | PostgreSQL 17, учётные записи и архив |
| `xmpp-01` | `192.168.56.81` | ejabberd, первый узел и подготовка схемы БД |
| `xmpp-02` | `192.168.56.82` | ejabberd, второй узел |

## Запуск

На хосте нужны VirtualBox, Vagrant, Ansible, Python 3 и OpenSSL. По умолчанию Vagrant скачивает `cloudsoe/debian-13` версии `202611.15.0` для VirtualBox на amd64. Адрес метаданных задан в Vagrantfile, Vagrant проверяет SHA-256 образа при загрузке. [Описание образа](https://cloudsoe.com/repository/vagrant/debian-13).

Для другого совместимого образа Debian 13 можно задать `LAB8_VAGRANT_BOX`, а для собственного источника — `LAB8_VAGRANT_BOX_URL`. Версия переопределяется через `LAB8_VAGRANT_BOX_VERSION`. Адрес хоста в сети host-only предполагается `192.168.56.1`. При использовании другой сети укажи адреса в `inventory/hosts.yml` и поправь сетевые разрешения в `inventory/group_vars/all.yml`.

Для генерации секретов скрипт ищет OpenSSL в `PATH` и среди установленных пакетов Nix. Путь к исполняемому файлу можно задать переменной `LAB8_OPENSSL`. Команды OpenSSL для ручных проверок запускаются из оболочки, где `openssl` добавлен в `PATH`.

Из каталога `stand/` выполни:

```bash
export LAB8_SECRETS_DIR="$HOME/.config/lab8-xmpp"
ansible-galaxy collection install -r requirements.yml -p .ansible/collections
vagrant up --provider=virtualbox --no-parallel
```

Перед настройкой `xmpp-02` Vagrant проверяет Vault на хосте. При первом запуске генератор создаёт каталог с правами `0700` вне рабочей папки. В `vault.yml` зашифрованы пароли, Erlang cookie и ключи TLS. Файл `vault-password` открывает Vault, а `lab-ca.crt` можно передать XMPP-клиенту. При повторном запуске используются существующие секреты. Если ВМ уже подняты, настройку можно продолжить командой `vagrant provision xmpp-02`. Для получения паролей тестовых пользователей открой Vault локально через `ansible-vault view --vault-password-file "$LAB8_SECRETS_DIR/vault-password" "$LAB8_SECRETS_DIR/vault.yml"`.

Vagrant запускает `site.yml` на хосте после загрузки третьей ВМ. Плейбук настраивает фильтрацию трафика, общую БД, оба узла ejabberd, кластер и пользователей. На TCP 5222 требуется STARTTLS. PostgreSQL на TCP 5432 принимает соединения только от двух ejabberd, TCP 5210 предназначен для связи между ними. Для подтверждения SSL в клиенте установи новый учебный УЦ как доверенный.

## Повторное применение и проверка

Локальные проверки Vault и синтаксиса плейбуков запускаются через `python3 -m unittest discover -s tests -v` после установки коллекции.

```bash
vagrant provision xmpp-02
```

На неизменном стенде ожидается `changed=0` на всех ВМ. Чтобы проверить новое значение, поменяй `ejabberd_sql_pool_size` только в `inventory/host_vars/xmpp-02.yml`, примени конфигурацию и повтори запуск. Конфигурация применяется последовательно. `join_cluster` выполняется только при первичном объединении. Ansible добавляет отсутствующие тестовые учётные записи в PostgreSQL в формате SCRAM ejabberd и сохраняет действующие пароли существующих пользователей.

В клиенте создай профили `alice@chat.lab.test` и `bob@chat.lab.test`. Задай адреса подключения соответственно `192.168.56.81:5222` и `192.168.56.82:5222`. Для сценария отказа останови службу `ejabberd` на второй ВМ и переподключи Bob к первой. `vagrant provision xmpp-02` снова запустит остановленную службу. [Инструкция для отчёта](<../ЛР8 — скриншоты для отчёта.md>).

### Проверка перед основным развёртыванием

Установи `ansible-lint` и версию Molecule с поддержкой Ansible-native. Сценарий использует заранее запущенные тестовые ВМ. Выполняй его в отдельной копии проекта на свободных адресах host-only или до первого запуска рабочего стенда, пока адреса свободны.

```bash
ANSIBLE_VAULT_PASSWORD_FILE="${LAB8_SECRETS_DIR:-$HOME/.config/lab8-xmpp}/vault-password" ansible-lint --project-dir "$PWD"
vagrant up --provider=virtualbox --no-parallel --no-provision
molecule test -s ejabberd
```

Для тестового стенда создай отдельный каталог секретов через `LAB8_SECRETS_DIR` перед запуском. Molecule применяет тот же плейбук, повторяет его для проверки идемпотентности и сверяет права на cookie, различающиеся параметры узлов, состав кластера, учётные записи и сертификаты STARTTLS. Сценарий также проверяет, что оба узла ejabberd принимают пароли из Vault. ВМ остаются доступны после теста. [Настройка Ansible-native](https://docs.ansible.com/projects/molecule/ansible-native/).

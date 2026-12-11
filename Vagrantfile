require "yaml"

inventory = YAML.safe_load_file(File.join(__dir__, "inventory", "hosts.yml"))
groups = inventory.fetch("all").fetch("children")
secret_dir = File.expand_path(ENV.fetch("LAB8_SECRETS_DIR", "~/.config/lab8-xmpp"))
default_box = "cloudsoe/debian-13"
box = ENV.fetch("LAB8_VAGRANT_BOX", default_box)
box_url = ENV.fetch("LAB8_VAGRANT_BOX_URL") do
  "https://boxes.cloudsoe.com/cloudsoe/debian-13.json" if box == default_box
end
box_version = ENV.fetch("LAB8_VAGRANT_BOX_VERSION") do
  "202611.15.0" if box == default_box && !ENV.key?("LAB8_VAGRANT_BOX_URL")
end
machines = {
  "db-01" => [groups.fetch("database"), 512],
  "xmpp-01" => [groups.fetch("xmpp"), 768],
  "xmpp-02" => [groups.fetch("xmpp"), 768]
}

Vagrant.configure("2") do |config|
  config.vm.box = box
  config.vm.box_url = box_url if box_url
  config.vm.box_version = box_version if box_version
  config.vm.synced_folder ".", "/vagrant", disabled: true
  config.ssh.insert_key = true

  machines.each do |name, (group, memory)|
    address = group.fetch("hosts").fetch(name).fetch("ansible_host")
    config.vm.define name do |machine|
      machine.vm.hostname = "#{name}.lab.test"
      machine.vm.network "private_network", ip: address

      machine.vm.provider "virtualbox" do |provider|
        provider.memory = memory
        provider.cpus = 1
      end

      next unless name == "xmpp-02"

      machine.trigger.before [:up, :provision, :reload] do |trigger|
        trigger.name = "Prepare the lab Vault"
        trigger.ruby do |_env, _machine|
          script = File.join(__dir__, "scripts", "init-secrets.py")
          unless system({ "LAB8_SECRETS_DIR" => secret_dir }, "python3", script, "--ensure")
            raise "Vault initialization failed in #{secret_dir}; see the preceding error."
          end
        end
      end

      machine.vm.provision "ansible" do |ansible|
        ansible.playbook = "site.yml"
        ansible.inventory_path = "inventory/hosts.yml"
        ansible.limit = "all"
        ansible.host_key_checking = true
        ansible.vault_password_file = File.join(secret_dir, "vault-password")
      end
    end
  end
end

# Ansible setup and run

Builds the CloudPlus Docker lab: **3 containers, 3 different Linux distros, each
with its own IP, each serving `sample.html` and `login.html` with nginx**.

Do [wslinstall.md](wslinstall.md) first. Lines starting with `C:\>` run in
**Windows cmd**; lines starting with `$` run **inside WSL**.

---

## How it is put together

```
Playbook 2: run.yml  ──runs in order──►  Playbook 1:
                                          1. requirement.yml   network + Linux images
                                          2. install.yml       Docker Engine
                                          3. dockerlaunch.yml  images, network, 3 containers + IPs
                                          4. linux.yml         configure Linux in each container
                                          5. web.yml           copy HTML, nginx, test every IP
```

| Container | Linux | Container IP | From Windows |
|---|---|---|---|
| web-ubuntu | Ubuntu 24.04 | `10.m.1.210` | `http://localhost:8081` |
| web-rocky | Rocky Linux 9 | `10.m.1.220` | `http://localhost:8083` |
| web-mint | Linux Mint 22.3 | `10.m.1.230` | `http://localhost:8082` |

**`m` is your lab number**, set once as `lab_m` in `group_vars/all.yml`
(default `1`, so `10.1.1.210`, `10.1.1.220`, `10.1.1.230`). Change it there, or
for one run: `ansible-playbook run.yml -K -e lab_m=25`. The examples below use
`m = 1`; put your own number in.

All three sit on the Docker bridge network `cloudplus_net` (`10.m.1.0/24`),
which reaches the internet through WSL2's NAT.

**Why tar.gz and not ISO:** a container can't boot an ISO like a VM. Each
distro comes as a WSL/container root filesystem (`.tar.gz`). `docker import`
turns it into a base image, so every container really runs that distro.

- Ubuntu: official WSL rootfs from `cloud-images.ubuntu.com`
- Rocky: official WSL rootfs from `dl.rockylinux.org`
- Mint: Mint has no official tarball, so `dockerlaunch.yml` pulls the Linux Mint
  team's `linuxmintd/mint22.3-amd64` image once and exports it to `mint.tar.gz`

### Files

```
CLOUDPLUS/
├─ wslinstall.md
├─ ansiblesetup.md
├─ web/
│  ├─ sample.html        <- served as the home page
│  └─ login.html         <- served at /login.html
└─ ansible/
   ├─ ansible.cfg
   ├─ inventory.ini      <- localhost (WSL itself)
   ├─ requirements.yml   <- Ansible collections
   ├─ group_vars/all.yml <- ALL settings: distros, IPs, ports, paths
   ├─ run.yml            <- PLAYBOOK 2
   ├─ playbook1/         <- PLAYBOOK 1
   │  ├─ requirement.yml
   │  ├─ install.yml
   │  ├─ dockerlaunch.yml
   │  ├─ linux.yml
   │  └─ web.yml
   ├─ templates/
   │  ├─ Dockerfile.j2   <- base image + nginx
   │  └─ nginx.conf.j2   <- static site config
   ├─ images/            <- created: downloaded .tar.gz (git-ignored)
   └─ build/             <- created: rendered files (git-ignored)
```

---

## Step 1 - Open WSL

```
C:\> wsl -d Ubuntu-24.04
```

(If your distro is just called `Ubuntu` in `wsl -l -v`, use `wsl -d Ubuntu`.)

### You have Docker Desktop installed: turn off its WSL integration

Docker Desktop puts its own `docker` command into your Ubuntu. That clashes
with the Docker Engine `install.yml` installs. In Docker Desktop:
**Settings > Resources > WSL integration**, switch **Ubuntu off**, Apply. Then
`C:\> wsl --shutdown` and reopen WSL. (Or quit Docker Desktop completely.)
`install.yml` stops with a message if the integration is still on.

## Step 2 - Install Ansible

```
$ sudo apt update
$ sudo apt install -y ansible python3-docker python3-yaml nano
$ ansible --version
```

## Step 3 - Build the ansible folder yourself in Linux

You create every folder and file by hand in your Linux home. (Ansible ignores
`ansible.cfg` in folders under `/mnt/c`, so the project has to live in Linux anyway.)
The HTML still comes straight from `C:\...\CLOUDPLUS\web` (set by `web_src` in
`group_vars/all.yml`), so you keep editing the HTML in Windows.

### 3.1 Make the folders

```
$ mkdir -p ~/cloudplus-ansible/{group_vars,templates,playbook1}
$ cd ~/cloudplus-ansible
```

`images/` and `build/` are created by the playbooks, so don't make them.

### 3.2 Create the files

Make each file below, **in this order**, from inside `~/cloudplus-ansible`.
Pick either way for each one:

- **nano:** `nano <file>`, paste the contents, save with `Ctrl+O` then `Enter`, quit with `Ctrl+X`.
- **Paste the whole block:** copy the `cat > ... <<'EOF'` block into the terminal
  in one go (these blocks have no `$` in front, so paste them exactly as shown). It writes the file up to the `EOF` line. Keep the quotes in `'EOF'`
  so the `{{ }}` and `$` in the files are written as they are.

YAML is picky about spaces: indent with **spaces, never Tab**, and keep the
indentation exactly as shown.

#### 3.2.1 `ansible.cfg`

Ansible settings: use inventory.ini, run with sudo.

```
cat > ansible.cfg <<'EOF'
[defaults]
inventory = inventory.ini
host_key_checking = False
retry_files_enabled = False
interpreter_python = /usr/bin/python3
callback_result_format = yaml
deprecation_warnings = False

[privilege_escalation]
become = True
become_method = sudo
EOF
```

#### 3.2.2 `inventory.ini`

The host list: just this WSL machine.

```
cat > inventory.ini <<'EOF'
# Everything runs on the WSL2 machine itself; Docker lives there too.
[lab]
localhost ansible_connection=local
EOF
```

#### 3.2.3 `requirements.yml`

The Ansible collections the playbooks use.

```
cat > requirements.yml <<'EOF'
---
# Install with:  ansible-galaxy collection install -r requirements.yml
collections:
  - name: community.docker
    version: ">=3.8.0"   # docker_image_pull / docker_image_build / docker_container_copy_into
  - name: community.general
  - name: ansible.posix
EOF
```

#### 3.2.4 `.gitignore`

Keeps the big image files out of git (only matters if you use git here).

```
cat > .gitignore <<'EOF'
# Downloaded / exported rootfs tarballs (hundreds of MB each)
images/
# Rendered Dockerfiles and nginx configs
build/
*.retry
EOF
```

#### 3.2.5 `group_vars/all.yml`

**All settings**: your `lab_m`, the 3 distros, IPs, ports, web files.

```
cat > group_vars/all.yml <<'EOF'
---
# ---------------------------------------------------------------------------
# Shared settings for every playbook in playbook1/ and run.yml
# ---------------------------------------------------------------------------

# Folder that holds ansible.cfg / inventory.ini (works no matter which
# playbook file is running).
project_root: "{{ inventory_dir }}"
images_dir: "{{ project_root }}/images"   # rootfs .tar.gz files
build_dir: "{{ project_root }}/build"     # rendered Dockerfiles / configs

# The normal (non-root) WSL user who runs ansible-playbook.
lab_user: "{{ lookup('env', 'SUDO_USER') or lookup('env', 'USER') }}"

timezone: Asia/Manila

# ---- Web content ------------------------------------------------------------
# Only these top-level files are copied. The 'web sim/' folder is never used.
web_src: /mnt/c/Users/Gab/Documents/GitHub/CLOUDPLUS/web
web_files:
  - sample.html
  - login.html
web_index: sample.html
web_root: /var/www/cloudplus      # webroot inside each container

# ---- Docker "public" network ---------------------------------------------
# A user-defined bridge: containers talk to each other by name and reach the
# internet through WSL2's NAT.
# Lab numbering: 10.m.1.x  ->  set your own m here, or per run:
#   ansible-playbook run.yml -K -e lab_m=25
lab_m: 1
docker_network:
  name: cloudplus_net
  subnet: "10.{{ lab_m }}.1.0/24"
  gateway: "10.{{ lab_m }}.1.1"
docker_dns:
  - 1.1.1.1
  - 8.8.8.8

# ---- The 3 containers -----------------------------------------------------
# rootfs_url  -> downloaded as images/<name>.tar.gz in requirement.yml
# export_from -> no official tarball exists, so dockerlaunch.yml pulls this
#                image once and exports it to images/<name>.tar.gz
distros:
  - name: ubuntu
    container: web-ubuntu
    ip: "10.{{ lab_m }}.1.210"
    host_port: 8081
    pkg: apt
    nginx_user: www-data
    rootfs_url: https://cloud-images.ubuntu.com/wsl/releases/24.04/current/ubuntu-noble-wsl-amd64-24.04lts.rootfs.tar.gz

  - name: mint
    container: web-mint
    ip: "10.{{ lab_m }}.1.230"
    host_port: 8082
    pkg: apt
    nginx_user: www-data
    rootfs_url: ""
    export_from: linuxmintd/mint22.3-amd64:latest

  - name: rocky
    container: web-rocky
    ip: "10.{{ lab_m }}.1.220"
    host_port: 8083
    pkg: dnf
    nginx_user: nginx
    rootfs_url: https://dl.rockylinux.org/pub/rocky/9/images/x86_64/Rocky-9-WSL-Base.latest.x86_64.wsl
EOF
```

#### 3.2.6 `templates/Dockerfile.j2`

Template that turns each imported distro into an nginx image.

```
cat > templates/Dockerfile.j2 <<'EOF'
# Rendered by dockerlaunch.yml for: {{ item.name }}
# Base image = the rootfs tar.gz imported with `docker import`.
FROM cloudplus/{{ item.name }}-base:latest

ENV container=docker
{% if item.pkg == 'apt' %}
ENV DEBIAN_FRONTEND=noninteractive
# Stop package scripts from trying to start services during the build.
RUN printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d && chmod +x /usr/sbin/policy-rc.d \
 && apt-get update \
 && apt-get install -y --no-install-recommends nginx ca-certificates \
 && rm -rf /var/lib/apt/lists/*
{% else %}
RUN dnf -y install nginx \
 && dnf clean all
{% endif %}

RUN mkdir -p {{ web_root }}
EXPOSE 80
STOPSIGNAL SIGQUIT
CMD ["nginx", "-g", "daemon off;"]
EOF
```

#### 3.2.7 `templates/nginx.conf.j2`

Template for the nginx config inside each container.

```
cat > templates/nginx.conf.j2 <<'EOF'
# Rendered by web.yml for: {{ item.container }} ({{ item.name }})
user {{ item.nginx_user }};
worker_processes auto;
pid /run/nginx.pid;

events {
    worker_connections 512;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;
    sendfile      on;
    access_log    /var/log/nginx/access.log;
    error_log     /var/log/nginx/error.log;

    server {
        listen 80 default_server;
        server_name _;
        root  {{ web_root }};
        index {{ web_index }};

        # Static files only.
        location / {
            try_files $uri $uri/ =404;
        }

        add_header X-Served-By "{{ item.container }}" always;
    }
}
EOF
```

#### 3.2.8 `playbook1/requirement.yml`

Playbook 1, step 1: network + Linux images.

```
cat > playbook1/requirement.yml <<'EOF'
---
# PLAYBOOK 1 / step 1 - requirement.yml
# Checks the WSL2 machine, sets up internet access for Docker's public
# network, and gets the Linux images (rootfs .tar.gz) for the 3 containers.
- name: "Step 1 - Requirements: network + Linux images"
  hosts: lab
  gather_facts: true

  tasks:
    # ---------------- Pre-flight checks ----------------
    - name: Make sure this is running inside WSL2
      ansible.builtin.assert:
        that: "'microsoft' in ansible_kernel | lower"
        fail_msg: "Kernel '{{ ansible_kernel }}' is not WSL2. Run this from your WSL2 Ubuntu (see wslinstall.md)."

    - name: Make sure the distro is Ubuntu/Debian (Docker install step uses apt)
      ansible.builtin.assert:
        that: ansible_os_family == "Debian"
        fail_msg: "Found {{ ansible_distribution }}. Use the Ubuntu WSL distro."

    - name: Check the web folder exists
      ansible.builtin.stat:
        path: "{{ web_src }}"
      register: web_dir

    - name: Fail early if the web folder is missing
      ansible.builtin.assert:
        that: web_dir.stat.isdir | default(false)
        fail_msg: "{{ web_src }} not found. Is C: mounted at /mnt/c and the CLOUDPLUS repo there?"

    - name: Check each web file exists
      ansible.builtin.stat:
        path: "{{ web_src }}/{{ item }}"
      loop: "{{ web_files }}"
      register: web_file_stats

    - name: Fail if a web file is missing
      ansible.builtin.assert:
        that: item.stat.exists
        fail_msg: "Missing {{ item.item }} in {{ web_src }}"
        quiet: true
      loop: "{{ web_file_stats.results }}"
      loop_control:
        label: "{{ item.item }}"

    # ---------------- Public network / internet access ----------------
    - name: Install basic network tools
      ansible.builtin.apt:
        name: [ca-certificates, curl, iproute2, iptables, dnsutils]
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Check WSL2 has a default route (NAT to Windows)
      ansible.builtin.command: ip route show default
      register: default_route
      changed_when: false
      failed_when: default_route.stdout == ""

    - name: Check WSL2 can reach the internet
      ansible.builtin.uri:
        url: https://download.docker.com
        method: HEAD
        timeout: 15
      register: inet
      retries: 3
      delay: 5
      until: inet.status is defined and inet.status < 400

    - name: Enable IP forwarding so containers can reach the internet
      ansible.posix.sysctl:
        name: net.ipv4.ip_forward
        value: "1"
        sysctl_set: true
        state: present
        reload: true

    - name: Create /etc/docker
      ansible.builtin.file:
        path: /etc/docker
        state: directory
        mode: "0755"

    - name: Give Docker public DNS servers (WSL's own DNS often fails inside containers)
      ansible.builtin.copy:
        dest: /etc/docker/daemon.json
        mode: "0644"
        content: "{{ {'dns': docker_dns, 'iptables': true, 'ip-forward': true} | to_nice_json }}\n"

    # ---------------- Linux images (instead of ISOs) ----------------
    - name: Create images and build folders
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        owner: "{{ lab_user }}"
        mode: "0755"
      loop:
        - "{{ images_dir }}"
        - "{{ build_dir }}"

    - name: Download rootfs tarballs (skipped if already downloaded)
      ansible.builtin.get_url:
        url: "{{ item.rootfs_url }}"
        dest: "{{ images_dir }}/{{ item.name }}.tar.gz"
        owner: "{{ lab_user }}"
        mode: "0644"
        timeout: 600
      loop: "{{ distros | selectattr('rootfs_url') | list }}"
      loop_control:
        label: "{{ item.name }} <- {{ item.rootfs_url | basename }}"
      register: dl
      retries: 3
      delay: 10
      until: dl is succeeded

    - name: Summary
      ansible.builtin.debug:
        msg:
          - "Default route: {{ default_route.stdout }}"
          - "Internet: OK (HTTP {{ inet.status }})"
          - "Images in {{ images_dir }}: {{ distros | selectattr('rootfs_url') | map(attribute='name') | join(', ') }}"
          - "Mint is exported from {{ (distros | selectattr('name', 'eq', 'mint') | first).export_from }} in dockerlaunch.yml (needs Docker first)."
EOF
```

#### 3.2.9 `playbook1/install.yml`

Playbook 1, step 2: Docker Engine.

```
cat > playbook1/install.yml <<'EOF'
---
# PLAYBOOK 1 / step 2 - install.yml
# Installs Docker Engine (official Docker apt repo) and everything Ansible
# needs to drive it.
- name: "Step 2 - Install Docker Engine"
  hosts: lab
  gather_facts: true

  tasks:
    - name: Find where the current docker command comes from
      ansible.builtin.stat:
        path: /usr/bin/docker
        follow: false
      register: docker_bin

    - name: Stop if Docker Desktop's WSL integration owns the docker command
      ansible.builtin.assert:
        that: >-
          not (docker_bin.stat.islnk | default(false)) or
          'docker-desktop' not in (docker_bin.stat.lnk_source | default(''))
        fail_msg: >-
          /usr/bin/docker points to Docker Desktop ({{ docker_bin.stat.lnk_source | default('') }}).
          Turn off Docker Desktop > Settings > Resources > WSL integration for this distro,
          run 'wsl --shutdown' in cmd, reopen WSL and run again.

    - name: Remove old/conflicting Docker packages
      ansible.builtin.apt:
        name: [docker.io, docker-doc, docker-compose, podman-docker, containerd, runc]
        state: absent

    - name: Install prerequisites
      ansible.builtin.apt:
        name: [ca-certificates, curl, gnupg, python3-docker, python3-requests]
        state: present
        update_cache: true

    - name: Create the apt keyrings folder
      ansible.builtin.file:
        path: /etc/apt/keyrings
        state: directory
        mode: "0755"

    - name: Download Docker's GPG key
      ansible.builtin.get_url:
        url: https://download.docker.com/linux/ubuntu/gpg
        dest: /etc/apt/keyrings/docker.asc
        mode: "0644"

    - name: Add the Docker apt repository
      ansible.builtin.apt_repository:
        repo: >-
          deb [arch={{ 'amd64' if ansible_architecture == 'x86_64' else 'arm64' }}
          signed-by=/etc/apt/keyrings/docker.asc]
          https://download.docker.com/linux/ubuntu {{ ansible_distribution_release }} stable
        filename: docker
        state: present

    - name: Install Docker Engine, CLI, containerd, buildx and compose
      ansible.builtin.apt:
        name:
          - docker-ce
          - docker-ce-cli
          - containerd.io
          - docker-buildx-plugin
          - docker-compose-plugin
        state: present
        update_cache: true

    - name: Add {{ lab_user }} to the docker group (takes effect on next WSL login)
      ansible.builtin.user:
        name: "{{ lab_user }}"
        groups: docker
        append: true

    # WSL2 with systemd=true uses systemd; without it we start the service manually.
    - name: Start + enable Docker (systemd)
      ansible.builtin.systemd_service:
        name: docker
        state: restarted
        enabled: true
      when: ansible_service_mgr == "systemd"

    - name: Start Docker (no systemd in this WSL)
      ansible.builtin.command: service docker restart
      when: ansible_service_mgr != "systemd"
      changed_when: true

    - name: Wait for the Docker socket
      ansible.builtin.wait_for:
        path: /var/run/docker.sock
        timeout: 60

    - name: Ask Docker for its version
      community.docker.docker_host_info:
      register: docker_info

    - name: Summary
      ansible.builtin.debug:
        msg: "Docker {{ docker_info.host_info.ServerVersion }} is running ({{ ansible_service_mgr }})."
EOF
```

#### 3.2.10 `playbook1/dockerlaunch.yml`

Playbook 1, step 3: images, network, 3 containers on their IPs.

```
cat > playbook1/dockerlaunch.yml <<'EOF'
---
# PLAYBOOK 1 / step 3 - dockerlaunch.yml
# Turns each rootfs tar.gz into a Docker image, creates the public bridge
# network, and launches the 3 containers - each with its own fixed IP.
- name: "Step 3 - Launch Docker + 3 containers"
  hosts: lab
  gather_facts: false

  tasks:
    - name: Make sure Docker is up
      community.docker.docker_host_info:

    # ---------- Mint: no official tarball, so export one ----------
    - name: Check which rootfs tarballs exist
      ansible.builtin.stat:
        path: "{{ images_dir }}/{{ item.name }}.tar.gz"
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.name }}"
      register: tarballs

    - name: Pull the image to export (only for distros with no tarball yet)
      community.docker.docker_image_pull:
        name: "{{ item.item.export_from }}"
      loop: "{{ tarballs.results }}"
      loop_control:
        label: "{{ item.item.name }}"
      when: not item.stat.exists and item.item.export_from is defined

    - name: Export it to images/<name>.tar.gz
      ansible.builtin.shell: |
        set -euo pipefail
        cid=$(docker create {{ item.item.export_from }} /bin/true)
        docker export "$cid" | gzip > "{{ images_dir }}/{{ item.item.name }}.tar.gz"
        docker rm "$cid" >/dev/null
      args:
        executable: /bin/bash
        creates: "{{ images_dir }}/{{ item.item.name }}.tar.gz"
      loop: "{{ tarballs.results }}"
      loop_control:
        label: "{{ item.item.name }}"
      when: not item.stat.exists and item.item.export_from is defined

    # ---------- tar.gz -> base image (docker import) ----------
    - name: Look for existing base images
      community.docker.docker_image_info:
        name: "cloudplus/{{ item.name }}-base:latest"
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.name }}"
      register: base_info

    - name: Import each rootfs tar.gz as a base image
      ansible.builtin.command: >-
        docker import {{ images_dir }}/{{ item.item.name }}.tar.gz
        cloudplus/{{ item.item.name }}-base:latest
      loop: "{{ base_info.results }}"
      loop_control:
        label: "{{ item.item.name }}"
      when: item.images | length == 0
      changed_when: true

    # ---------- base image + nginx -> web image ----------
    - name: Create a build folder per distro
      ansible.builtin.file:
        path: "{{ build_dir }}/{{ item.name }}"
        state: directory
        mode: "0755"
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.name }}"

    - name: Render each Dockerfile
      ansible.builtin.template:
        src: "{{ project_root }}/templates/Dockerfile.j2"
        dest: "{{ build_dir }}/{{ item.name }}/Dockerfile"
        mode: "0644"
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.name }}"
      register: dockerfiles

    - name: Build the web images (nginx on each distro)
      community.docker.docker_image_build:
        name: "cloudplus/{{ item.item.name }}-web"
        tag: latest
        path: "{{ build_dir }}/{{ item.item.name }}"
        rebuild: "{{ 'always' if item.changed else 'never' }}"
        network: host
      loop: "{{ dockerfiles.results }}"
      loop_control:
        label: "{{ item.item.name }}"

    # ---------- network + containers ----------
    - name: Create the public bridge network
      community.docker.docker_network:
        name: "{{ docker_network.name }}"
        driver: bridge
        ipam_config:
          - subnet: "{{ docker_network.subnet }}"
            gateway: "{{ docker_network.gateway }}"
        state: present

    - name: Launch the 3 containers, each pinned to its own IP
      community.docker.docker_container:
        name: "{{ item.container }}"
        image: "cloudplus/{{ item.name }}-web:latest"
        hostname: "{{ item.container }}"
        networks:
          - name: "{{ docker_network.name }}"
            ipv4_address: "{{ item.ip }}"
        network_mode: "{{ docker_network.name }}"   # only this network, not the default bridge
        published_ports:
          - "{{ item.host_port }}:80"
        dns_servers: "{{ docker_dns }}"
        env:
          TZ: "{{ timezone }}"
        restart_policy: unless-stopped
        state: started
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }} -> {{ item.ip }}"

    - name: Read back each container's IP
      community.docker.docker_container_info:
        name: "{{ item.container }}"
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }}"
      register: cinfo

    - name: Check every container got the IP it was assigned
      ansible.builtin.assert:
        that: >-
          item.container.NetworkSettings.Networks[docker_network.name].IPAddress == item.item.ip
        fail_msg: "{{ item.item.container }} did not get {{ item.item.ip }}"
        quiet: true
      loop: "{{ cinfo.results }}"
      loop_control:
        label: "{{ item.item.container }}"

    - name: Summary
      ansible.builtin.debug:
        msg: "{{ distros | map(attribute='container') | zip(distros | map(attribute='ip')) | map('join', ' = ') | list }}"
EOF
```

#### 3.2.11 `playbook1/linux.yml`

Playbook 1, step 4: configure Linux in each container.

```
cat > playbook1/linux.yml <<'EOF'
---
# PLAYBOOK 1 / step 4 - linux.yml
# Auto-configures the Linux inside each container (the distro itself came
# from the rootfs tar.gz in step 3, which replaces the ISO).
- name: "Step 4 - Configure Linux in each container"
  hosts: lab
  gather_facts: false

  tasks:
    - name: Install base tools (apt distros)
      community.docker.docker_container_exec:
        container: "{{ item.container }}"
        argv:
          - /bin/sh
          - -c
          - >-
            export DEBIAN_FRONTEND=noninteractive &&
            apt-get update -qq &&
            apt-get install -y -qq --no-install-recommends
            curl ca-certificates tzdata procps iproute2 iputils-ping nano &&
            rm -rf /var/lib/apt/lists/*
      loop: "{{ distros | selectattr('pkg', 'eq', 'apt') | list }}"
      loop_control:
        label: "{{ item.container }}"
      changed_when: false

    - name: Install base tools (dnf distros)
      community.docker.docker_container_exec:
        container: "{{ item.container }}"
        argv:
          - /bin/sh
          - -c
          - >-
            dnf -y -q install --allowerasing
            curl ca-certificates tzdata procps-ng iproute iputils nano shadow-utils &&
            dnf clean all
      loop: "{{ distros | selectattr('pkg', 'eq', 'dnf') | list }}"
      loop_control:
        label: "{{ item.container }}"
      changed_when: false

    - name: Set the timezone
      community.docker.docker_container_exec:
        container: "{{ item.container }}"
        argv:
          - /bin/sh
          - -c
          - "ln -sf /usr/share/zoneinfo/{{ timezone }} /etc/localtime && echo {{ timezone }} > /etc/timezone"
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }}"
      changed_when: false

    - name: Create a non-root 'app' user
      community.docker.docker_container_exec:
        container: "{{ item.container }}"
        argv: [/bin/sh, -c, "id app >/dev/null 2>&1 || useradd -m -s /bin/bash app"]
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }}"
      changed_when: false

    - name: Write a login banner with the container's name and IP
      community.docker.docker_container_exec:
        container: "{{ item.container }}"
        argv:
          - /bin/sh
          - -c
          - >-
            printf 'CloudPlus lab\nContainer: %s\nIP: %s\nOS: %s\n'
            '{{ item.container }}' '{{ item.ip }}'
            "$(. /etc/os-release && echo $PRETTY_NAME)" > /etc/motd
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }}"
      changed_when: false

    - name: Check each container's IP and internet access
      community.docker.docker_container_exec:
        container: "{{ item.container }}"
        argv:
          - /bin/sh
          - -c
          - >-
            ip -4 -o addr show eth0 | awk '{print $4}' &&
            curl -s -o /dev/null -w 'internet HTTP %{http_code}\n' --max-time 15 https://example.com
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }}"
      register: net_check
      changed_when: false
      failed_when: >-
        net_check.rc != 0 or
        (item.ip ~ '/') not in net_check.stdout

    - name: Read each OS name
      community.docker.docker_container_exec:
        container: "{{ item.container }}"
        argv: [/bin/sh, -c, ". /etc/os-release && echo $PRETTY_NAME"]
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }}"
      register: osrel
      changed_when: false

    - name: Summary
      ansible.builtin.debug:
        msg: "{{ item.item.container }} ({{ item.item.ip }}): {{ item.stdout }}"
      loop: "{{ osrel.results }}"
      loop_control:
        label: "{{ item.item.container }}"
EOF
```

#### 3.2.12 `playbook1/web.yml`

Playbook 1, step 5: copy the HTML, nginx, test every IP.

```
cat > playbook1/web.yml <<'EOF'
---
# PLAYBOOK 1 / step 5 - web.yml
# Copies sample.html + login.html (top level of CLOUDPLUS\web only) into every
# container and serves them with nginx on each container's own IP.
# Re-run this file after you edit the HTML to push the changes.
- name: "Step 5 - Web content on every container IP"
  hosts: lab
  gather_facts: false

  tasks:
    - name: Make the webroot in each container
      community.docker.docker_container_exec:
        container: "{{ item.container }}"
        argv: [mkdir, -p, "{{ web_root }}"]
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }}"
      changed_when: false

    - name: Copy the HTML files into each container
      community.docker.docker_container_copy_into:
        container: "{{ item.0.container }}"
        path: "{{ web_src }}/{{ item.1 }}"
        container_path: "{{ web_root }}/{{ item.1 }}"
        mode: "0644"
      loop: "{{ distros | product(web_files) | list }}"
      loop_control:
        label: "{{ item.0.container }}: {{ item.1 }}"

    - name: Render an nginx config per container
      ansible.builtin.template:
        src: "{{ project_root }}/templates/nginx.conf.j2"
        dest: "{{ build_dir }}/{{ item.name }}/nginx.conf"
        mode: "0644"
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }}"

    - name: Install the nginx config
      community.docker.docker_container_copy_into:
        container: "{{ item.container }}"
        path: "{{ build_dir }}/{{ item.name }}/nginx.conf"
        container_path: /etc/nginx/nginx.conf
        mode: "0644"
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }}"
      register: nginx_conf

    - name: Test and reload nginx where the config changed
      community.docker.docker_container_exec:
        container: "{{ item.item.container }}"
        argv: [/bin/sh, -c, "nginx -t && nginx -s reload"]
      loop: "{{ nginx_conf.results }}"
      loop_control:
        label: "{{ item.item.container }}"
      when: item.changed

    # ---- Smoke test: every page on every container IP + its host port ----
    - name: Request each page by container IP
      ansible.builtin.uri:
        url: "http://{{ item.0.ip }}/{{ item.1 }}"
        status_code: 200
        timeout: 10
      loop: "{{ distros | product(web_files) | list }}"
      loop_control:
        label: "http://{{ item.0.ip }}/{{ item.1 }}"
      register: by_ip
      retries: 5
      delay: 2
      until: by_ip.status == 200

    - name: Request the index by localhost port (what Windows uses)
      ansible.builtin.uri:
        url: "http://localhost:{{ item.host_port }}/"
        status_code: 200
        timeout: 10
        return_content: false
      loop: "{{ distros }}"
      loop_control:
        label: "http://localhost:{{ item.host_port }}/"

    - name: Where to open the sites
      ansible.builtin.debug:
        msg:
          - "{{ item.container }} ({{ item.name }})"
          - "  WSL / Windows with route: http://{{ item.ip }}/  and  http://{{ item.ip }}/login.html"
          - "  Windows browser:          http://localhost:{{ item.host_port }}/"
      loop: "{{ distros }}"
      loop_control:
        label: "{{ item.container }}"
EOF
```

#### 3.2.13 `run.yml`

Playbook 2: runs the 5 files above in order.

```
cat > run.yml <<'EOF'
---
# PLAYBOOK 2 - run.yml
# Runs every file of Playbook 1 in order. One command builds the whole lab:
#
#   ansible-playbook run.yml -K
#
# Start from a later step with tags, e.g.:  ansible-playbook run.yml -K --tags web
- name: Playbook 2 - CloudPlus Docker lab
  hosts: lab
  gather_facts: false
  become: false
  tasks:
    - name: Starting the lab build
      ansible.builtin.debug:
        msg: "requirement -> install -> dockerlaunch -> linux -> web"
      tags: always

- import_playbook: playbook1/requirement.yml
  tags: [requirement]
- import_playbook: playbook1/install.yml
  tags: [install]
- import_playbook: playbook1/dockerlaunch.yml
  tags: [dockerlaunch]
- import_playbook: playbook1/linux.yml
  tags: [linux]
- import_playbook: playbook1/web.yml
  tags: [web]
EOF
```

### 3.3 Check you have every file

```
$ find . -type f | sort
```

You should see:

```
./.gitignore
./ansible.cfg
./group_vars/all.yml
./inventory.ini
./playbook1/dockerlaunch.yml
./playbook1/install.yml
./playbook1/linux.yml
./playbook1/requirement.yml
./playbook1/web.yml
./requirements.yml
./run.yml
./templates/Dockerfile.j2
./templates/nginx.conf.j2
```

Then check the YAML before going on:

```
$ python3 -c "import yaml,glob; [yaml.safe_load(open(f)) for f in glob.glob('**/*.yml', recursive=True)]; print('YAML OK')"
```

A mistake here shows the file and line number. Fix it with `nano <file>`.

> The same files are also in `CLOUDPLUS\ansible` in the repo, as a reference you
> can compare against.

## Step 4 - Install the Ansible collections

```
$ ansible-galaxy collection install -r requirements.yml
```

## Step 5 - Check the setup before running

```
$ ansible-inventory --graph
$ ansible lab -m ping
$ ansible-playbook run.yml --syntax-check
```

`ping` should print `"ping": "pong"`.

## Step 6 - Change settings (optional)

Everything is in `group_vars/all.yml`:

- `lab_m` - the `m` in `10.m.1.x`
- `distros[].ip` - each container's IP: `.210` Ubuntu, `.220` Rocky, `.230` Mint
  (must stay inside `docker_network.subnet`)
- `distros[].host_port` - the Windows `localhost` port
- `web_files` / `web_index` - which HTML files to copy and which one is the home page
- `timezone`, `docker_dns`

---

## Step 7a - Run it step by step (Playbook 1)

`-K` asks for your WSL password (needed for `sudo`).

```
$ ansible-playbook playbook1/requirement.yml -K
```
Checks it's WSL2, checks the web files, checks internet, enables IP forwarding,
sets Docker DNS, downloads the Ubuntu and Rocky `.tar.gz` (~150 MB each).

```
$ ansible-playbook playbook1/install.yml -K
```
Adds Docker's apt repo, installs Docker Engine, starts it, adds you to the
`docker` group.

```
$ ansible-playbook playbook1/dockerlaunch.yml -K
```
Exports the Mint tarball, `docker import`s all 3 tarballs, builds an nginx image
per distro, creates `cloudplus_net`, starts the 3 containers on their fixed IPs
and checks each one got the right IP.

```
$ ansible-playbook playbook1/linux.yml -K
```
In each container: installs base tools, sets the timezone, adds an `app` user,
writes `/etc/motd`, and checks the container's IP and internet access.

```
$ ansible-playbook playbook1/web.yml -K
```
Copies `sample.html` and `login.html` into each container, installs the nginx
config, reloads nginx, and requests every page on every container IP.

## Step 7b - Or run everything at once (Playbook 2)

```
$ ansible-playbook run.yml -K
```

Run only some steps with tags:

```
$ ansible-playbook run.yml -K --tags web
$ ansible-playbook run.yml -K --tags "dockerlaunch,linux,web"
```

The first run takes a while (downloads + image builds). Later runs reuse
everything and finish quickly.

---

## Step 8 - Check the result

```
$ sudo docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}'
$ sudo docker network inspect cloudplus_net --format '{{range .Containers}}{{.Name}} {{.IPv4Address}}{{"\n"}}{{end}}'
```

Each container has its own IP serving the HTML. From WSL:

```
$ curl -I http://10.1.1.210/
$ curl -I http://10.1.1.220/login.html
$ curl -I http://10.1.1.230/
$ curl -sI http://10.1.1.220/ | grep X-Served-By
```

Each returns `HTTP/1.1 200 OK`. The pages are blank until you write the HTML.

Three different distros:

```
$ for c in web-ubuntu web-mint web-rocky; do sudo docker exec $c cat /etc/motd; echo; done
```

### Open them from Windows

**Option A - localhost ports (works right away):** in your Windows browser open
`http://localhost:8081`, `http://localhost:8082`, `http://localhost:8083`.

**Option B - the container IPs themselves:** Windows doesn't know the route to
`10.m.1.0/24`, so add one that points at WSL. In **cmd as Administrator**:

```
C:\> wsl -d Ubuntu-24.04 -- hostname -I
C:\> route add 10.m.1.0 mask 255.255.255.0 <first IP printed above>
```

Then browse `http://10.m.1.210`, `http://10.m.1.220`, `http://10.m.1.230`.
The WSL IP changes when WSL restarts, so delete and re-add the route then:

```
C:\> route delete 10.m.1.0
```

---

## After you edit the HTML

Edit `C:\Users\Gab\Documents\GitHub\CLOUDPLUS\web\sample.html` / `login.html`
in Windows, then:

```
$ cd ~/cloudplus-ansible && ansible-playbook playbook1/web.yml -K
```

Adding another page: put it in `CLOUDPLUS\web` and add its name to `web_files`
in `group_vars/all.yml` (edit `~/cloudplus-ansible/group_vars/all.yml` with `nano`).

## Day-to-day

| Task | Command |
|---|---|
| Start Docker after reboot (if not using systemd) | `sudo service docker start` |
| Stop the lab | `sudo docker stop web-ubuntu web-mint web-rocky` |
| Start the lab | `sudo docker start web-ubuntu web-mint web-rocky` |
| Shell into a container | `sudo docker exec -it web-rocky bash` |
| nginx logs | `sudo docker logs web-mint` |

The containers use `restart: unless-stopped`, so they come back when Docker starts.

Use `docker` without `sudo` after you log out of WSL once
(`C:\> wsl --shutdown`, then reopen) - your user was added to the `docker` group.

## Remove everything

```
$ sudo docker rm -f web-ubuntu web-mint web-rocky
$ sudo docker network rm cloudplus_net
$ sudo docker image rm cloudplus/ubuntu-web cloudplus/mint-web cloudplus/rocky-web \
    cloudplus/ubuntu-base cloudplus/mint-base cloudplus/rocky-base linuxmintd/mint22.3-amd64
$ rm -rf ~/cloudplus-ansible/images ~/cloudplus-ansible/build
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `[WARNING]: Ansible is being run in a world writable directory ... ignoring it as an ansible.cfg source` | You're in `/mnt/c/...`. `cd ~/cloudplus-ansible` (Step 3) and run from there. |
| `couldn't resolve module/action 'community.docker...'` | `ansible-galaxy collection install -r requirements.yml` |
| `Missing sudo password` | Add `-K` to the command. |
| `Cannot connect to the Docker daemon` | `sudo service docker start` (or turn on systemd, wslinstall.md Step 6). |
| Download step times out | Check internet in WSL (wslinstall.md Step 7); re-run, it resumes where it stopped. |
| `apt-get update` / `dnf` fails during image build | DNS: check `/etc/docker/daemon.json` has the `dns` servers, then `sudo service docker restart`. |
| `Address already in use` for an IP | Another container has it: `sudo docker network inspect cloudplus_net`. Change `ip` in `group_vars/all.yml`. |
| Port 8081-8083 already used on Windows | Change `host_port` in `group_vars/all.yml`. |
| Container IP times out from Windows | The `route add` points at an old WSL IP; delete and re-add it (Option B). |
| `Pool overlaps with other one on this address space` | Another Docker network already uses `10.m.1.0/24`: `sudo docker network ls`, remove it, or pick another `lab_m`. |
| `route add` breaks your real network / Windows already has `10.m.1.x` | Your physical LAN uses the same range. Pick a `lab_m` your LAN doesn't use, or use the localhost ports (Option A). |
| `install.yml` says Docker Desktop integration is on | See "turn off its WSL integration" under Step 1. |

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
$ sudo apt install -y ansible python3-docker rsync
$ ansible --version
```

## Step 3 - Copy the ansible folder into Linux

Ansible **ignores `ansible.cfg` in world-writable folders**, and everything
under `/mnt/c` counts as world-writable. So run it from your Linux home:

```
$ rsync -a --delete /mnt/c/Users/Gab/Documents/GitHub/CLOUDPLUS/ansible/ ~/cloudplus-ansible/ --exclude images --exclude build
$ cd ~/cloudplus-ansible
```

The HTML still comes straight from `C:\...\CLOUDPLUS\web` (set by `web_src` in
`group_vars/all.yml`), so you keep editing the HTML in Windows.

Re-run that `rsync` line whenever you change the playbooks in Windows.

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
in `group_vars/all.yml` (then re-run the `rsync` from Step 3).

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
| `[WARNING]: Ansible is being run in a world writable directory ... ignoring it as an ansible.cfg source` | You're in `/mnt/c/...`. Do Step 3 and run from `~/cloudplus-ansible`. |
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

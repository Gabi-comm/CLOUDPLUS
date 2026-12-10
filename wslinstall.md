# WSL2 setup (from cmd)

This sets up the Linux machine that Ansible and Docker run on. After this, go to
[ansiblesetup.md](ansiblesetup.md).

Lines starting with `C:\>` run in **Windows cmd**. Lines starting with `$` run
**inside WSL (Ubuntu)**. Type only the part after the prompt.

---

## Step 1 - Check Windows is ready

1. Windows 10 22H2+ or Windows 11.
2. Virtualization is on: open **Task Manager > Performance > CPU** and check
   **Virtualization: Enabled**. If it says Disabled, turn on Intel VT-x / AMD-V
   (SVM) in your BIOS.
3. At least ~15 GB free on C: (the 3 Linux images + Docker layers).

## Step 2 - Install WSL2 and Ubuntu

Open **cmd as Administrator** (Start > type `cmd` > right-click > Run as administrator):

```
C:\> wsl --install -d Ubuntu-24.04
```

This turns on the WSL and Virtual Machine Platform features and downloads
Ubuntu 24.04. **Restart Windows** when it asks.

> Already have WSL? Update it instead: `C:\> wsl --update`

## Step 3 - Make WSL2 the default

```
C:\> wsl --set-default-version 2
C:\> wsl --set-default Ubuntu-24.04
```

## Step 4 - First launch: create your Linux user

```
C:\> wsl -d Ubuntu-24.04
```

Pick a username and password. **Remember the password**: Ansible asks for it
(`-K` / "BECOME password") because installing Docker needs `sudo`.

## Step 5 - Check it is WSL **2**

```
C:\> wsl -l -v
```

You should see:

```
  NAME            STATE           VERSION
* Ubuntu-24.04    Running         2
```

If VERSION is `1`, convert it: `C:\> wsl --set-version Ubuntu-24.04 2`

## Step 6 - Turn on systemd (lets Docker start like a normal service)

Inside WSL:

```
$ sudo tee /etc/wsl.conf >/dev/null <<'EOF'
[boot]
systemd=true

[network]
generateResolvConf=true
EOF
```

Back in cmd, restart WSL so it takes effect:

```
C:\> wsl --shutdown
C:\> wsl -d Ubuntu-24.04
```

Check (should print `systemd`):

```
$ ps -p 1 -o comm=
```

## Step 7 - Update Ubuntu and check the internet

```
$ sudo apt update && sudo apt -y upgrade
$ curl -I https://download.docker.com
```

You want `HTTP/2 200` (or 301/302). If the curl hangs:

```
$ sudo sed -i 's/generateResolvConf=true/generateResolvConf=false/' /etc/wsl.conf
$ sudo rm -f /etc/resolv.conf
$ printf 'nameserver 1.1.1.1\nnameserver 8.8.8.8\n' | sudo tee /etc/resolv.conf
```

then `C:\> wsl --shutdown` and open WSL again. A VPN on Windows is the usual cause.

## Step 8 - Check your repo is visible from WSL

Windows drives are mounted under `/mnt`:

```
$ ls /mnt/c/Users/(administrator)/Documents/GitHub/CLOUDPLUS/web
```

You should see `sample.html` and `login.html`.

## Step 9 (optional) - Give WSL more RAM/CPU

Create `C:\Users\Gab\.wslconfig` (in Windows, e.g. with Notepad):

```ini
[wsl2]
memory=8GB
processors=4
```

Then `C:\> wsl --shutdown`.

---

## Handy cmd commands

| Command | What it does |
|---|---|
| `wsl` | Open the default distro |
| `wsl -l -v` | List distros and their WSL version |
| `wsl --shutdown` | Stop all of WSL (use after editing wsl.conf / .wslconfig) |
| `wsl -d Ubuntu-24.04 -- hostname -I` | Print WSL's IP address without opening a shell |
| `wsl --update` | Update the WSL kernel |

Done. Continue with [ansiblesetup.md](ansiblesetup.md).

<p align="center"><a href="README.md"><img alt="Español" src="https://img.shields.io/badge/Espa%C3%B1ol-1B2233?style=for-the-badge"></a> <a href="README.en.md"><img alt="English" src="https://img.shields.io/badge/English-FF2E4D?style=for-the-badge"></a></p>

<p align="center"><img src="docs/capturas/espera.en.webp" alt="The Holdfire window says Hold: a van stopped by a barrier on a night avenue, with the reason beside it"></p>

<h1 align="center">Holdfire</h1>

<p align="center">
  <a href="https://github.com/FW-MechBoy/holdfire/actions/workflows/pruebas.yml"><img alt="Tests" src="https://github.com/FW-MechBoy/holdfire/actions/workflows/pruebas.yml/badge.svg"></a>
  <a href="https://www.python.org/downloads/"><img alt="Python 3.9+" src="https://img.shields.io/badge/Python-3.9%2B-0B7A55"></a>
  <a href="#install-it-on-windows"><img alt="Windows and Linux" src="https://img.shields.io/badge/Windows%20and%20Linux-0B7A55"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/License-MIT-0B7A55"></a>
</p>

An update comes out and you never know whether to install it now or wait a few days. Vendors publish what broke, but nobody is going to read those lists. Holdfire downloads them, compares them with what your computer has, and answers: **“Hold.”**, **“Go ahead.”** or **“I don't know.”**, always with the reason and a link to the official page.

It is free, open source, and needs no accounts or keys. It installs and blocks nothing. It needs internet to download the lists, but it downloads them whole and compares them on your machine: what you have installed never leaves it.

## How to use it

Open it before you update. There is nothing to choose:

- **Hold.** There is an unresolved problem that names something you have, or a serious one that does not say who it happens to.
- **Go ahead.** Nothing published affects you.
- **Up to date.** You have nothing pending.
- **I don't know.** I could not download the list, or your system does not publish one that can be read automatically. It does not guess.

If what is pending fixes security flaws, it also warns you that waiting has a cost.

<img src="docs/capturas/dale.en.webp" alt="The Holdfire window says Go ahead: the published problems are about things this computer does not have">

## Install it on Windows

1. Download the [ZIP](https://github.com/FW-MechBoy/holdfire/archive/refs/heads/main.zip) and extract all of it.
2. Double-click `instalar.cmd`. It doesn't ask for administrator permission: it installs for your user only. Since you downloaded it from the internet, Windows may ask you to confirm.

You don't need Python: the installer downloads the official one from python.org (11 MB), checks that it is the right file and uses it only for this. Then search for **Holdfire** in the Start menu. To remove it: Installed apps, or `instalar.cmd -Quitar`.

You also get the `holdfire` command, which opens the same window.

## Install it on Linux

```
git clone https://github.com/FW-MechBoy/holdfire.git
sudo sh holdfire/instalar.sh
```

Then type `holdfire`. On a desktop it opens in your browser; on a server, in the terminal. It uses the system Python, 3.9 or newer. To remove it: `sudo sh /opt/holdfire/instalar.sh --remove`.

## Try it without installing

With [Python 3.9](https://www.python.org/downloads/) or newer, from the project folder:

```
python -m holdfire
```

There are no libraries to install. On Linux the command is usually `python3`. It uses the system language; choose with `--lang es` or `--lang en`, and the window has a button for it.

## On a Linux server

Without a desktop, the answer shows in the terminal, over SSH too:

```
holdfire --console
```

<img src="docs/capturas/consola.en.png" alt="The same avenue drawn with characters in a terminal: Hold, with the reason and the van stopped">

Press **E** to switch the language. Without `--lang`, it uses the server's, which is often English.

For a script, on Windows or Linux, with the answer as text:

```
holdfire --text
```

It exits with 0 for “Go ahead” or “Up to date”, 1 for “Hold” and 2 if it does not know.

## Where it comes from

| System | What it checks |
| --- | --- |
| Windows 10, 11 and Server 2016 onwards | Microsoft's list of known issues for your version, and the list of releases. From CISA, the Windows flaws already used in attacks |
| Ubuntu | Open Launchpad reports of things an update broke |
| Fedora | Negative votes from people who tested each update, in Bodhi |
| Arch | The official news, which often ask for a manual step |
| Debian, Red Hat and others | It shows what is pending, but answers “I don't know”: I know of no list that can be read automatically |

To tell whether a problem affects you, it looks for a file, a program or a device named in the title or summary, and checks whether you have it.

Tested on Windows 11, Ubuntu 26.04, Fedora 42 and 44, Arch and Debian 12.

## What it can't guarantee

- **“Go ahead” is not a guarantee.** It means nobody published a problem that affects you, not that there is none.
- **Problems show up over the following days.** If the update just came out, it tells you.
- **It compares names.** A problem described another way can slip through, and it shows it under “Could happen to anyone”.
- **On Windows it checks the monthly system update.** Not drivers, Office or Store updates.
- **On Ubuntu, anyone can write a report.** Read it before you decide.
- **On Fedora it downloads the latest 200 published updates.** If you have not updated for weeks, it will say it doesn't know about several.
- **On Linux it depends on your computer's package lists.** If they are old, it tells you.

## Development

The structure, the tests and the rules are in [docs/desarrollo.md](docs/desarrollo.md), in Spanish.

## Who made it

[FW-MechBoy](https://github.com/FW-MechBoy). If it helped you or you found a bug, message me on [LinkedIn](https://www.linkedin.com/in/landradeit).

## License

Free for any use, including at work: [MIT](LICENSE).

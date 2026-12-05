# Which download should I choose?

## I already have a working installation

1. Open [Releases](https://github.com/Biancato-Diego/Undisputed3-NX/releases).
2. Open **Undisputed3-NX 0.136 — Runtime Update**.
3. Expand **Assets** below the release notes.
4. Download **Undisputed3-NX-0.136-update.zip**. This is the recommended update package.
5. Fully close the game, back up the existing installation, and extract the downloaded ZIP.
6. Copy its **switch** folder to the root of the SD card, agreeing to replace `switch/ufc3/ufc3-runtime.nro`.
7. Keep the game directory, shader libraries, saves, caches, settings, and existing forwarder. Relaunch the game.

The separate **ufc3-runtime.nro** asset is the same executable for users who prefer to replace that file manually. **SHA256SUMS.txt** lets you verify the downloads. The ZIP also includes instructions and license notices.

Do not select **Source code (zip)** or **Source code (tar.gz)** if you only want to update the game: those are automatic source archives for developers. The main repository's **Code → Download ZIP** button also downloads sources.

## I want a complete first-time installation

No complete first-time installation bundle is currently published here. The release is an update for existing compatible installations. It does not include:

- The original Xbox 360 game executable and complete data directory.
- The required game shader libraries.
- A forwarder NSP or console keys.

You need the complete extracted files from your own compatible game copy, the runtime, and compatible locally generated shader libraries. Downloading the NRO and the original game files alone does not replace the required shader setup. The public clean-checkout build bootstrap is still incomplete; see [BUILD.md](BUILD.md).

Once those prerequisites are available, follow [INSTALLATION.md](INSTALLATION.md) for the SD card layout and launch requirements. This repository does not provide the original commercial game for download.

## Resumo em português

**Já tem o port funcionando?** Abra **Releases → versão 0.136 → Assets** e baixe **Undisputed3-NX-0.136-update.zip**. Feche o jogo, extraia o ZIP e copie a pasta **switch** para a raiz do cartão, substituindo somente o NRO. Preserve dados do jogo, shaders, saves, configurações e atalho.

**Quer instalar tudo do zero?** Ainda não há um pacote completo de primeira instalação publicado aqui. A atualização não contém o jogo original nem as bibliotecas de shaders necessárias. É preciso usar os dados da própria cópia compatível do jogo e preparar os demais requisitos descritos no guia de instalação.

Os muitos arquivos na página inicial são os **fontes do projeto**. Não use **Code → Download ZIP** nem **Source code** esperando baixar o jogo pronto.

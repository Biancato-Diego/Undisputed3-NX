# Créditos e licenças de terceiros

Adaptação e organização deste port para Switch: **Diego Biancato**.
Isso não atribui ao port a autoria dos projetos e componentes abaixo.
Os avisos existentes nos arquivos foram preservados. A GPL da raiz não
relicencia componentes com permissões próprias nem materiais do jogo.

| Componente / origem | Utilização / licença |
| --- | --- |
| [ReXGlue](https://github.com/rexglue/rexglue-sdk), Tom Clay e colaboradores; código derivado de [Xenia](https://github.com/xenia-project/xenia), Ben Vanik e colaboradores | SDK/codegen e camada de compatibilidade; BSD-3-Clause. Aviso em `LICENSES/ReXGlue-Xenia-BSD-3-Clause.txt`. |
| [rexglue-sdk-nx](https://github.com/nx-mod/rexglue-sdk-nx/tree/678f3ff20ef4229b2653410da7e8328973b2f081) | Referência do backend deko3d e adaptações Switch; conservar avisos específicos e licenças de origem. |
| [dantes-inferno-nx](https://github.com/VasilkovND/dantes-inferno-nx/tree/fad1e7e0202c98425a6dc6d267d22f06b53f47f2) | Adaptação de GPU/ring; GPL-3.0. Biblioteca de shaders conserva o MIT de hedge-dev e colaboradores em `LICENSES/Shader-Library-MIT.txt`. |
| [mw3-nx](https://github.com/BanhMi93P/mw3-nx/tree/613479a32187fb7eca639597ce890a847a107330), banjo-nx e colaboradores | `geometry_pmull.inc`, adaptação do fingerprint de memória; GPL-3.0-or-later, com comentário de origem preservado. |
| [UFC3MONS](https://github.com/monscriser/UFC3MONS), monscriser e colaboradores | Projeto PC consultado como referência; os componentes próprios têm licença MIT e o SDK modificado conserva BSD. Este export não copia sua árvore inteira. |
| [AMD FidelityFX FSR](https://github.com/GPUOpen-Effects/FidelityFX-FSR/tree/a21ffb8f6c13233ba336352bdff293894c706575), Advanced Micro Devices | FSR 1 EASU/RCAS; MIT. Fontes e licença incluídos em `external/fidelityfx-fsr/`. |
| [SwitchWakerHD](https://github.com/centollOS/SwitchWakerHD/tree/2d147aaaa27b1ad0f9b390eff515609af9fe24a3/runtime/third_party/uam), devkitPro UAM, Mesa/nouveau e autores dos arquivos | Compilador usado como dependência externa; manter avisos individuais. Texto de Mesa em `LICENSES/Mesa-LICENSE.html`; fontes completos do compilador não são revendorizados neste snapshot. |
| [SPIRV-Cross](https://github.com/KhronosGroup/SPIRV-Cross/tree/f11ba9f0b21ba8fc15153d50a2a1ae31ab1cf8f7) | Conversão de shaders; licença Apache-2.0 incluída. Dependência não revendorizada integralmente. |
| [libnx](https://github.com/switchbrew/libnx), [deko3d](https://github.com/devkitPro/deko3d), SDL2, FFmpeg, fmt, disruptorplus, newlib e GCC | Dependências de compilação/runtime; cada componente conserva sua licença. Textos disponíveis em `LICENSES/`; não há bibliotecas binárias neste export. |

Para informações sobre o forwarder, os scripts apontam para as ferramentas
abertas de `nebadasSwifty/masseffect-nx`, revisão
`650e14ef109fb0d39bd68ba8d7af61fe459265b8`. Elas devem ser obtidas com seus
próprios avisos; não há atalho NSP nem chaves incluídos aqui.

UFC Undisputed 3, seu executável, código recompilado a partir dele, shaders,
áudio, texturas, modelos, marcas e demais materiais não recebem licença deste
projeto. Não são distribuídos neste snapshot. As referências por endereço,
nome e hash servem à compatibilidade com a cópia local analisada.

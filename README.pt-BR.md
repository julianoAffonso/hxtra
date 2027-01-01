<p align="center"><a href="README.md"><b>Read in English</b></a> &nbsp;|&nbsp; <b>Português</b></p>

<p align="center"><img src="fork/banner-pt.svg" alt="HXtra + HXpad. Mais efeitos no mesmo preset." width="100%"></p>

<p align="center">
<a href="https://julianoaffonso.github.io/hxtra/?lang=pt"><img src="https://img.shields.io/badge/Monte-no_navegador-D0BCFF?style=for-the-badge&labelColor=1B1530" alt="Monte no navegador"></a>
<a href="https://github.com/julianoAffonso/hxpad/releases/latest"><img src="https://img.shields.io/badge/Baixar-HXpad-1FC16B?style=for-the-badge&labelColor=1B1530" alt="Baixar o HXpad"></a>
<a href="https://github.com/wisemandenny/hxtra"><img src="https://img.shields.io/badge/Projeto-original-2F7BF5?style=for-the-badge&labelColor=1B1530" alt="Projeto original"></a>
</p>

**[Versão 1.7](https://github.com/julianoAffonso/hxtra/releases/tag/hxpad-1.7)**, sobre o firmware 3.80.0 da HX Stomp.

## Novidades da 1.7

A conta do DSP, corrigida pelo que a HXtra + HXpad 1.6 marcou numa HX Stomp. Vale para os Custos reais, e pesa num preset muito
cheio, que podia passar um pouco do limite.

- **O preset vazio conta 20% do DSP** em vez de 18%: marcou 19%, e 20% com o número de I/O ligado. Sobra 2% a menos para blocos.
- **O Bassist conta 8%** em vez de 6,9%: é o que marcou com o botão Tone girando (cerca de 7% com os botões parados).
- **Os presets já salvos abrem como antes, com todos os blocos.** O que agora conta acima do limite não recebe bloco novo nem mais
  pesado até haver espaço; mover um bloco, trocá-lo por um mais leve e salvar funcionam como antes.
- Sem os Custos reais nada muda.

A 1.7 montada para o autor, com três snapshots, rodou na HX Stomp dele, na memória: os 126 presets abriram com todos os blocos,
e 12 partidas do zero deram certo. As outras combinações foram montadas e conferidas só no computador.

## Novidades da 1.6

Defeitos corrigidos:

- **Gate do FX Loop:** um valor de Decay fora da faixa do botão não deixa mais o gate preso até religar o aparelho.
- **Número de I/O:** uma amostra estragada (que não é número, ou infinita) não o impede mais de voltar a medir.
- **Seis snapshots:** o nome ou a cor enviados por um app ficam no snapshot pedido, mesmo que o banco mude naquele instante.
- **Número da carga:** acima de 100% ele diz 100, e não a última carga que tinha medido.
- **Bassist:** valores de botão fora da faixa ficam no limite dela. Ele agora declara 6,9% do DSP, como lido no aparelho, em vez de 5,9%: sobra 1% a menos ao lado dele.
- **`tools/hx_ctl.py`:** o "verified" agora confere o preset inteiro, e uma resposta atrasada não é mais tomada pela seguinte.

## Novidades da 1.5

- **O Bassist completo cabe junto com qualquer um dos dois NAMs.** Com o NAM original do HXtra, a 1.4 deixava de fora a parte que traz para cima quem toca fraco.
- **O Bassist ocupa menos espaço no firmware**, cerca de 5.700 palavras em vez de 6.100, e sobra lugar para o que vier. O som e o uso de DSP são os mesmos: na
  HX Stomp do autor, as cinco vozes ficaram a até 1 dB do volume da 1.4 em 95% do tempo, e, com um Bassist sozinho, o medidor de carga continua marcando cerca de 26%, dos quais uns 19% são do preset vazio.
- A montagem da 1.5 com tudo marcado rodou na HX Stomp do autor, da memória: 12 partidas a frio, pondo e tirando o NAM e o Bassist no primeiro
  minuto, e cada preset selecionado uma vez ao longo das doze, sem nenhum erro. Depois foi instalada pelo HXpad, com o cabo num tablet, e os
  presets, IRs e ajustes ficaram iguais antes e depois.

## Novidades da 1.4

- **O USB do aparelho quase nunca para de responder** quando duas coisas chegam ao mesmo tempo. Numa HX Stomp, rodando da memória: 3 pedidos de
  controle em cerca de 736.000 ficaram sem resposta, cada um por meio segundo, contra 48 em 4.487 antes. einkahumor achou a falha e consertou
  primeiro.
- **Um Bassist novo.** Nas quatro vozes de cordas, a nota nova vem no seu traste e fica parada, e o bloco aprende a afinação da sua guitarra.
  No Precision e no Jazz, os agudos somem como os de uma corda. Quem toca fraco é trazido para cima, a batida fraca não é mais tomada por ruído,
  o zumbido da rede elétrica não vira nota, e notas acima da faixa do Bassist ficam em silêncio em vez de saírem erradas. As cinco vozes têm
  ajustes de timbre novos e o mesmo volume. O autor ouviu numa HX Stomp. Medido nela, a 1.3 contra a 1.4 com os mesmos trechos:
  - Tocando 18 dB mais fraco, o baixo caía de 16 a 23 dB antes e cai de 2 a 5 dB agora.
  - Afinação entre semitons, num trecho, com o nosso próprio medidor de altura (número aproximado): Precision 7,2% antes e 3,2% agora, Jazz 7,3
    e 2,2, Hofner 6,1 e 2,1, Acoustic 6,6 e 2,8, Moog 7,2 e 6,9.
  - Com zumbido ou chiado a −60 dB, fica em silêncio cerca de 1 s depois da última batida.
- **As luzes dos footswitches ficam certas**, com a correção de kazt81, ligada por padrão.
- Depois de ligar, o primeiro preset com o Bassist leva cerca de 0,4 s para começar a soar (na 1.3, cerca de 0,34 s), contados num simulador.
- A montagem da 1.4 com tudo marcado rodou na HX Stomp do autor, da memória: 12 partidas a frio com todos os presets selecionados no primeiro
  minuto, e cerca de 180.000 pedidos de estado, sem nenhum erro. Agora está instalada nela, e os presets, IRs e ajustes continuaram iguais.
- Para quem usa scripts: o `build.py` avisa quando o Distortion Mix é montado sem os custos reais, e o `hx_ctl` e o `hx_devtest` têm pequenas
  correções.

## Mais efeitos no mesmo preset

O HXtra é um firmware feito pela comunidade para a Line 6 HX Stomp: ele acrescenta recursos que o aparelho não traz de fábrica. Esta é a versão
feita para andar com o **[HXpad](https://github.com/julianoAffonso/hxpad)**, o editor gratuito para celular e tablet Android e para computador.

O que ela acrescenta ao HXtra:

- **Mais espaço para efeitos.** Muitas vezes o aparelho diz que não cabe mais nada, e ainda cabe. Aqui o limite conta o que cada bloco
  gasta de verdade, medido, e mais presets comportam o que você quer pôr neles.
- **Você vê quanto já usou.** Um número na tela mostra o quanto o processador está trabalhando naquele momento.
- **Tudo pelo app.** Os ajustes do próprio HXtra, que só dava para mudar no aparelho, também mudam no HXpad.
- **Som de baixo com a guitarra.** O bloco **Bassist** transforma o que você toca em um baixo, uma oitava abaixo: serve para gravar ou
  ensaiar uma linha de baixo sem ter um baixo.

Você monta o firmware [no navegador](https://julianoaffonso.github.io/hxtra/?lang=pt), em poucos minutos, a partir do arquivo oficial da Line 6. O
arquivo não sai do seu aparelho. Para voltar ao firmware da Line 6, basta instalar esse mesmo arquivo.

O HXtra foi criado por [wisemandenny](https://github.com/wisemandenny/hxtra) e colaboradores; esta versão é de Juliano Affonso.
**Não conhece o HXtra? Veja o [projeto original](https://github.com/wisemandenny/hxtra)**, com as demonstrações e a lista completa dos recursos. O HXpad
funciona com ele, com esta versão e com o firmware da própria Line 6. No Windows e no Linux, o HXpad ainda não foi testado com um aparelho.

> [!WARNING]
> Instalar firmware sempre tem risco, e o aparelho pode parar de funcionar. Esta versão foi testada em uma única HX Stomp, a do
> autor. Ela não serve para a HX Stomp XL. Faça um backup antes. **O uso é por sua conta e risco.**
>
> Este projeto não é afiliado, endossado nem mantido pela Line 6 ou pela Yamaha Guitar Group.

## Só nesta versão

O HXtra não tem estes hoje. Onde há um pull request aberto, ele pode vir a ter.

### Custos reais: o limite de DSP conta o que o bloco usa de verdade

A HX Stomp recusa um bloco por um número que cada modelo declara, e muitos declaram mais do que usam. Aqui o limite conta o que
foi medido em dois aparelhos de verdade, o do autor e o de [kazt81](https://github.com/kazt81), que também cedeu as medições com os botões nos extremos. Dos 823 modelos da tabela, 389
gastam menos do que declaram, então cabem mais deles num preset. Outros 343 gastam mais e são contados como são, o que evita falhas no som. Um preset que o
firmware da Line 6 abre continua abrindo aqui.

*Em conversa no HXtra: [#464](https://github.com/wisemandenny/hxtra/issues/464).*

### Carga real do DSP na tela

O número no canto da tela mostra a carga em que o DSP está agora, em porcentagem, em vez de uma soma de valores declarados.

*Oferecido ao HXtra, esperando resposta: [#508](https://github.com/wisemandenny/hxtra/pull/508).*

### Bassist: som de baixo com a guitarra

Como ele foi feito, com todas as gravações usadas para medir: [`fork/bassist-study`](fork/bassist-study/README.pt-BR.md).

Um bloco novo, em Pitch/Synth. Você toca a guitarra e ele toca uma voz de baixo uma oitava abaixo, uma nota por vez: ele segue notas soltas e,
num acorde, quase sempre a tônica. Batida rápida pode fazê-lo perder notas.

- **Voice** escolhe entre cinco timbres: Precision, Jazz, Hofner, Acoustic e Moog.
- Ele toca até mais ou menos a 3ª casa da corda sol. Acima disso, fica em silêncio.
- **Tone**, **Body** e **Range** moldam o som, e **Level** acerta o volume.
- Ele usa cerca de 7% do DSP, então sobra espaço para um amplificador e efeitos ao lado.
- **Quem toca fraco** sai quase no mesmo volume de quem toca forte.
- **Guitarra que zumbe ou chia muito:** o chiado pode fazer surgir uma nota quando se toca muito fraco. Ligue o gate do bloco **Input** e suba o
  limiar (threshold) até o ruído parar.

*Oferecido ao HXtra, esperando resposta: [#493](https://github.com/wisemandenny/hxtra/issues/493).*

### Luzes dos footswitches sempre certas

Depois de trocar de preset, o aparelho pode perder a cor da luz de um footswitch, que fica errada até mudar de novo. Aqui a cor é enviada outra
vez. A falha foi achada e corrigida por [kazt81](https://github.com/kazt81). No aparelho do autor, com perdas forçadas e contadas por uma versão
de teste, 5 de 34 conferências deixaram uma luz errada sem a correção, e 0 de 30 com ela. Com a própria 1.4, o autor apertou FS1 a FS3, trocou
de preset e olhou as luzes: tudo certo.

*Em conversa no HXtra: [#514](https://github.com/wisemandenny/hxtra/pull/514).*

### Ajustes do HXtra mudados pelo app

O HXtra acrescenta ajustes próprios às Global Settings, que só dá para mudar no aparelho. Aqui um editor pode mudá-los pelo USB, e também ler a
carga real do DSP e os níveis de entrada e saída. É o que faz essas páginas do HXpad funcionarem.

*Em análise no HXtra: [#500](https://github.com/wisemandenny/hxtra/pull/500).*

### Cores nos snapshots 4 a 6

Com seis snapshots ligados, um editor pode ler e escolher a cor do LED dos três últimos também.

*Em análise no HXtra: [#499](https://github.com/wisemandenny/hxtra/pull/499).*

### Linhas em série e em paralelo pelo app

Com More Blocks, o HXtra recusa um preset inteiro gravado por um editor quando há dois blocos na mesma coluna. Aqui ele aceita os que trazem a segunda
linha, e assim o HXpad alterna as linhas entre paralelo e série.

*Em análise no HXtra: [#505](https://github.com/wisemandenny/hxtra/pull/505).*

### Um NAM mais leve

O NAM A2 Lite é do HXtra. Aqui ele usa um pouco menos de DSP, com o mesmo som.

*Em análise no HXtra: [#501](https://github.com/wisemandenny/hxtra/pull/501).*

### Gravar um IR não reinicia mais o aparelho

Um IR gravado no primeiro minuto depois de ligar podia parar o aparelho, porque outra mensagem para o processador de áudio caía no
meio dos dados do IR. O firmware da Line 6 tem o mesmo código, sem o reinício que traz o aparelho de volta. Agora cada mensagem sai
inteira. Sem a correção, cerca de uma partida em cada três falhava nesse teste no aparelho do autor; com ela, nenhuma de 14.

*Em análise no HXtra: [#531](https://github.com/wisemandenny/hxtra/pull/531).*

### Uma correção nos gates

Depois de muitos presets com o gate do FX Loop ou o Input Sidechain do Noise Gate, um lado de um bloco estéreo podia ficar sem os
próprios ajustes. Isso foi visto no simulador, nunca num aparelho.

*Em análise no HXtra: [#507](https://github.com/wisemandenny/hxtra/pull/507).*

## Já aceito pelo HXtra

Estes já estão no ramo de desenvolvimento do HXtra, mas ainda não numa versão lançada por ele. Aqui você já os tem.

- **Overload Guard:** menos falhas no som quando um preset passa um pouco de 100% de DSP ([#487](https://github.com/wisemandenny/hxtra/pull/487)).
- **Menos travamentos que exigem desligar da tomada,** trabalho de [kazt81](https://github.com/kazt81): escolher um preset por USB logo
  depois de ligar não trava mais o aparelho ([#510](https://github.com/wisemandenny/hxtra/pull/510)), e a maioria das falhas agora o
  reinicia ([#511](https://github.com/wisemandenny/hxtra/pull/511)). E, sem espaço para mais um aviso pelo USB, o aparelho guarda o
  evento para depois em vez de falhar: correção do autor do HXtra, que ainda não entrou no ramo de desenvolvimento
  ([#530](https://github.com/wisemandenny/hxtra/pull/530)).
- **Edit Keep:** os botões a mais mantêm os valores quando um editor grava um preset inteiro ([#450](https://github.com/wisemandenny/hxtra/pull/450),
  [#506](https://github.com/wisemandenny/hxtra/pull/506)).
- **Gate do FX Loop e Input Sidechain:** o custo de DSP e os botões deles, medidos num aparelho ([#448](https://github.com/wisemandenny/hxtra/pull/448)).

### Não quer algum deles? Escolha o do HXtra

[A página](https://julianoaffonso.github.io/hxtra/?lang=pt) deixa montar sem o Bassist, sem a correção das luzes, os custos reais, a carga real do DSP, os ajustes pelo USB e o
Overload Guard, que é do HXtra, com o refinamento feito aqui. No NAM A2 Lite você escolhe o desta versão, **o original do HXtra** ou nenhum; o Bassist cabe com qualquer um dos dois. As
correções menores, as cores e as linhas pelo app ficam em todas as montagens. Para o HXtra completo e sem mudanças, use [a página dele](https://wisemandenny.github.io/hxtra/web/).

O conjunto completo é o que está no aparelho do autor, e o mesmo conjunto com o NAM original do HXtra rodou nele pela memória antes da última economia de espaço da 1.5, sem ser instalado; as outras combinações foram montadas e conferidas só no computador.

## Por que esta versão existe

O HXpad precisava de coisas do firmware que nenhum editor tinha pedido antes, e algumas ideias, como o Bassist, precisavam de um lugar para
serem testadas de verdade. Este é o lugar. A intenção não é competir com o HXtra.

O que pode servir a todos vai para o original como pull request. Quatro deles já fazem parte do HXtra, e sete estão abertos. O
Bassist foi oferecido na [#493](https://github.com/wisemandenny/hxtra/issues/493), e os custos reais estão em conversa na
[#464](https://github.com/wisemandenny/hxtra/issues/464).

**Se um dia o HXtra tiver tudo isso, este repositório deixa de ser necessário e será encerrado.** Seria o melhor final para ele.

## Com o HXpad

<table>
<tr><td width="50%"><img src="https://raw.githubusercontent.com/julianoAffonso/hxpad/main/docs/ajuda/img/phone_bassist.jpg" alt="O bloco Bassist no HXpad"><br><b>Os cinco botões do Bassist</b></td>
<td width="50%"><img src="https://raw.githubusercontent.com/julianoAffonso/hxpad/main/docs/ajuda/img/phone_more_blocks.jpg" alt="More Blocks no HXpad"><br><b>More Blocks, até 16 por preset</b></td></tr>
</table>

O firmware conta ao HXpad com o que foi montado, e o app mostra só o que existe.

**[Baixar o HXpad](https://github.com/julianoAffonso/hxpad/releases/latest)** · [Ajuda](https://hxpad.app.br/ajuda/) · [hxpad.app.br](https://hxpad.app.br)

## Como ter o seu

**[Monte no navegador](https://julianoaffonso.github.io/hxtra/?lang=pt).** Escolha o arquivo oficial da HX Stomp 3.80.0, espere um ou dois minutos e salve o resultado. Seu arquivo não sai do seu aparelho.

Não há firmware pronto para baixar, nem haverá: ele teria dentro o firmware da Line 6, que só ela pode distribuir. Por
favor, não compartilhe o arquivo que você montar, aqui nem em outro lugar.

Depois instale pelo HXpad ou pelo Line 6 Updater. Pelo HXpad isso já foi feito pela rede, uma vez por cabo num Mac e uma vez com o cabo
num tablet Android, que foi como esta versão entrou; num celular, ainda não. Para voltar, instale o arquivo oficial do mesmo jeito.

> [!IMPORTANT]
> **Antes de voltar para o firmware da Line 6**, saiba o que ele faz com os presets feitos aqui:
>
> - Um preset feito com os custos reais, cujos blocos declaram mais de 7500, o limite do firmware oficial, **abre vazio** nele.
> - Com seis snapshots, o firmware oficial abre os snapshots 1 a 3 e **apaga os de 4 a 6 se salvar** o preset.

### Montar no computador

Com Python 3 e clang (macOS: `xcode-select --install`):

```bash
git clone https://github.com/julianoAffonso/hxtra && cd hxtra
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python fork/run_build.py HX_Stomp_v3.80.0.hxf my-hxtra.hxf
```

Isso monta o mesmo arquivo que a página. Acrescente `--six` para ter seis snapshots, `--nam hxtra` para o NAM do próprio HXtra, ou `--without bassist level costs` para deixar partes de fora; `--help` lista todas.

## Neste repositório

- `main` é esta versão, por cima do projeto original. As [versões](https://github.com/julianoAffonso/hxtra/releases) trazem só o código.
- Os outros ramos são os pull requests abertos.
- [Como o firmware funciona](docs/research/README.md), [como contribuir](CONTRIBUTING.md) e [testes no aparelho](QA.md) vêm do projeto original, em inglês.

## Créditos e licença

Esta versão se apoia no trabalho de outras pessoas. Obrigado a todas elas.

- **As gravações que serviram para ajustar os timbres do Bassist** (nenhum timbre é uma amostra, e não há áudio neste repositório): um Fender
  Precision Bass antigo gravado por **tim.kahn**, pacotes [2774](https://freesound.org/people/tim.kahn/packs/2774/) e
  [9130](https://freesound.org/people/tim.kahn/packs/9130/) do freesound.org, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); o
  Growlybass, o Meatbass e o Swagbass da **[Karoryfer](https://github.com/sfzinstruments)** (CC0); as
  **[amostras de instrumentos da University of Iowa](https://theremin.music.uiowa.edu/MIS.html)**, livres para qualquer uso; e gravações de
  Minimoog de **Garzul** (sons 213656, 213655 e 213900 do freesound.org, CC0). A busca das notas foi medida no
  **[GuitarSet](https://zenodo.org/records/3371780)**, de Xi, Bittner, Pauwels, Ye e Bello (CC BY 4.0).

- **[Denny Wiseman (wisemandenny)](https://github.com/wisemandenny)**, que faz o [HXtra](https://github.com/wisemandenny/hxtra). A maior parte do que está aqui é trabalho desse projeto.
- **[Derek Bui (nocaseguy)](https://github.com/nocaseguy)**, pelo [hx-stomp-nam-lite](https://github.com/nocaseguy/hx-stomp-nam-lite), em que o HXtra se baseia: o bloco NAM A2 Lite, o montador e o
  simulador, o carregador da RAM e a página que monta o firmware.
- **[Kazuki Terada (kazt81)](https://github.com/kazt81)**, pelos recursos e correções levados ao HXtra, entre eles a correção das luzes dos footswitches, e pelos testes e medições num aparelho de verdade em que esta versão se apoia.
- **[einkahumor](https://github.com/einkahumor)**, por achar por que o USB do aparelho parava de responder e como consertar.
- **Quem mais contribuiu com o HXtra:** [Shawn Cothran](https://github.com/shawncothran), [muetze](https://github.com/muetze-online), [NorthernAudio](https://github.com/NorthernAudio), [rockycpa](https://github.com/rockycpa), [Jerry Chuang](https://github.com/jerry20091103),
  [Victor Louvisse Lamanna](https://github.com/victorlouvisse), [Suddl3](https://github.com/Suddl3), [Sthub](https://github.com/sthubb) e [Alo81](https://github.com/Alo81).
- **[scottlynn73](https://github.com/scottlynn73)**, pelo [HX Effects NAM Lite](https://github.com/scottlynn73/hx-effects-nam-lite), em que o suporte ao HX Effects se baseia.
- **[Neural Amp Modeler](https://github.com/sdatkinson/neural-amp-modeler)**, de Steven Atkinson, e **[TONE3000](https://www.tone3000.com)**, a equipe e os músicos que compartilham suas capturas lá.
- **[ghidra-sharc](https://github.com/roblg/ghidra-sharc)**, de onde vêm as tabelas de instruções SHARC do montador, e **[HelixHelp](https://helixhelp.com/)**, de Jason Shimmy, pelo
  equipamento real de cada modelo.

Licença [GPL-3.0](LICENSE); o material de terceiros está no [NOTICE](NOTICE). Line 6, Helix, HX Stomp e HX Edit são marcas da
Yamaha Guitar Group, Inc. Os nomes das vozes do Bassist descrevem o som que inspirou cada uma; os donos deles não participam deste projeto.

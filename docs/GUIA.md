# L2Axis Control — guia passo a passo

Este guia é para quem **não é programador**. Vai do download até o uso de cada página.
English version: [GUIDE.md](GUIDE.md) · Versión en español: [GUIA-ES.md](GUIA-ES.md).

**Conteúdo**

1. [Antes de começar](#1-antes-de-começar)
2. [Download](#2-download)
3. [Instalação](#3-instalação)
4. [Primeira vez](#4-primeira-vez)
5. [Clientes: suas janelas do jogo](#5-clientes-suas-janelas-do-jogo)
6. [Login automático](#6-login-automático)
7. [Avisos](#7-avisos)
8. [Eventos](#8-eventos)
9. [As outras páginas](#9-as-outras-páginas)
10. [Atualizar para uma versão nova](#10-atualizar-para-uma-versão-nova)
11. [Problemas e respostas](#11-problemas-e-respostas)
12. [Desinstalar](#12-desinstalar)

> As imagens estão em inglês; no painel, escolha **PT-BR** em Opções → Painel.

---

## 1. Antes de começar

- Um PC com **Windows 10 ou 11**.
- O **jogo do L2Axis** já instalado (a pasta que tem a pasta `system` com o `l2.exe` dentro).
- Uns 5 minutos.

**É seguro?** O painel tem código aberto: cada linha está nesta página e qualquer um pode ler. Ele não lê a memória do
jogo, não mexe no tráfego de rede e não joga por você. Se tiver dúvida, pode entregar os arquivos para uma IA (Claude,
ChatGPT…) e pedir para ela verificar, ou esperar a opinião da equipe do servidor no fórum.

## 2. Download

1. Na página do projeto no GitHub, clique no botão verde **Code** e depois em **Download ZIP**.
2. Abra a pasta **Downloads**, clique com o botão direito no ZIP e escolha **Extrair tudo…**.
3. Mova a pasta extraída (`L2AxisControl-main`) **para dentro da pasta do jogo L2Axis**, ao lado da pasta `system`:

```
L2Axis\
├─ system\                 ← o jogo (o l2.exe fica aqui)
└─ L2AxisControl-main\     ← o painel
```

O nome da pasta não importa, só o lugar: ela tem que ficar ao lado da `system`.

## 3. Instalação

1. Abra a pasta `L2AxisControl-main` e dê dois cliques em **`install.bat`**.
2. Se o Windows mostrar **"O Windows protegeu o computador"**, clique em **Mais informações → Executar assim mesmo**.
   Isso acontece com qualquer arquivo baixado da internet. O `install.bat` e o `install.ps1` são texto puro: dá para
   abrir no Bloco de Notas e ler antes.
3. Abre uma janela preta que confere tudo:
   - **Python** — a linguagem em que o painel foi escrito. Se faltar, ela pergunta
     *"Install Python 3.12 now with winget? (y/n)"*: digite **y** e aperte Enter.
   - **pywebview** — a única peça extra que o painel usa. É instalada sozinha.
   - **Pasta** — confere se o painel está ao lado do jogo. Se aparecer `system\l2.exe was not found`, volte ao passo 2.3.
   - **Atalhos** — cria o **L2Axis Control** na Área de Trabalho e no Menu Iniciar.
4. Quando terminar, aperte qualquer tecla para fechar a janela.

## 4. Primeira vez

1. Dê dois cliques em **L2Axis Control** na Área de Trabalho.
2. O Windows pergunta *"Deseja permitir que este aplicativo faça alterações no seu dispositivo?"* — clique em **Sim**.
   O jogo roda como administrador, então o painel precisa do mesmo para abrir clients e digitar o login automático.
   Essa pergunta aparece toda vez que você abre o painel.
3. O painel abre por cima das outras janelas. Na primeira vez, e depois de uma atualização do jogo,
   ele lê os arquivos do seu jogo para montar as listas de itens e receitas: enquanto isso aparecem o contorno do painel e uma porcentagem.

Básico da janela:

- **Mover:** arraste pela barra de título.
- **Tamanho:** arraste a borda direita, a de baixo ou o canto inferior direito.
- **▲ (compacto):** mostra só ping, perda e clientes, e uma linha por client aberto com o HP e o MP dele; clique numa
  linha para trazer aquele client para a frente. Clique no ▲ de novo para expandir.
- **_ e ✕:** minimizar e fechar.
- **Menu lateral:** as páginas ficam na coluna da esquerda (Clientes, Rede, Bosses, Craft, Drops, Votos, Eventos,
  Timers, Opções). Numa janela baixa ficam só os ícones; o nome aparece ao passar o mouse.
- **Idioma:** Opções → Painel → PT-BR / EN / DE / ES.

## 5. Clientes: suas janelas do jogo

![Página Clientes](img/clients.png)

Cada **linha** é uma conta sua. Clique no nome para renomear (o nome aparece também no título da janela do jogo, o
que ajuda quando há várias abertas). **+ Nova conta** adiciona uma linha (até 10); o **✕** que aparece com o mouse numa conta parada remove.
Ao lado de **Abrir todos**, os dois ícones minimizam e fecham todos os jogos.

Para mudar a **ordem das contas**, arraste a conta pela alça de pontinhos que aparece no começo da linha com o mouse nela (ou, com o nome
selecionado, **Alt+↑** / **Alt+↓**). A conta leva junto o login salvo, a posição salva da janela e o jogo aberto.
Uma linha dourada mostra onde ela vai ficar; perto do topo ou do fim a lista rola sozinha (a roda do mouse também
funciona) e **Esc** cancela.

**Grupos:** em **+ Grupo** você dá um nome a um conjunto de contas (por exemplo *Farm* ou *PvP*). O botão do grupo
abre essas contas juntas, cada uma com o seu login automático, e quando todas tiverem janela as posições salvas voltam
sozinhas. O lápis ao lado edita ou apaga o grupo.

Botões de cada linha:

| Botão | O que faz |
|---|---|
| **▶ Abrir** | Abre um client do jogo para esta conta. |
| **Trazer** | Traz aquela janela do jogo para a frente. |
| 🔑 (chave) | Digita agora o login e a senha salvos (na tela de login). |
| **_** | Minimiza aquela janela do jogo. |
| ⏻ (desligar) | Fecha aquele client (pergunta antes). |
| 👤 (conta) | Configurar a conta: login, senha e opções do login automático. |

A linha embaixo do nome mostra o estado, por exemplo `no jogo · Aden · online 1h12m`, e ao lado as barras de HP e MP:

- **no jogo / região / online** — lido do arquivo de log do próprio jogo, que só existe para os dois primeiros
  clients abertos. Do terceiro em diante o painel sabe que o personagem está no jogo pela janela de status (a das
  barras): com ela visível e a janela do jogo não minimizada aparece `no jogo` e as barras, sem região nem tempo
  online; sem conseguir ler, aparece só `conectado`.
- **HP / MP** — lido das barras da janela do jogo. Só com a janela **não minimizada** (pode estar atrás de outras
  janelas ou em outro monitor).
- **⚠ DESCONECTADO** (vermelho) — o client perdeu a conexão com o servidor.

### Monitores

O **mapa de monitores** mostra seus monitores na posição real (★ = monitor principal), com as contas que estão em cada um.

- **Clique num monitor** para organizar lado a lado todas as janelas do jogo nele.
- **Arraste uma conta** (a linha dela, ou o nome dela no mapa) **até um monitor** para levar aquela janela para lá.
- **Organizar:** botões prontos com cada jeito de dividir os clients abertos entre os monitores (uma por monitor,
  duas lado a lado num monitor, duas num e uma no outro...). Cada botão é um desenho dos seus monitores com as
  janelas; passe o mouse para ver qual conta vai para qual monitor. A lista muda sozinha quando você abre ou fecha um
  client, e o arranjo atual fica aceso. Aparece com 2 monitores ou mais.
- Os botões à direita: espalhar as janelas por **todos** os monitores, **salvar** a posição atual, **restaurar** a
  posição salva.
- **Solte um client sobre outro** no mapa (arrastando pelo nome) para as duas janelas trocarem de lugar.

O servidor aceita até **5 clients por PC (HWID)**; o painel avisa antes de abrir mais.

## 6. Login automático

O painel pode digitar o seu login quando um client abre, e até te levar para dentro do jogo.

1. Na linha da conta, clique em 👤 (conta).
2. Digite o **login** e a **senha** (exatamente como você usa no jogo — o L2Axis cria uma conta nova se o login não
   existir, então confira a digitação).
3. Marque **Logar automaticamente ao abrir pelo painel**.
4. Opcional: marque **Depois do login, entrar no jogo com o último personagem usado**.
5. Clique em **Salvar**.

A partir daí, o **▶ Abrir** daquela conta:

1. espera o botão **Log In** aparecer e digita login e senha;
2. espera a lista de servidores e confirma o servidor;
3. para na seleção de personagem — ou, se você marcou, entra com o último personagem usado.

Uma janelinha no canto inferior direito mostra cada etapa de cada conta (amarelo = andando, verde = pronto,
vermelho = falhou, com o motivo). Ela nunca tira o teclado do jogo, então dá para mexer em outras coisas enquanto isso.
Também dá para mover a janela do jogo: a digitação espera enquanto você segura a janela e continua quando você solta.
Em **Opções → Painel → Login automático** dá para escolher parar na lista de servidores.

**Sua senha** fica criptografada pelo Windows: só o seu usuário do Windows neste PC consegue abrir. Ela nunca mais
aparece no painel e nunca sai do seu PC.

## 7. Avisos

O painel apita e mostra um aviso (no topo do painel e na janelinha do canto) quando:

| Aviso | Quando |
|---|---|
| **caiu** | Um client perdeu a conexão com o servidor e continuou aberto. |
| **fechou sozinho** | Um client que estava no jogo fechou sem você fechar (travou ou caiu). |
| **morreu** | O HP do personagem chegou a 0. |
| **HP em …%** | HP abaixo de 30 %. |
| **MP em …%** | MP abaixo de 10 % (por exemplo, acabou a poção de mana no auto farm). |
| **inscrições abertas / começou** | Um evento do servidor abriu inscrição ou começou (lido no chat). |

Cada aviso aparece uma vez e só volta depois que tudo normalizar. Os avisos de HP/MP/morte precisam da janela do jogo
**não minimizada**. Dá para desligar os avisos de HP/MP e de eventos em **Opções → Painel → Avisos**.

![Janelinha de avisos](img/alerts.png)

Um aviso sobre um client (morreu, HP ou MP baixo, caiu, fechou) leva até ele: **clique no aviso**, no painel ou na
janelinha do canto, e aquele jogo vem para a frente. Depois do som tocam bipes curtos conforme a posição da conta na
lista (1 a 5), para saber qual é sem olhar; dá para desligar em Opções → Painel → Avisos.

## 8. Eventos

![Página Eventos](img/events.png)

A página **Eventos** lista os eventos do servidor, o mais próximo primeiro:

- o horário do próximo, **já no seu fuso** (o servidor usa GMT+3; o painel converte);
- **clique num evento** para ver como participar e as recompensas;
- verde = acontecendo agora ou com inscrição aberta.

**Status ao vivo:** enquanto um personagem seu estiver no jogo com a janela **não minimizada**, o painel lê os anúncios
do servidor no chat a cada poucos segundos (só os anúncios em ciano, nunca as mensagens dos jogadores). Com isso ele
atualiza os eventos sozinho — inscrições abertas, começou, terminou, cancelado ("not enough players") — e lista os
últimos anúncios embaixo.

Os eventos que dependem do restart do servidor (Lucky Pig, Spirits) mostram *aguardando anúncio* até o painel ver o
anúncio deles uma vez; depois disso ele calcula os próximos.

Cada evento tem um **sino**: deixe aceso só nos que você quer ser avisado (por exemplo Super Lucky Pig e Zombie
Apocalypse). Os de horário fixo também avisam antes de começar (quando a inscrição abre, ou 10 minutos antes), mesmo
sem ler o chat.

## 9. As outras páginas

| Página | Para que serve |
|---|---|
| ![Rede](img/network.png) | **Rede:** ping e perda de pacotes até o servidor, um gráfico de 2 minutos e o botão do Cloudflare WARP. Se o ping pular ou houver perda, teste o WARP ligado (ou desligado). |
| ![Bosses](img/bosses.png) | **Bosses:** contagem até o respawn. No jogo, abra **Alt+B → Bosses** para atualizar. A ★ marca favoritos (apita quando nascem). Na primeira vez, clique em **Instalar** ali (com o jogo fechado): troca 58 bytes do `interface.u` para o jogo gravar cada página do Alt+B onde o painel lê. **Remover** em Opções → Links volta o original. **🗺 Mapa:** veja abaixo. |
| ![Craft](img/craft.png) | **Craft:** escolha raça e classe no topo. **Receitas** lista os itens top; clique num para ver o passo a passo, os materiais e onde dropam. **Meu plano** mostra o melhor item de cada slot para a sua classe. Em **Comparar**, arma de mago é medida pelo M.Atk (com a velocidade de cast ao lado); as outras, pelo dano estimado. |
| ![Votos](img/votes.png) | **Votos:** clique em **Votar** num site para abrir e iniciar o timer de 12 h. **Abrir ★ disponíveis** abre os principais. Depois digite **.vote** no jogo. Vote com o WARP/VPN **desligado**: os sites conferem o seu IP. |
| ![Timers](img/timers.png) | **Timers:** digite um nome e um tempo (`1:30` = 1 h 30 min, ou só minutos) e clique em **Adicionar**, ou use um atalho pronto. Apita quando acaba. |
| ![Opções](img/options.png) | **Opções**, em quatro partes. **Painel:** idioma, sempre no topo, transparência, tamanho do texto, login automático e avisos. **Chat e avisos:** perfis prontos (Jogo original, PvP, Farm, Spoil) para as cores do chat, mensagens curtas e avisos no alto da tela com som (skill que entrou, resistida ou esquivada, shots acabando, buff removido, spoil ativado), com prévia e **Personalizar** para ajustar item por item; vale quando o jogo é aberto de novo. **Mobs e itens:** procure um item (ex.: Steel Mold) e marque; os monstros que dão ele no spoil ficam com o título em cima da cabeça (no L2Axis, o "Lv 85*" do servidor) na cor escolhida, e o nome do item ganha uma marca e a cor de item épico (aparece rosa/roxo). Esvaziar a lista e aplicar volta tudo como era. Em **No alvo**, "Ícones de Spoil e Drop no alvo" coloca no alvo dois ícones com o que o Alt+B do servidor diz do monstro: só linhas exatas que você já abriu no Alt+B (páginas de itens no Database), e o texto diz quantos itens ainda faltam conhecer. **Links:** links do L2Axis e atalhos para as pastas do jogo. **Sobre** mostra os créditos. Em **Personalizar**, *Skill usada → Na tela* mostra o nome de cada skill que você usa, pequeno e no lugar da tela que você escolher: quando aparecer FALHOU! no alto, dá para ver qual skill foi. Em **Painel → Janela** há uma **tecla para mostrar / esconder o painel** e uma transparência própria para quando o mouse não está em cima. |

### Mapa dos bosses

![Mapa dos bosses](img/bosses_map.png)

Na página **Bosses**, clique em **🗺 Mapa**, no botão 🗺 da barra de título, ou em **🗺 Ver no mapa** nos detalhes de um
boss. O mapa abre numa **janela lateral acoplada ao painel** (a janela cresce para o lado; o « fecha), com uma lista
rápida de bosses à esquerda (com busca própria) e o mapa à direita:

- cada boss é um ponto: **vermelho** = vivo, **amarelo** = nascendo logo / talvez nasceu, **cinza** = morto; os épicos têm um anel dourado;
- o **quadrado verde** é a região onde cada conta sua está (o jogo só informa a região, não o ponto exato);
- os nomes das regiões vêm do seu jogo; dê zoom para ver mais. O **◆** marca os **teleportes do Alt+B** do servidor
  (instâncias, necrópoles, andares da Tower of Insolence…);
- os bosses dentro da **Tower of Insolence** mostram o **andar** (ex.: Cherub Galaxia · 13º andar);
- **arraste** para mover, **roda do mouse** para zoom, ⤢ para ver o continente inteiro;
- **clique num boss** para ver o caminho mais rápido, desenhado no mapa (pontilhado = teleporte, linha cheia = corrida)
  e escrito embaixo: o **teleporte do Alt+B** mais próximo (ou Alt+B para uma cidade → Gatekeeper) → correr numa
  direção, com o tempo e quantos andares subir ou descer na Tower of Insolence;
- **Saindo de:** a cidade de onde você sai (automático = onde sua conta está). Desmarque *Usar o teleporte do Alt+B
  para as cidades* se preferir só Gatekeepers.

Na primeira vez o painel monta o mapa a partir dos arquivos do seu jogo (uns 30 segundos). As distâncias são em linha
reta: o caminho real pode ser um pouco maior.

### Drops

![Página Drops](img/drops.png)

A página **Drops** responde "onde consigo isto?" e "o que este mob dá?", com drop e spoil juntos:

- **Por item:** digite o item que você quer (ex.: *Steel*, *Asofe*, uma receita). Clique nele para ver **todos** os
  mobs que dão esse item, com nível, área, se é drop ou spoil, chance, quantidade e a **média por mob** (os melhores
  primeiro). Listas longas mostram os 40 primeiros e um botão **Mostrar todos**.
- **Por mob / área:** digite um mob ou uma área (ex.: *Hardin*) para ver tudo o que cada mob dali dá.
- **Drop + spoil / Drop / Spoil:** escolha o que entra na lista.
- **★ Desejos:** marque com ★ os itens que você quer; a visão Desejos mostra os mobs que dão mais deles juntos, na
  faixa de nível escolhida, e abre os melhores no mapa.
- **Categorias:** materiais, intermediários (materiais que também são craftados), peças de equipamento, receitas,
  enchant, equipamento, tinturas e outros, cada uma com a contagem; receitas, peças e equipamento também por **grau**
  (D … S84). Sem busca, a lista vem agrupada por categoria: clique num grupo para abrir.
- **Nível do mob min / max** deixa só os mobs que você consegue farmar; **ordene** por melhor média, nome ou nível.
- Por mob, cada linha mostra os ícones dos melhores itens dele.
- Na tabela de um item ou mob aberto, **clique no título de uma coluna** (Mob, Nv, Área, Chance, Qtd, Média) para
  ordenar por ela; outro clique inverte.
- Mobs de lugares cujo interior não está no mapa do mundo (Tower of Naia, Tully's Workshop, Pagan Temple, as
  catacumbas...) aparecem na **entrada** do lugar, e o caminho termina com "entre".
- **🗺** abre o mapa lateral com os pontos de spawn (◆ verde) de todos os mobs que dão aquele item, e o caminho mais
  rápido até o escolhido. Clique em outro ponto ou em outro mob à esquerda para trocar.
- Mob **sem área** (em cinza, no fim da lista) é de instância, quest ou evento: o painel não tem para onde apontar.

As chances vêm do High Five oficial e são corrigidas pelo que você olha no próprio servidor:

- No jogo, **Alt+B > Database** mostra as listas reais do L2Axis (busca por item ou por mob). Com o painel aberto,
  **cada página que você abrir ali fica guardada** no painel, sem nenhum clique a mais. O painel nunca abre página
  nem faz busca sozinho: os dados crescem com o que você consulta enquanto joga.
- O que veio do servidor tem **✓** e substitui a chance do High Five daquele mob. *Só no L2Axis* aparece apenas em
  mobs que o High Five não tem (sem 🗺, porque o painel não sabe onde nascem).
- As listas do Database têm várias páginas. Enquanto faltar alguma, o item avisa *parte da lista do servidor*; quando
  todas forem vistas (ou baterem com o total da busca por item), a lista do servidor substitui a do High Five.
- Por mob, o card do Database também mostra se o mob é **agressivo**, HP e defesas.
- No rodapé da página ficam quantos itens já foram conferidos e as **mudanças** que o painel viu (chance que mudou,
  mob que entrou ou saiu de uma lista).
- **Craft > Fontes** mostra o drop e o spoil do servidor antes dos dados do High Five.

No L2Axis drop, spoil e adena são x8.

## 10. Atualizar para uma versão nova

1. Feche o painel (✕).
2. Baixe o ZIP novo (passo 2) e extraia.
3. Copie os arquivos novos **por cima** da pasta atual do painel e aceite substituir.
   O seu **`data.json`** (configurações, contas, timers) não vem no ZIP, então ele é mantido.
4. Se a versão nova pedir, rode o `install.bat` de novo. Depois abra o painel normalmente.

## 11. Problemas e respostas

**O painel não abre.**
Abra pelo **atalho da Área de Trabalho** e responda **Sim** à pergunta de administrador. Se nada aparecer, veja o
`errors.log` na pasta do painel e poste as últimas linhas no tópico do fórum (ele não tem a sua senha).

**Ficaram dois painéis abertos / ele continua rodando depois de fechar.**
Feche os dois no ✕. Se algum ficar, encerre o `pythonw.exe` no Gerenciador de Tarefas e abra o atalho de novo.

**O login automático não digitou nada.**
- Confira se a conta tem login e senha salvos (⚙) e a caixa do login automático marcada.
- O client tem que ser aberto pelo **▶ Abrir** do painel.
- Não minimize a janela do jogo enquanto ele loga: o painel olha a janela para achar os botões.
  Atrás de outras janelas pode.
- A janelinha do canto diz onde parou.

**HP/MP não aparecem, ou não avisou a morte.**
A janela do jogo está minimizada (jogo minimizado não desenha nada). Deixe aberta, mesmo atrás de outras janelas ou em
outro monitor. Se você mudou a janela de status de lugar no jogo, o painel acha o lugar novo depois que você fechar
aquele client uma vez.

**Os eventos dizem "aguardando anúncio" / a lista de anúncios está vazia.**
Deixe um personagem no jogo com a janela não minimizada. O painel só sabe o que o chat mostra.

**"O servidor permite até 5 clientes por HWID".**
É o limite do servidor. Um 5º client normalmente é recusado no login.

**Quero trocar a senha salva.**
👤 na linha da conta → digite a senha nova → Salvar. Para apagar: 👤 → **Apagar**.

**Onde ficam os meus dados?**
No `data.json`, na pasta do painel. Não compartilhe esse arquivo: ele tem os seus logins (senhas criptografadas).

## 12. Desinstalar

1. Feche o painel.
2. Apague a pasta do painel (`L2AxisControl-main`).
3. Apague os atalhos **L2Axis Control** da Área de Trabalho e do Menu Iniciar.

O Python e o pywebview podem ficar (outros programas podem usar) ou ser removidos em **Configurações → Aplicativos**.

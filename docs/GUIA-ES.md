# L2Axis Control — guía paso a paso

Esta guía es para jugadores que **no son programadores**. Va desde la descarga del panel hasta el uso de cada página.
English version: [GUIDE.md](GUIDE.md) · Versão em português: [GUIA.md](GUIA.md).

**Contenido**

1. [Antes de empezar](#1-antes-de-empezar)
2. [Descarga](#2-descarga)
3. [Instalación](#3-instalación)
4. [Primer inicio](#4-primer-inicio)
5. [Clientes: tus ventanas del juego](#5-clientes-tus-ventanas-del-juego)
6. [Login automático](#6-login-automático)
7. [Alertas](#7-alertas)
8. [Eventos](#8-eventos)
9. [Las otras páginas](#9-las-otras-páginas)
10. [Actualizar a una versión nueva](#10-actualizar-a-una-versión-nueva)
11. [Problemas y respuestas](#11-problemas-y-respuestas)
12. [Desinstalar](#12-desinstalar)

---

## 1. Antes de empezar

- Una PC con **Windows 10 u 11**.
- El **cliente del juego L2Axis** ya instalado (la carpeta que tiene la carpeta `system` con `l2.exe` adentro).
- Unos 5 minutos.

**¿Es seguro?** El panel es de código abierto: cada línea está en esta página y cualquiera puede leerla. No lee la
memoria del juego, no toca el tráfico de red y no juega por ti. Si tienes dudas, puedes darle los archivos a un
asistente de IA (Claude, ChatGPT…) y pedirle que los revise, o esperar la opinión del staff del servidor en el foro.

## 2. Descarga

1. En la página del proyecto en GitHub, haz clic en el botón verde **Code** y luego en **Download ZIP**.
2. Abre tu carpeta **Descargas**, haz clic derecho en el ZIP y elige **Extraer todo…**.
3. Mueve la carpeta extraída (`L2AxisControl-main`) **dentro de la carpeta de tu cliente de L2Axis**, junto a la carpeta `system`:

```
L2Axis\
├─ system\                 ← el juego (l2.exe está aquí)
└─ L2AxisControl-main\     ← el panel
```

El nombre de la carpeta no importa, solo su lugar: tiene que estar junto a `system`.

## 3. Instalación

1. Abre la carpeta `L2AxisControl-main` y haz doble clic en **`install.bat`**.
2. Si Windows muestra **"Windows protegió su PC"**, haz clic en **Más información → Ejecutar de todas formas**.
   Esto pasa con cualquier archivo descargado de internet. `install.bat` e `install.ps1` son texto plano: puedes
   abrirlos con el Bloc de notas y leerlos antes.
3. Se abre una ventana negra que revisa todo:
   - **Python** — el lenguaje en el que está escrito el panel. Si falta, pregunta (en inglés)
     *"Install Python 3.12 now with winget? (y/n)"*: escribe **y** y presiona Enter.
   - **pywebview** — la única pieza extra que necesita el panel. Se instala sola.
   - **Carpeta** — revisa que el panel esté junto al juego. Si dice `system\l2.exe was not found`, vuelve al paso 2.3.
   - **Accesos directos** — crea **L2Axis Control** en tu Escritorio y en el menú Inicio.
4. Cuando diga que terminó, presiona cualquier tecla para cerrar la ventana.

## 4. Primer inicio

1. Haz doble clic en **L2Axis Control** en tu Escritorio.
2. Windows pregunta *"¿Quieres permitir que esta aplicación haga cambios en el dispositivo?"* — haz clic en **Sí**.
   El juego se ejecuta como administrador, así que el panel necesita los mismos permisos para abrir clientes y escribir el login automático.
   Esta pregunta aparece cada vez que abres el panel.
3. El panel se abre encima de tus otras ventanas. La primera vez, y después de una actualización del juego,
   lee los archivos de tu juego para armar las listas de objetos y recetas: mientras tanto ves el contorno del panel y un porcentaje.

Lo básico de la ventana:

- **Mover:** arrastra la barra de título.
- **Cambiar el tamaño:** arrastra el borde derecho, el borde inferior o la esquina inferior derecha.
- **▲ (Modo compacto):** muestra solo ping, pérdida y clientes, y una línea por cliente abierto con su HP y MP; haz clic
  en una línea para traer ese cliente al frente. Haz clic en ▲ de nuevo para expandir.
- **_ y ✕:** minimizar y cerrar.
- **Menú lateral:** las páginas están en la columna de la izquierda (Clientes, Red, Bosses, Craft, Drops, Votos,
  Eventos, Timers, Opciones). En una ventana baja solo se ven los iconos; pasa el ratón para ver el nombre.
- **Idioma:** Opciones → Panel → PT-BR / EN / DE / ES. Las imágenes de esta guía están en inglés; para ver el panel en español, elige Opciones → Panel → ES.

## 5. Clientes: tus ventanas del juego

![Página Clientes](img/clients.png)

Cada **fila** es una de tus cuentas. Haz clic en el nombre para cambiarlo (el nombre también aparece en el título
de la ventana del juego, lo que ayuda cuando tienes varias abiertas). **+ Nueva cuenta** agrega una fila (hasta 10);
La **✕** que aparece con el ratón sobre una cuenta detenida la quita. Junto a **Abrir todos**, los dos iconos minimizan y
cierran todos los juegos.

Para cambiar el **orden de las cuentas**, arrastra la cuenta por el asa de puntos que aparece al inicio de su fila con el ratón encima (o, con el
nombre seleccionado, **Alt+↑** / **Alt+↓**). La cuenta se lleva su login guardado, la posición guardada de la ventana
y el juego abierto. Una línea dorada muestra dónde quedará; cerca del principio o del final la lista se desplaza sola
(la rueda del ratón también sirve) y **Esc** cancela.

**Grupos:** con **+ Grupo** le das un nombre a un conjunto de cuentas (por ejemplo *Farm* o *PvP*). El botón del grupo
abre esas cuentas juntas, cada una con su login automático, y cuando todas tengan ventana las posiciones guardadas
vuelven solas. El lápiz de al lado edita o borra el grupo.

Botones de cada fila:

| Botón | Qué hace |
|---|---|
| **▶ Abrir** | Abre un cliente del juego para esta cuenta. |
| **Traer** | Trae esa ventana del juego al frente. |
| 🔑 (llave) | Escribe ahora el login y la contraseña guardados (en la pantalla de login). |
| **_** | Minimiza esa ventana del juego. |
| ⏻ (apagar) | Cierra ese cliente (pregunta antes). |
| 👤 (cuenta) | Configurar la cuenta: login, contraseña y opciones del login automático. |

La línea bajo el nombre muestra el estado, por ejemplo `en el juego · Aden · online 1h12m`, y al lado las barras de HP y MP:

- **en el juego / región / online** — leído del archivo de log del propio juego, que solo existe para los dos
  primeros clientes abiertos. Del tercero en adelante el panel sabe que el personaje está en el juego por la ventana
  de estado (la de las barras): con ella visible y la ventana del juego no minimizada aparece `en el juego` y las
  barras, sin región ni tiempo online; si no se puede leer, aparece solo `conectado`.
- **HP / MP** — leído de las barras de la ventana del juego. Solo con la ventana **no minimizada** (puede estar detrás
  de otras ventanas o en otro monitor).
- **⚠ DESCONECTADO** (rojo) — el cliente perdió la conexión con el servidor.

### Monitores

El **mapa de monitores** muestra tus monitores como están ubicados (★ = monitor principal), con las cuentas que hay en cada uno.

- **Haz clic en un monitor** para organizar todas las ventanas del juego en él, una al lado de la otra.
- **Arrastra una cuenta** (su fila, o su nombre en el mapa) **hacia un monitor** para mover esa ventana allí.
- **Organizar:** botones listos para cada forma de repartir los clientes abiertos entre los monitores (uno por monitor,
  dos lado a lado en un monitor, dos en uno y uno en el otro...). Cada botón dibuja tus monitores con las ventanas; pasa
  el cursor por encima para ver qué cuenta va a qué monitor. La lista cambia sola cuando abres o cierras un cliente, y la
  disposición actual queda resaltada. Aparece con 2 monitores o más.
- Los botones de la derecha: repartir las ventanas en **todos** los monitores, **guardar** la disposición actual,
  **restaurar** la disposición guardada.
- **Suelta un cliente sobre otro** en el mapa (arrastrándolo por su nombre) y las dos ventanas cambian de lugar.

El servidor permite hasta **5 clientes por PC (HWID)**; el panel te avisa antes de abrir más.

## 6. Login automático

El panel puede escribir tu login cuando se abre un cliente, e incluso llevarte dentro del juego.

1. En la fila de la cuenta, haz clic en 👤 (cuenta).
2. Escribe el **Login** y la **Contraseña** (exactamente como los usas en el juego — L2Axis crea una cuenta nueva si el
   login no existe, así que revisa bien cómo lo escribes).
3. Marca **Iniciar sesión automáticamente al abrir desde el panel**.
4. Opcional: marca **Después de iniciar sesión, entrar al juego con el último personaje usado**.
5. Haz clic en **Guardar**.

Desde ahora, **▶ Abrir** en esa cuenta:

1. espera hasta que aparece el botón **Log In** y escribe el login y la contraseña;
2. espera la lista de servidores y confirma el servidor;
3. se detiene en la selección de personaje — o, si lo marcaste, entra con el último personaje usado.

Una ventanita en la esquina inferior derecha muestra cada paso de cada cuenta (amarillo = en curso, verde = listo,
rojo = falló, con el motivo). Nunca le quita el teclado al juego, así que puedes hacer otras cosas mientras tanto.
También puedes mover la ventana del juego: la escritura espera mientras la sostienes y sigue cuando la sueltas.
En **Opciones → Panel → Login automático** puedes elegir que se detenga en la lista de servidores.

**Tu contraseña** la cifra Windows: solo tu usuario de Windows en esta PC puede leerla. Nunca se vuelve a mostrar en el
panel y nunca sale de tu PC.

## 7. Alertas

El panel emite un pitido y muestra un aviso (arriba en el panel y en la ventanita de la esquina) cuando:

| Alerta | Cuándo |
|---|---|
| **se cayó** | Un cliente perdió la conexión con el servidor y sigue abierto. |
| **se cerró solo** | Un cliente en el juego se cerró sin que tú lo cerraras (crash o desconexión). |
| **murió** | El HP del personaje llegó a 0. |
| **HP al …%** | HP por debajo del 30 %. |
| **MP al …%** | MP por debajo del 10 % (ej. se acabaron las pociones de maná en auto farm). |
| **inscripciones abiertas / empezó** | Un evento del servidor abrió inscripciones o empezó (leído en el chat). |

Cada alerta suena una vez y se vuelve a activar cuando todo vuelve a la normalidad. Las alertas de HP/MP/muerte
necesitan la ventana del juego **sin minimizar**. Puedes desactivar las alertas de HP/MP y de eventos en **Opciones → Panel → Alertas**.

![Ventana de alertas](img/alerts.png)

Un aviso sobre un cliente (murió, HP o MP bajo, se cayó, se cerró) lleva hasta él: **haz clic en el aviso**, en el
panel o en la ventanita de la esquina, y ese juego viene al frente. Después del sonido suenan pitidos cortos según el
lugar de la cuenta en la lista (1 a 5), para saber cuál es sin mirar; se puede desactivar en Opciones → Panel → Avisos.

## 8. Eventos

![Página Eventos](img/events.png)

La página **Eventos** lista los eventos del servidor, el más próximo primero:

- la hora del próximo, **ya en tu zona horaria** (el servidor usa GMT+3; el panel la convierte);
- **haz clic en un evento** para ver cómo participar y las recompensas;
- verde = está ocurriendo ahora o tiene inscripciones abiertas.

**Estado en vivo:** mientras uno de tus personajes está en el juego con su ventana **sin minimizar**, el panel lee los
anuncios del servidor en el chat cada pocos segundos (solo los anuncios en cian, nunca los mensajes de jugadores). Con eso
actualiza los eventos solo — inscripciones abiertas, empezó, terminó, cancelado ("not enough players") — y lista los
últimos anuncios abajo.

Los eventos que dependen del reinicio del servidor (Lucky Pig, los Spirits) muestran *esperando un anuncio* hasta que el
panel los ve anunciados una vez; después calcula los siguientes.

Cada evento tiene una **campana**: déjala encendida solo en los que quieres que te avisen (por ejemplo Super Lucky Pig
y Zombie Apocalypse). Los de horario fijo también avisan antes de empezar (cuando abre la inscripción, o 10 minutos
antes), incluso sin leer el chat.

## 9. Las otras páginas

| Página | Uso |
|---|---|
| ![Red](img/network.png) | **Red:** ping y pérdida de paquetes hacia el servidor, un gráfico de 2 minutos y el interruptor de Cloudflare WARP. Si tu ping salta o pierdes paquetes, prueba activar WARP (o desactivarlo). |
| ![Bosses](img/bosses.png) | **Bosses:** cuentas regresivas de respawn. En el juego, abre **Alt+B → Bosses** para actualizarlas. ★ marca favoritos (suena un pitido cuando reaparecen). La primera vez, pulsa **Instalar** ahí (con el juego cerrado): cambia 58 bytes del `interface.u` para que el juego guarde cada página de Alt+B donde el panel la lee. **Quitar** en Opciones → Enlaces deja el original. **🗺 Mapa:** mira más abajo. |
| ![Craft](img/craft.png) | **Craft:** elige tu raza y tu clase arriba. **Recetas** muestra los ítems top; haz clic en uno para ver el paso a paso, los materiales y dónde dropean. **Mi plan** muestra el mejor ítem para cada slot de tu clase. En **Comparar**, un arma de mago se mide por M.Atk (con la velocidad de casteo al lado); las demás, por daño estimado. |
| ![Votos](img/votes.png) | **Votos:** haz clic en **Votar** en un sitio para abrirlo e iniciar su temporizador de 12 horas. **Abrir disponibles ★** abre los principales. Luego escribe **.vote** en el juego. Vota con WARP/VPN **desactivado**: los sitios de votación revisan tu IP. |
| ![Timers](img/timers.png) | **Timers:** escribe un nombre y un tiempo (`1:30` = 1 h 30 min) y haz clic en **Agregar**, o usa uno predefinido. Suena un pitido cuando termina. |
| ![Opciones](img/options.png) | **Opciones**, en cuatro partes. **Panel:** idioma, siempre encima, transparencia, tamaño del texto, login automático y alertas. **Chat y avisos:** perfiles listos (Original del juego, PvP, Farm, Spoil) para los colores del chat, mensajes cortos y avisos arriba en la pantalla con sonido (skill que entró, resistida o esquivada, shots agotados, buff quitado, spoil activado), con una vista previa y **Personalizar** para ajustar cada ítem; se ve la próxima vez que inicies el juego. **Mobs e ítems:** busca un ítem (ej. Steel Mold) y márcalo; los monstruos que lo dan por spoil muestran el título sobre la cabeza (en L2Axis, el "Lv 85*" del servidor) en el color elegido, y el nombre del ítem lleva una marca y el color de los ítems top (se ve rosa/morado). Vaciar la lista y aplicar deja todo como estaba. En **En el objetivo**, "Iconos de Spoil y Drop en el objetivo" le pone al objetivo dos iconos con lo que dice el Alt+B del servidor sobre el monstruo: solo filas exactas que abriste en Alt+B (páginas de ítems en Database), y el texto dice cuántos ítems faltan por conocer. **Enlaces:** enlaces de L2Axis y accesos directos a las carpetas del juego. **Acerca del panel y créditos** muestra los créditos. En **Personalizar**, *Skill usada → En pantalla* muestra el nombre de cada skill que usas, pequeño y en el lugar de la pantalla que elijas: cuando salga ¡FALLÓ! arriba, se ve qué skill fue. En **Panel → Ventana** hay una **tecla para mostrar / ocultar el panel** y una transparencia propia para cuando el ratón no está encima. |

### Mapa de bosses

![Mapa de bosses](img/bosses_map.png)

En la página **Bosses**, haz clic en **🗺 Mapa**, en el botón 🗺 de la barra de título, o en **🗺 En el mapa** en los
detalles de un boss. El mapa se abre en un **panel lateral pegado al panel** (la ventana crece hacia el lado; « lo cierra),
con una lista rápida de bosses a la izquierda (con su propia búsqueda) y el mapa a la derecha:

- cada boss es un punto: **rojo** = vivo, **amarillo** = reaparece pronto / quizás apareció, **gris** = muerto; los epics tienen un anillo dorado;
- el **cuadrado verde** es la zona donde está cada una de tus cuentas (el juego solo dice la zona, no el punto exacto);
- los nombres de las zonas vienen de tu juego; acerca el zoom para ver más. **◆** marca los **teleports de Alt+B** del
  servidor (instancias, necrópolis, pisos de la Tower of Insolence…);
- los bosses dentro de la **Tower of Insolence** muestran su **piso** (ej. Cherub Galaxia · piso 13);
- **arrastra** para mover, **rueda del mouse** para el zoom, ⤢ para ver el continente completo;
- **haz clic en un boss** para ver el camino más rápido, dibujado en el mapa (punteado = teleport, continuo = correr) y
  escrito abajo: el **teleport de Alt+B** más cercano (o Alt+B a una ciudad → Gatekeeper) → correr en una dirección, con
  el tiempo, y cuántos pisos subir o bajar en la Tower of Insolence;
- **Desde:** la ciudad donde empiezas (automático = donde está tu cuenta). Desmarca *Usar el teleport de Alt+B a las
  ciudades* si prefieres usar solo Gatekeepers.

La primera vez, el panel arma el mapa con los archivos de tu juego (unos 30 segundos). Las distancias son en línea
recta: el camino real puede ser un poco más largo.

### Drops

![Página Drops](img/drops.png)

La página **Drops** responde "¿dónde consigo esto?" y "¿qué da este mob?", con drop y spoil juntos:

- **Por ítem:** escribe el ítem que quieres (p. ej. *Steel*, *Asofe*, una receta). Haz clic en él para ver **todos** los
  mobs que lo dan, con nivel, zona, si es drop o spoil, probabilidad, cantidad y la **media por mob** (los mejores
  primero). Las listas largas muestran los 40 primeros y un botón **Mostrar todos**.
- **Por mob / zona:** escribe un mob o una zona (p. ej. *Hardin*) para ver todo lo que da cada mob de allí.
- **Drop + spoil / Drop / Spoil:** elige qué entra en la lista.
- **★ Deseos:** marca con ★ los ítems que quieres; la vista Deseos muestra los mobs que dan más de ellos juntos, en el
  rango de nivel elegido, y abre los mejores en el mapa.
- **Categorías:** materiales, intermedios (materiales que también se craftean), piezas de equipo, recetas, enchant,
  equipo, tintes y otros, cada una con su cuenta; recetas, piezas y equipo también por **grado** (D … S84). Sin
  búsqueda, la lista viene agrupada por categoría: haz clic en un grupo para abrirlo.
- **Nivel del mob mín / máx** deja solo los mobs que puedes farmear; **ordena** por mejor media, nombre o nivel.
- Por mob, cada fila muestra los iconos de sus mejores ítems.
- En la tabla de un ítem o mob abierto, **haz clic en el título de una columna** (Mob, Nv, Zona, Prob., Cant., Media)
  para ordenar por ella; otro clic la invierte.
- Los mobs de lugares cuyo interior no está en el mapa del mundo (Tower of Naia, Tully's Workshop, Pagan Temple, las
  catacumbas...) aparecen en la **entrada** del lugar, y el camino termina con "entra".
- **🗺** abre el mapa lateral con los puntos de aparición (◆ verde) de todos los mobs que dan ese ítem, y el camino más
  rápido hasta el elegido. Haz clic en otro punto o en otro mob a la izquierda para cambiar.
- Un mob **sin zona** (en gris, al final de la lista) es de instancia, misión o evento: el panel no tiene adónde apuntar.

Las probabilidades son las oficiales de High Five, corregidas con lo que miras en el propio servidor:

- En el juego, **Alt+B > Database** muestra las listas reales de L2Axis (búsqueda por ítem o por mob). Con el panel
  abierto, **cada página que abras allí queda guardada** en el panel, sin ningún clic más. El panel nunca abre una
  página ni busca por su cuenta: los datos crecen con lo que consultas mientras juegas.
- Lo que vino del servidor tiene un **✓** y reemplaza la probabilidad de High Five para ese mob. *Solo L2Axis* aparece
  únicamente en mobs que High Five no tiene (sin 🗺, porque el panel no sabe dónde aparecen).
- Las listas del Database tienen varias páginas. Mientras falte alguna, el ítem avisa *parte de la lista del servidor*;
  cuando todas se hayan visto (o coincidan con el total de la búsqueda por ítem), la lista del servidor reemplaza la
  de High Five.
- Por mob, la ficha del Database también dice si el mob es **agresivo**, su HP y sus defensas.
- Abajo, la página muestra cuántos ítems se han revisado y los **cambios** que vio el panel (una probabilidad que
  cambió, un mob que entró o salió de una lista).
- **Craft > Fuentes** muestra el drop y el spoil del servidor antes de los datos de High Five.

En L2Axis drop, spoil y adena son x8.

## 10. Actualizar a una versión nueva

1. Cierra el panel (✕).
2. Descarga el ZIP nuevo (paso 2) y extráelo.
3. Copia los archivos nuevos **encima** de la carpeta actual del panel y acepta reemplazarlos.
   Tu **`data.json`** (configuración, cuentas, timers) no está en el ZIP, así que se conserva.
4. Si la versión nueva lo indica, ejecuta `install.bat` de nuevo. Luego abre el panel como siempre.

## 11. Problemas y respuestas

**El panel no abre.**
Ábrelo desde el **acceso directo del Escritorio** y responde **Sí** a la pregunta de administrador. Si no aparece nada,
mira `errors.log` en la carpeta del panel y publica las últimas líneas en el tema del foro (no contiene tu contraseña).

**Hay dos paneles abiertos / sigue funcionando después de cerrarlo.**
Cierra los dos con ✕. Si uno queda abierto, finaliza `pythonw.exe` en el Administrador de tareas y abre el acceso directo de nuevo.

**El login automático no escribió nada.**
- Revisa que la cuenta tenga login y contraseña guardados (⚙) y la casilla de login automático marcada.
- El cliente tiene que abrirse con **▶ Abrir** en el panel.
- No minimices la ventana del juego mientras inicia sesión: el panel mira la ventana para encontrar los botones.
  Detrás de otras ventanas no hay problema.
- La ventanita de la esquina dice dónde se detuvo.

**No se ve el HP/MP, o no hay alerta de muerte.**
La ventana del juego está minimizada (un juego minimizado no dibuja nada). Déjala abierta, aunque sea detrás de otras
ventanas o en otro monitor. Si moviste la ventana de estado en el juego, el panel encuentra el lugar nuevo después de que cierres ese cliente una vez.

**Los eventos dicen "esperando un anuncio" / la lista de anuncios está vacía.**
Deja un personaje en el juego con su ventana sin minimizar. El panel solo sabe lo que muestra el chat.

**"El servidor permite hasta 5 clientes por HWID".**
Ese es el límite del servidor. Un 5.º cliente suele ser rechazado en el login.

**Quiero cambiar mi contraseña guardada.**
👤 en la fila de la cuenta → escribe la contraseña nueva → Guardar. Para quitarla: 👤 → **Borrar**.

**¿Dónde están mis datos?**
En `data.json`, en la carpeta del panel. No compartas ese archivo: tiene tus logins (las contraseñas van cifradas).

## 12. Desinstalar

1. Cierra el panel.
2. Borra la carpeta del panel (`L2AxisControl-main`).
3. Borra los accesos directos de **L2Axis Control** del Escritorio y del menú Inicio.

Python y pywebview pueden quedarse (otros programas pueden usarlos) o quitarse en **Configuración → Aplicaciones**.

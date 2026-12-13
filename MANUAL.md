# Manual de Instalación, Uso y Publicación · EventJach v3

Guía práctica y paso a paso para usar **EventJach v3** en tu PC, actualizar los eventos automáticamente y tenerla instalada como aplicación en tu celular (Android o iPhone) de forma **100% gratuita**.

---

## 1. Cómo funciona EventJach (en 30 segundos)

EventJach se compone de **dos piezas independientes** dentro de tu carpeta `v3/`:

```mermaid
flowchart LR
    A["16 Fuentes Web\n(Konex, Palacio Libertad,\nIndieHoy, TrailRunning, etc.)"] --> B["Recolector Python\n(pipeline/run_pipeline.py)"]
    B --> C["Base de datos\n(web/data/events.json)"]
    C --> D["Web App PWA\n(carpeta web/)"]
    D --> E["Tu PC\n(localhost:8080)"]
    D --> F["Tu Celular\n(URL pública HTTPS)"]
```

| Carpeta / Archivo | Qué hace | ¿Se toca a mano? |
| :--- | :--- | :--- |
| `v3/iniciar.bat` | Abre la app en tu PC (`http://localhost:8080`) | Doble clic para usarla en PC |
| `v3/actualizar.bat` | Sale a internet, busca eventos nuevos y regenera `events.json` | Doble clic cuando quieras refrescar datos |
| `v3/pipeline/` | Código Python que consulta las 16 fuentes y limpia/geolocaliza | Solo si querés agregar nuevas fuentes |
| `v3/web/` | La aplicación web lista para abrir en navegador o subir a internet | Es la carpeta que se publica online |
| `v3/.github/workflows/` | Robot gratuito que actualiza y publica sola la app en GitHub | Automático si usás GitHub Pages |

---

## 2. ¿Puedo usar Google Drive para alojar la web app?

**No para abrirla como web app en el celular**, pero **sí como tu carpeta de trabajo y respaldo en la PC**.

* **Por qué Google Drive no sirve como hosting web:** por seguridad, Google Drive desactivó el alojamiento de sitios web hace años. Si compartís `index.html` desde Drive, el celular te muestra texto o descarga el archivo, pero **bloquea** la carga de `styles.css`, `app.js`, el mapa y `data/events.json`, y no permite instalarla como app (PWA).
* **Qué sí necesitás:** un **hosting estático gratuito con HTTPS** (solo aloja archivos HTML/CSS/JS/JSON, sin base de datos ni servidor pago).

### Comparativa de las 2 mejores opciones gratuitas

| Criterio | Opción A: **Netlify Drop** (Manual, ultra rápida) | Opción B: **GitHub Pages + Actions** (Recomendada, automática) |
| :--- | :--- | :--- |
| **Costo** | Gratis | Gratis |
| **Dificultad inicial** | Mínima (2 minutos, arrastrar y soltar) | Baja (10 minutos, una sola vez) |
| **URL para celular** | `https://tu-agenda.netlify.app` | `https://tuusuario.github.io/eventjach/` |
| **Instalable como App (PWA)** | Sí (Android e iPhone) | Sí (Android e iPhone) |
| **¿Se actualiza sola sin prender la PC?** | **No** (corré `actualizar.bat` y volvé a arrastrar `web/`) | **Sí** (se actualiza sola lunes y jueves a las 8 AM + botón manual desde el celular) |
| **¿Tu Google Drive sigue igual?** | Sí | Sí |

> [!TIP]
> **Recomendación:** Si querés probarla hoy mismo en el celular en 2 minutos, usá **Opción A (Netlify Drop)**. Cuando quieras olvidarte de actualizarla a mano, pasá a **Opción B (GitHub Pages + Actions)**: ya te dejé el archivo de automatización listo adentro de `v3/.github/workflows/update-events.yml`.

---

## 3. Uso diario en tu PC (Windows)

```mermaid
flowchart TD
    S1["1. Doble clic en v3/actualizar.bat"] --> S2["Espera ~5 a 10 segundos\n(consulta las 16 fuentes en vivo)"]
    S2 --> S3["2. Doble clic en v3/iniciar.bat"]
    S3 --> S4["Se abre http://localhost:8080\nen tu navegador"]
```

1. **Abrir la app:** entrá a `G:\Mi unidad\IA\EventJach\v3\` y hacé doble clic en **`iniciar.bat`**.
   * Se abre una ventana negra pequeña (es el servidor local de Python; **no la cierres** mientras uses la app) y tu navegador en `http://localhost:8080`.
   * *Importante:* no abras `v3/web/index.html` con doble clic directo porque los navegadores bloquean la lectura de archivos JSON locales sin servidor.
2. **Actualizar los eventos:** hacé doble clic en **`actualizar.bat`**.
   * Verás el resumen en consola (ej. `Fuentes OK: 16/16 · Total eventos vigentes: 377`).
   * Si ya tenías la app abierta, tocá el botón **`16/16 fuentes OK`** arriba → **`⟳ Recargar events.json`** (o apretá `Ctrl + F5`).

---

## 4. Opción A · Publicar online en 2 minutos (Netlify Drop)

Ideal si no querés aprender GitHub todavía y solo querés abrir la app desde el celular hoy mismo.

1. Entrá a [https://app.netlify.com/drop](https://app.netlify.com/drop) desde tu navegador (creá una cuenta gratis con tu correo de Google para que el link no venza a la hora).
2. Abrí el Explorador de Windows en `G:\Mi unidad\IA\EventJach\v3\`.
3. **Arrastrá la carpeta `web`** entera y soltala dentro del recuadro punteado de Netlify Drop.
4. En ~10 segundos te entrega un enlace seguro (`https://algo-aleatorio.netlify.app`). Podés cambiarle el nombre en *Site configuration → Change site name* (ej. `eventjach.netlify.app`).
5. **Para actualizar datos más adelante:**
   * Corré `actualizar.bat` en tu PC.
   * En Netlify entrá a la pestaña **Deploys** y arrastrá de nuevo la carpeta `web`.

---

## 5. Opción B · Publicar en GitHub Pages + Actualización Automática (Recomendada)

### ¿Qué es GitHub explicado en simple?
Pensalo como un **Google Drive especializado en proyectos web** con dos herramientas gratis incluidas:
* **GitHub Pages:** convierte tu carpeta `web/` en una página web pública accesible desde cualquier celular.
* **GitHub Actions:** es un "asistente automático" en la nube que ejecuta `python pipeline/run_pipeline.py` sin que prendas tu computadora, guarda el nuevo `events.json` y republica la web solo.

```mermaid
flowchart LR
    U["Tu PC (1 sola vez)\nSubis la carpeta v3"] --> GH["Repositorio GitHub\n(tuusuario/eventjach)"]
    CRON["Reloj automatico\nLun y Jue 08:00 AR"] --> ACT["GitHub Actions\nCorre run_pipeline.py"]
    BTN["O boton manual\nRun workflow desde celular"] --> ACT
    ACT --> GH
    ACT --> PAGES["GitHub Pages\ntuusuario.github.io/eventjach"]
    PAGES --> CEL["Tu Celular\n(App instalada PWA)"]
```

### Paso a paso sin tocar la terminal (usando GitHub Desktop)

#### Paso 1 · Crear tu cuenta y repositorio en GitHub (3 min)
1. Entrá a [https://github.com](https://github.com) y creá una cuenta gratuita (elegí un usuario corto, porque aparecerá en tu link: `https://tuusuario.github.io/eventjach/`).
2. Una vez adentro, tocá el botón verde **`New`** (o el signo **`+`** arriba a la derecha → *New repository*).
3. Completá solo estos campos:
   * **Repository name:** `eventjach`
   * **Visibility:** elegí **`Public`** *(en cuentas gratuitas de GitHub, Pages requiere repositorio público; tu agenda solo tiene eventos públicos y tus notas/favoritos personales quedan guardados únicamente en tu celular, nunca se suben a GitHub)*.
   * Dejá el resto sin tildar y tocá **`Create repository`**.

#### Paso 2 · Subir el contenido de la carpeta `v3/` (3 min)
La forma más cómoda y visual en Windows es **GitHub Desktop** (sin comandos):
1. Descargá e instalá [GitHub Desktop](https://desktop.github.com/) e iniciá sesión con tu cuenta de GitHub.
2. Elegí **`Clone a repository from the Internet`** → seleccioná `tuusuario/eventjach` y guardalo en una carpeta local limpia (ej. `C:\Proyectos\eventjach`).
3. Copiá **todo lo que está adentro de** `G:\Mi unidad\IA\EventJach\v3\` (las carpetas `pipeline`, `web`, `.github`, y los archivos `README.md`, `MANUAL.md`, `iniciar.bat`, `actualizar.bat`) y pegalo adentro de `C:\Proyectos\eventjach\`.
   > [!IMPORTANT]
   > Verificá que dentro de `C:\Proyectos\eventjach\` queden directamente las carpetas `.github`, `pipeline` y `web` (y **no** una subcarpeta `v3/` de más), para que el robot encuentre `pipeline/run_pipeline.py` y `web/`.
4. Volvé a GitHub Desktop: vas a ver la lista de archivos nuevos a la izquierda.
5. Abajo a la izquierda escribí un título breve (ej. `Primera version EventJach v3`), tocá **`Commit to main`** y luego arriba **`Push origin`**.

#### Paso 3 · Activar GitHub Pages (1 min, una sola vez)
1. En tu navegador abrí tu repositorio `https://github.com/tuusuario/eventjach`.
2. Entrá a la pestaña **Settings** (arriba) → menú izquierdo **Pages**.
3. En **Build and deployment → Source**, cambiá la opción a **`GitHub Actions`**.

#### Paso 4 · Activar permisos del robot y lanzar la primera actualización (1 min)
1. En el mismo repositorio, entrá a **Settings → Actions → General**.
2. Bajá hasta **Workflow permissions**, seleccioná **`Read and write permissions`** y tocá **Save**.
3. Ahora entrá a la pestaña **Actions** (arriba) → a la izquierda tocá **`Actualizar eventos y publicar web app`**.
4. Tocá el botón **`Run workflow`** → **`Run workflow`** (verde).
5. Esperá ~30–60 segundos hasta que aparezca el tilde verde `✓`.
   * Adentro del paso *Publicar en GitHub Pages* te muestra tu link definitivo:
     **`https://tuusuario.github.io/eventjach/`**

> [!NOTE]
> A partir de ese momento, **no tenés que hacer nada más**: todos los **lunes y jueves a las 08:00 hs (Argentina)** el robot actualiza las 16 fuentes y publica la versión fresca automáticamente. Y si un viernes querés forzar una actualización desde el celular, entrás a la pestaña **Actions → Run workflow**.

---

## 6. Instalar EventJach como App en tu celular

Una vez que tengas tu URL (de GitHub Pages o Netlify Drop), abrila en el celular:

### En Android (Chrome)
1. Abrí tu URL en **Google Chrome**.
2. Tocá el menú de los **3 puntos (`⋮`)** arriba a la derecha.
3. Elegí **`Instalar aplicación`** (o **`Agregar a la pantalla principal`**).
4. Confirmá **Instalar**. Aparecerá el ícono de **EventJach** junto a tus demás apps y se abrirá a pantalla completa, incluso sin conexión (muestra la última agenda cargada).

### En iPhone (Safari)
1. Abrí tu URL en **Safari** *(importante: en iPhone debe ser Safari, no Chrome)*.
2. Tocá el botón **Compartir** (cuadrado con flecha hacia arriba, abajo al centro).
3. Deslizá y tocá **`Agregar a inicio`** (*Add to Home Screen*).
4. Tocá **`Agregar`**.

---

## 7. Guía rápida de uso diario

| Qué querés hacer | Dónde tocar |
| :--- | :--- |
| Ver qué hay **este fin de semana** en tu zona | Tarjeta KPI **`Este finde`** arriba a la derecha |
| Ver **preventas / entradas que abren pronto** | Tarjeta KPI **`Abre pronto`** (te lleva directo al Radar) |
| Filtrar planes **cerca de Caballito (< 5 km)** | Selector de zona → **`📍 Cerca de Caballito (< 5 km)`** |
| Filtrar por sub-rubro (ej. solo *Trail*, solo *Under*, solo *Teatro Off*) | Tocá una de las **5 categorías** y elegí el subfiltro en la fila punteada que aparece abajo |
| Ver dónde queda cada evento sin perderte | Pestaña **`Mapa`** → botones rápidos `📍 Caballito / CABA`, `🗺 AMBA / Zona Norte` o `🇦🇷 Toda Argentina` |
| Ver el calendario sin que las exposiciones tapen los recitales | Pestaña **`Calendario`** (las muestras largas quedan arriba y los shows puntuales en cada día; tocá `+N más` para ver todos) |
| Marcar eventos propios y limpiar ruido | En cada tarjeta: **`☆`** (*Me interesa*), **`🎟`** (*Voy / Tengo entrada*), **`✕`** (*Ocultar*) |
| Agendar un evento en tu calendario personal | Tocá **`Detalle & Calendario`** → **`+ Google Calendar`** o **`⬇ .ics`** |
| Pasar tus favoritos/notas de la PC al celular | Tocá **`Mi agenda ↗`** → **`Copiar código respaldo`**, te lo mandás por WhatsApp y en el celular lo pegás en **`Importar respaldo`** |
| Ver si las 16 fuentes están sanas | Botón **`16/16 fuentes OK`** arriba a la izquierda |

---

## 8. Solución rápida de problemas

| Problema | Causa probable | Solución |
| :--- | :--- | :--- |
| En PC aparece *"No se pudo cargar data/events.json"* | Abriste `index.html` con doble clic en vez de usar el servidor local | Cerrá esa pestaña y hacé doble clic en `v3/iniciar.bat` |
| No veo los cambios después de actualizar | El navegador/PWA conservó la versión en caché | En PC apretá **`Ctrl + F5`**. En celular cerrá y volvé a abrir la app (o tocá *Fuentes → Recargar events.json*) |
| Alguna fuente figura en rojo (`ERROR`) | El sitio externo estuvo caído temporalmente o cambió su diseño | El resto de las fuentes sigue funcionando normal; probá correr de nuevo en otro momento o avisanos para ajustar ese conector |
| El mapa se ve en blanco | Sin conexión a internet (los mapas de OpenStreetMap requieren red) | La lista lateral ordenada por distancia desde Caballito sigue funcionando igual offline |
| En GitHub Actions el paso de `git push` da error de permisos | Falta habilitar permiso de escritura al bot | Ir a *Settings → Actions → General → Workflow permissions → Read and write permissions → Save* |

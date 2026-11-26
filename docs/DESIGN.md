# Diseño de la interfaz de CineConecta

Guía para quien toque las plantillas. El objetivo es que la aplicación se reconozca sin ver el logo y que no vuelva a un tema genérico.

## Referencia

Taquilla y marquesina de un cine de barrio colombiano de los años 60 y 70: letrero con bombillos, tablero de letras con la función del día, boletas de talonario de colores con muescas y perforado, y una sala de terciopelo vino.

Personalidad: nocturna, cálida y con oficio de taquillero (directa, sin adornos de software).

Dónde se ve la referencia:

| Elemento | Dónde |
|---|---|
| Fila de bombillos que titila | Cabecera (`.bombillos`) |
| Tablero de letras con renglones | Inicio (`.tablero`) |
| Boleta con muescas laterales y talón perforado | Perfiles, planes, Mi lista, Continuar viendo (`.boleta`, `.boleta__talon`) |
| Afiche tipográfico con sello de clasificación | Cartelera y detalle (`.afiche`, `.sello`) |
| Pantalla de sala con grano al reproducir | Reproductor (`.pantalla`) |
| Libro de taquilla con cifras tabulares | Informes y administración (`table`, `.resumen-cifras`) |

## Tipografía

- **Big Shoulders Display** (titulares, menú, botones): grotesca condensada de letreros. Recuerda las letras de marquesina y deja títulos largos en poco ancho.
- **Atkinson Hyperlegible** (lectura y formularios): diseñada para distinguir bien cada letra. Hace contraste con la condensada y se lee bien en formularios y tablas.
- Código e identificadores: monoespaciada del sistema (`ui-monospace`).

Las fuentes están autoalojadas en `static/fuentes/` (subconjunto latino, woff2, `font-display: swap`). No hay peticiones a Google.

## Escala

Razón 4:3 (cuarta justa), fluida con `clamp()`, de `--t--1` a `--t-5`. El salto grande entre letrero y lectura imita el cartel: título enorme y datos pequeños. Cuerpo de 16 a 17 px con interlineado 1.6; titulares con interlineado 1.

Espacio con unidad de 6 px (`--e-1` a `--e-7`): ritmo compacto de taquilla, más denso en tablas.

## Color (OKLCH)

| Token | Valor | Uso |
|---|---|---|
| `--sala` | `oklch(0.17 0.035 18)` | Fondo (terciopelo vino casi negro) |
| `--sala-2` / `--sala-3` | `0.235 0.045 18` / `0.29 0.05 18` | Paneles y cabeceras de tabla |
| `--texto` | `oklch(0.94 0.025 80)` | Texto principal (16,1:1 sobre sala) |
| `--texto-suave` | `oklch(0.78 0.035 60)` | Texto secundario (9,6:1) |
| `--bombillo` | `oklch(0.86 0.15 88)` | Acento: botón principal, enlaces, foco (12,5:1 sobre sala) |
| `--telon` | `oklch(0.50 0.19 25)` | Reproducir y finalizar (texto claro 6,3:1) |
| `--boleta-pelicula` | `oklch(0.87 0.07 15)` | Papel rosa: películas |
| `--boleta-serie` | `oklch(0.88 0.075 165)` | Papel menta: series |
| `--boleta-documental` | `oklch(0.90 0.09 95)` | Papel amarillo: documentales |
| `--tinta` | `oklch(0.22 0.04 20)` | Texto sobre boleta (más de 11:1 en los tres papeles) |
| `--exito` / `--error` | `0.82 0.13 150` / `0.74 0.15 28` | Avisos (10,2:1 y 6,8:1 sobre sala-2) |
| `--borde-campo` | `oklch(0.62 0.05 40)` | Borde de controles (3:1 o más) |

Contrastes medidos con `scripts/contraste.py` de la skill de diseño; todos cumplen WCAG AA. `--linea` (`0.42 0.05 20`) es solo decorativa y nunca va en controles.

El color del papel identifica el tipo de contenido en toda la aplicación: rosa película, menta serie, amarillo documental.

## Forma

- Esquinas de 2 px (cartón impreso). Sin sombras difusas ni vidrio.
- Boletas: máscara con muescas semicirculares y talón con línea discontinua.
- Afiches: filete interior a 6 px y sello de clasificación circular girado.
- Botones rectangulares en mayúscula condensada. Principal: bombillo con tinta. Acción de sala: telón. Secundario: contorno.

## Movimiento

Tres movimientos, todos con significado: los bombillos titilan, el afiche se inclina un poco al pasar el cursor y la pantalla tiene grano mientras reproduce. Curva propia `--curva`. Con `prefers-reduced-motion` se apaga todo.

## Reglas

- Todo valor visual sale de los tokens de `static/css/app.css`. Nada de `style=""` en las plantillas.
- Toda plantilla extiende `templates/base.html`. Los mensajes de Django los pinta la base (`.aviso aviso--<nivel>`); las plantillas no los repiten.
- Los errores de formulario van en `<div class="avisos" role="alert"><p class="aviso aviso--error">`.
- No se usan las portadas (`coverUrl`): son direcciones de ejemplo. El afiche tipográfico las reemplaza.
- Etiqueta visible o `visualmente-oculto` en cada campo; foco visible con contorno bombillo; objetivos de 44 px.
- Vista móvil probada a 390 px: el menú baja a su propia fila y la cartelera queda en dos columnas.

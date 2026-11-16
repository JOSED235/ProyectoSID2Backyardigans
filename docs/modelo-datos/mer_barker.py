"""Genera mer-barker.svg: MER global de CineConecta en notacion de Barker.

Uso: python mer_barker.py   (escribe mer-barker.svg junto a este archivo)
Para cambiar el diagrama se editan ENTITIES y RELATIONS y se vuelve a ejecutar.
"""
import math
from pathlib import Path
from xml.sax.saxutils import escape

W, H = 1720, 960
INK, CROSS, MUTED = "#1f2937", "#c2410c", "#6b7280"
HEAD, LINE = 46, 18  # alto del encabezado de entidad y de cada atributo

# nombre: (x, y, ancho, destino fisico, atributos, alto fijo o None)
# marcadores Barker: '#' identificador unico, '*' obligatorio, 'o' opcional
ENTITIES = {
    "PLAN": (345, 70, 225, "tabla plans",
             ["# planId", "* name", "* price", "* maxProfiles"], None),
    "SUBSCRIPTION": (345, 290, 225, "tabla subscriptions",
                     ["# subscriptionId", "* startsAt", "* endsAt"], None),
    "PAYMENT": (45, 290, 215, "tabla payments",
                ["# paymentId", "* paidAt", "* amount", "* reference"], None),
    "ACCOUNT": (345, 480, 225, "tabla accounts",
                ["# accountId", "* fullName", "* email", "* passwordHash", "* createdAt"], None),
    "PROFILE": (345, 700, 225, "tabla profiles",
                ["# profileId", "* name", "* maxAgeRating", "* isActive"], None),
    "ADMIN": (630, 70, 215, "colección admins",
              ["# adminId", "* email", "* passwordHash", "* role", "* createdAt"], None),
    "EPISODE": (880, 70, 230, "embebido en contents",
                ["# episodeId", "* episodeNumber", "* title", "* synopsis", "* durationMinutes"],
                None),
    "SEASON": (1450, 70, 215, "embebida en contents",
               ["# seasonNumber", "* description"], None),
    "VIEWING SESSION": (720, 290, 240, "colección viewing_sessions",
                        ["# sessionId", "* startedAt", "o endedAt", "* watchedSeconds",
                         "* lastPositionSeconds", "* completed"], None),
    "VIEWING PROGRESS": (720, 510, 240, "colección viewing_progress",
                         ["* lastPositionSeconds", "* completed", "o completedAt",
                          "* lastActivityAt"], None),
    "MY LIST ITEM": (720, 715, 240, "colección my_list", ["* addedAt"], None),
    "CONTENT": (1110, 290, 575, "colección contents",
                ["# contentId", "* title", "* synopsis", "* releaseYear", "* genres [ ]",
                 "* productionCountries [ ]", "* audioLanguages [ ]", "o subtitleLanguages [ ]",
                 "* ageRating", "* coverUrl", "* status", "* createdAt", "o publishedAt",
                 "o retiredAt"], 510),
    # subtipos: cajas dentro del supertipo CONTENT
    "SERIES": (1400, 340, 270, "type = SERIES", [], 56),
    "MOVIE": (1400, 420, 270, "type = MOVIE",
              ["* durationMinutes", "* directors [ ]", "* cast [ ] (actor, personaje)"], None),
    "DOCUMENTARY": (1400, 555, 270, "type = DOCUMENTARY",
                    ["* durationMinutes", "* directors [ ]", "* topics [ ]", "o interviewees [ ]",
                     "o participatingSources [ ]"], None),
}

# Cada extremo: (opcionalidad 'must'|'may', cardinalidad 'one'|'many', barra UID, etiqueta,
#                x, y, anclaje de la etiqueta). La mitad de la linea que sale de un extremo se
# dibuja continua si ese extremo es 'must' y punteada si es 'may'.
# (puntos de la linea, extremo inicial, extremo final, cruza entre bases)
RELATIONS = [
    ([(457, 198), (457, 290)],
     ("may", "one", False, "define", 467, 216, "start"),
     ("must", "many", False, "según", 470, 272, "start"), False),
    ([(345, 345), (260, 345)],
     ("must", "one", False, "confirmada por", 341, 338, "end"),
     ("must", "one", False, "paga", 264, 360, "start"), False),
    ([(457, 400), (457, 480)],
     ("must", "many", False, "adquirida por", 472, 422, "start"),
     ("may", "one", False, "adquiere", 467, 472, "start"), False),
    ([(457, 626), (457, 700)],
     ("may", "one", False, "tiene", 467, 642, "start"),
     ("must", "many", False, "pertenece a", 472, 684, "start"), False),
    ([(570, 325), (720, 325)],
     ("may", "one", False, "ampara", 576, 318, "start"),
     ("must", "many", False, "bajo", 700, 318, "end"), True),
    ([(570, 722), (625, 722), (625, 425), (720, 425)],
     ("may", "one", False, "realiza", 574, 716, "start"),
     ("must", "many", False, "de", 700, 418, "end"), True),
    ([(570, 747), (655, 747), (655, 575), (720, 575)],
     ("may", "one", False, "lleva", 574, 741, "start"),
     ("must", "many", True, "de", 692, 568, "end"), True),
    ([(570, 772), (720, 772)],
     ("may", "one", False, "guarda", 574, 766, "start"),
     ("must", "many", True, "de", 692, 766, "end"), True),
    ([(960, 370), (1110, 370)],
     ("must", "many", False, "reproduce", 980, 363, "start"),
     ("may", "one", False, "visto en", 1104, 363, "end"), False),
    ([(960, 600), (1110, 600)],
     ("must", "many", True, "sobre", 988, 593, "start"),
     ("may", "one", False, "avanzado en", 1104, 593, "end"), False),
    ([(960, 750), (1110, 750)],
     ("must", "many", True, "apunta a", 988, 743, "start"),
     ("may", "one", False, "listado en", 1104, 743, "end"), False),
    ([(920, 216), (920, 290)],
     ("may", "one", False, "visto en", 912, 232, "end"),
     ("may", "many", False, "reproduce", 906, 274, "end"), False),
    ([(1040, 216), (1040, 540), (960, 540)],
     ("may", "one", False, "avanzado en", 1048, 236, "start"),
     ("may", "many", False, "sobre", 980, 533, "start"), False),
    ([(1555, 162), (1555, 340)],
     ("must", "many", True, "parte de", 1570, 200, "start"),
     ("may", "one", False, "compuesta por", 1565, 322, "start"), False),
    ([(1450, 115), (1110, 115)],
     ("may", "one", False, "contiene", 1444, 108, "end"),
     ("must", "many", False, "parte de", 1130, 108, "start"), False),
]

out = []


def text(x, y, s, size=13, anchor="start", weight="normal", fill=INK, style="normal"):
    out.append(f'<text xml:space="preserve" x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
               f'font-weight="{weight}" font-style="{style}" fill="{fill}">{escape(s)}</text>')


def height(attrs, fixed):
    return fixed or HEAD + LINE * len(attrs) + 10


def entity(name, x, y, w, target, attrs, fixed):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{height(attrs, fixed)}" rx="14" '
               f'fill="#ffffff" stroke="{INK}" stroke-width="1.6"/>')
    text(x + 12, y + 20, name, 14, weight="bold")
    text(x + 12, y + 36, target, 11, fill=MUTED, style="italic")
    for i, a in enumerate(attrs):
        mark, label = a.split(" ", 1)
        ay = y + HEAD + 14 + LINE * i
        text(x + 14, ay, mark, 13, weight="bold")
        text(x + 32, ay, label, 13)


def split_at_half(pts):
    """Parte la polilinea por la mitad de su longitud."""
    segs = list(zip(pts, pts[1:]))
    half = sum(math.dist(a, b) for a, b in segs) / 2
    first = [pts[0]]
    for i, (a, b) in enumerate(segs):
        d = math.dist(a, b)
        if half <= d:
            mid = (a[0] + (b[0] - a[0]) * half / d, a[1] + (b[1] - a[1]) * half / d)
            return first + [mid], [mid] + pts[i + 1:]
        half -= d
        first.append(b)
    raise AssertionError("polilinea vacia")


def path(pts, optional, color):
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    dash = ' stroke-dasharray="7 5"' if optional else ""
    out.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.6"{dash}/>')


def end_marks(p, nxt, card, uid, color):
    """Pata de gallo (muchos) y barra UID en el extremo p; nxt es el punto siguiente."""
    dx, dy = nxt[0] - p[0], nxt[1] - p[1]
    n = math.hypot(dx, dy)
    ux, uy = dx / n, dy / n      # hacia afuera de la entidad
    px, py = -uy, ux             # perpendicular

    def seg(a, b):
        out.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" '
                   f'stroke="{color}" stroke-width="1.6"/>')
    if card == "many":
        tip = (p[0] + ux * 15, p[1] + uy * 15)
        seg(tip, (p[0] + px * 8, p[1] + py * 8))
        seg(tip, (p[0] - px * 8, p[1] - py * 8))
    if uid:
        c = (p[0] + ux * 21, p[1] + uy * 21)
        seg((c[0] + px * 9, c[1] + py * 9), (c[0] - px * 9, c[1] - py * 9))


def relation(pts, a, b, cross):
    color = CROSS if cross else INK
    first, second = split_at_half(pts)
    path(first, a[0] == "may", color)
    path(second, b[0] == "may", color)
    end_marks(pts[0], pts[1], a[1], a[2], color)
    end_marks(pts[-1], pts[-2], b[1], b[2], color)
    for e in (a, b):
        text(e[4], e[5], e[3], 11, anchor=e[6], fill=color, style="italic")


def legend():
    y = 882
    text(36, y, "Notación de Barker", 13, weight="bold")
    text(36, y + 22, "#  identificador único     *  obligatorio     o  opcional     "
                     "[ ]  atributo multivaluado", 12)
    x = 36
    for dash, label in (("", "debe (obligatoria)"), (' stroke-dasharray="7 5"', "puede (opcional)")):
        out.append(f'<line x1="{x}" y1="{y + 42}" x2="{x + 46}" y2="{y + 42}" stroke="{INK}" '
                   f'stroke-width="1.6"{dash}/>')
        text(x + 54, y + 46, label, 12)
        x += 200
    relation([(x, y + 42), (x + 46, y + 42)], ("must", "one", False, "", 0, 0, "start"),
             ("must", "many", False, "", 0, 0, "start"), False)
    text(x + 54, y + 46, "muchos", 12)
    x += 130
    relation([(x, y + 42), (x + 46, y + 42)], ("must", "one", False, "", 0, 0, "start"),
             ("must", "many", True, "", 0, 0, "start"), False)
    text(x + 54, y + 46, "la relación forma parte del identificador", 12)
    x += 310
    out.append(f'<rect x="{x}" y="{y + 32}" width="40" height="20" rx="6" fill="#fff" '
               f'stroke="{INK}" stroke-width="1.4"/>')
    text(x + 48, y + 46, "caja interna = subtipo", 12)
    x += 200
    out.append(f'<line x1="{x}" y1="{y + 42}" x2="{x + 46}" y2="{y + 42}" stroke="{CROSS}" '
               f'stroke-width="1.6"/>')
    text(x + 54, y + 46, "referencia entre bases de datos, verificada por la aplicación", 12,
         fill=CROSS)


out.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" '
           f'height="{H}" font-family="Segoe UI, Arial, sans-serif">')
out.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
out.append('<rect x="20" y="20" width="577" height="832" rx="10" fill="#eff6ff" stroke="#93c5fd"/>')
out.append('<rect x="603" y="20" width="1097" height="832" rx="10" fill="#f0fdf4" stroke="#86efac"/>')
text(36, 48, "PostgreSQL: modelo relacional suministrado", 15, weight="bold", fill="#1d4ed8")
text(1684, 48, "MongoDB: catálogo, Mi lista, actividad y administradores", 15, anchor="end",
     weight="bold", fill="#15803d")
for name, spec in ENTITIES.items():
    entity(name, *spec)
for rel in RELATIONS:
    relation(*rel)
legend()
out.append("</svg>")

target = Path(__file__).with_name("mer-barker.svg")
target.write_text("\n".join(out), encoding="utf-8")
print("escrito", target.name, f"({len(ENTITIES)} entidades, {len(RELATIONS)} relaciones)")

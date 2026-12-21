#!/usr/bin/env python3
"""Versión EDITABLE de la presentación, para quien no usa LaTeX ni org-mode.

Lee T8_presentacion.org y crea T8_presentacion_editable.pptx (PowerPoint, LibreOffice,
Google Slides) y T8_presentacion_editable.odp (LibreOffice).  Títulos, viñetas, recuadros,
tablas, fórmulas (como texto) y notas del orador se pueden modificar; las figuras son
imágenes (g/*.png).  Numeración de diapositivas igual que en el PDF, porque la guía y las
notas las citan (D30...).

Uso:  sh T8_editable.sh            (prepara lo necesario y llama a este programa)
      T8_editable.py [--sobrescribir]
No sobrescribe una versión que ya exista, por si alguien la ha retocado a mano."""
import math
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

RAIZ = pathlib.Path(__file__).resolve().parent
ORG, TABLAS, NOTAS = RAIZ/"T8_presentacion.org", RAIZ/"T8_tablas.tex", RAIZ/"T8_notas.tex"
SALIDA = RAIZ/"T8_presentacion_editable.pptx"

ROJO, AZUL, TINTA = RGBColor(0x99, 0, 0), RGBColor(0, 0, 0x99), RGBColor(0x22, 0x22, 0x22)
FONDO_CAJA, BORDE_HUECO = RGBColor(0xF5, 0xF5, 0xFF), "A6A6A6"
FUENTE = "Arial"
# Cuerpo de letra, en puntos, para cada tamaño de LaTeX (diapositiva de 10 x 7,5 pulgadas)
CUERPO = {"normalsize": 23, "small": 21, "footnotesize": 18.5, "scriptsize": 16.5, "tiny": 12}
IZQ, ANCHO, ARRIBA, ABAJO = 0.45, 9.1, 1.22, 7.12      # zona de contenido, en pulgadas
SEP = 0.17                                              # separación entre bloques


# ---------------------------------------------------------------- texto y fórmulas
def grupo(s, i):
    """s[i] es '{': devuelve (contenido, posición siguiente a la llave de cierre)."""
    n, j = 0, i
    while j < len(s):
        if s[j] == "\\":
            j += 2
            continue
        if s[j] == "{":
            n += 1
        elif s[j] == "}":
            n -= 1
            if n == 0:
                return s[i + 1:j], j + 1
        j += 1
    raise ValueError("llaves sin cerrar: " + s[i:i + 60])


SIMB = {"lambda": "λ", "times": " × ", "neq": " ≠ ", "approx": " ≈ ", "cdots": "⋯", "cdot": "·", "ln": "ln ",
        "Pr": "Pr", "qquad": "      ", "quad": "    ", "left": "", "right": "", "cap": "∩", "geq": " ≥ ", "leq": " ≤ "}


def mates(s, est):
    """Fórmula LaTeX -> lista de (texto, estilo), con subíndices y superíndices de verdad."""
    r, i, hondo = [], 0, est.get("sub") or est.get("sup")

    def pon(t, **k):
        r.append((t, {**est, **k}))

    def ultimo():
        for t, _ in reversed(r):
            if t.strip():
                return t.strip()[-1]
        return ""
    while i < len(s):
        c = s[i]
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+)", s[i:])
            if not m:                                   # \% \, \; ...
                pon({"%": " %", ",": "", ";": " "}.get(s[i + 1], s[i + 1]))
                i += 2
                continue
            o, i = m.group(1), i + m.end()
            while i < len(s) and s[i] == " ":
                i += 1
            if o in ("text", "mathrm", "textbf", "emph"):
                t, i = grupo(s, i)
                r.extend(texto(t, est, "tex"))
            elif o in ("frac", "tfrac"):
                a, i = grupo(s, i)
                b, i = grupo(s, i)
                simple = all(len(x) < 4 or re.fullmatch(r"\\text\{[^}]*\}", x) for x in (a, b))
                r.extend(mates(a, est) if simple else [("(", est)] + mates(a, est) + [(")", est)])
                pon("/")
                r.extend(mates(b, est) if simple else [("(", est)] + mates(b, est) + [(")", est)])
            elif o in SIMB:
                pon(SIMB[o], **({"i": True} if o == "lambda" else {}))
            continue
        if c in "_^":
            if s[i + 1] == "{":
                t, i = grupo(s, i + 1)
            elif s[i + 1] == "\\":
                m = re.match(r"\\[A-Za-z]+", s[i + 1:])
                t, i = m.group(0), i + 1 + m.end()
            else:
                t, i = s[i + 1], i + 2
            if hondo:                                   # índice dentro de otro índice: cifras pequeñas
                r.extend((x.translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")), e) for x, e in mates(t, est))
            else:
                r.extend(mates(t, {**est, "sub" if c == "_" else "sup": True}))
            continue
        if c == "{":                                    # {,} y otros grupos
            t, i = grupo(s, i)
            r.extend(mates(t, est))
            continue
        if c in "=<>":
            pon(c if hondo else f" {c} ")
        elif c in "+-":
            binario = ultimo() not in ("", "(", "=", "≈", "×", "/", "[") and not hondo
            signo = "−" if c == "-" else "+"
            pon(f" {signo} " if binario else signo)
        elif c == " ":
            pass
        elif c == "~":
            pon(" ")
        elif c.isalpha():
            pon(c, i=True)
        else:
            pon(c + (" " if c in ",;" and i + 1 < len(s) and s[i + 1] == " " else ""))
        i += 1
    return r


ORDEN_ESTILO = {"textbf": "b", "emph": "i", "alert": "red", "textit": "i", "texttt": "mono"}
TAMANOS = ("normalsize", "small", "footnotesize", "scriptsize", "tiny")


def texto(s, est=None, modo="org"):
    """Texto de org o de LaTeX -> lista de (texto, estilo)."""
    est, r, i, buf = est or {}, [], 0, []

    def vacia():
        if buf:
            r.append(("".join(buf), est))
            buf.clear()
    s = re.sub(r"@@latex:.*?@@\s*", "", s)
    while i < len(s):
        c, ant = s[i], s[i - 1] if i else " "
        if c == "$":
            j = s.index("$", i + 1)
            vacia()
            f = mates(s[i + 1:j], est)
            if len(plano(f)) < 30:              # espacios duros: la fórmula no se parte
                f = [(t.replace(" ", "\u00a0"), e) for t, e in f]
            r.extend(f)
            i = j + 1
            continue
        if c == "\\":
            m = re.match(r"\\([A-Za-z]+)", s[i:])
            if not m:
                if s[i + 1] == "\\":
                    buf.append("\n")
                else:
                    buf.append(s[i + 1])
                i += 2
                continue
            o, i = m.group(1), i + m.end()
            if o in ORDEN_ESTILO and i < len(s) and s[i] == "{":
                t, i = grupo(s, i)
                vacia()
                r.extend(texto(t, {**est, ORDEN_ESTILO[o]: True}, modo))
            elif o == "hueco":
                _, i = grupo(s, i)
                buf.append("__________")
            elif o == "ldots":
                buf.append("…")
                i += 2 if s[i:i + 2] == "{}" else 0
            elif o in ("quad", "qquad"):
                buf.append("    ")
            elif o in TAMANOS or o in ("par", "noindent"):
                while i < len(s) and s[i] == " ":
                    i += 1
            continue
        if modo == "org" and c in "*/=~" and re.match(r"[\s(«“¿¡\-\"]", ant) and i + 1 < len(s) and not s[i + 1].isspace():
            m = re.match(re.escape(c) + r"(.+?)(?<!\s)" + re.escape(c) + r"(?=[\s.,;:!?)»”\-\"…]|$)", s[i:], re.S)
            if m:
                vacia()
                if c in "=~":
                    r.append((m.group(1), {**est, "mono": True}))
                else:
                    r.extend(texto(m.group(1), {**est, "red" if c == "*" else "i": True}, modo))
                i += m.end()
                continue
        if modo == "tex" and c in "{}":
            i += 1
            continue
        if s[i:i + 2] == "--" and s[i:i + 3] != "---":
            buf.append("–")
            i += 2
            continue
        buf.append(c)
        i += 1
    vacia()
    return r


def plano(runs):
    return "".join(t for t, _ in runs)


# ---------------------------------------------------------------- tablas
MACROS = {}


def lee_macros():
    t = re.sub(r"(?<!\\)%[^\n]*\n\s*", "", TABLAS.read_text(encoding="utf-8"))
    for m in re.finditer(r"\\newcommand\{\\(plantilla\w+|dosfilas\w*|filagrupo)\}(?:\[(\d)\])?", t):
        cuerpo, _ = grupo(t, m.end())
        MACROS[m.group(1)] = (int(m.group(2) or 0), cuerpo)


def expande(s):
    while True:
        m = re.search(r"\\(" + "|".join(sorted(MACROS, key=len, reverse=True)) + r")(?![A-Za-z])", s)
        if not m:
            return s
        n, cuerpo = MACROS[m.group(1)]
        i = m.end()
        for k in range(1, n + 1):
            a, i = grupo(s, i)
            cuerpo = cuerpo.replace(f"#{k}", a)
        s = s[:m.start()] + cuerpo + s[i:]


def parte(s, sep):
    """Divide por & o por \\\\ fuera de llaves."""
    trozos, n, ini, i = [], 0, 0, 0
    while i < len(s):
        if s[i] == "\\":
            if sep == "\\\\" and s[i + 1:i + 2] == "\\" and n == 0:
                trozos.append(s[ini:i])
                i += 2
                m = re.match(r"\[[^\]]*\]", s[i:])
                i += m.end() if m else 0
                ini = i
                continue
            i += 2
            continue
        n += (s[i] == "{") - (s[i] == "}")
        if sep == "&" and s[i] == "&" and n == 0:
            trozos.append(s[ini:i])
            ini = i + 1
        i += 1
    return trozos + [s[ini:]]


def columnas(spec):
    """Especificación de columnas de LaTeX -> [(alineación, ancho en cm o None)]."""
    r, i = [], 0
    while i < len(spec):
        c = spec[i]
        if c in "@>":
            _, i = grupo(spec, i + 1)
            continue
        if c == "p":
            a, i = grupo(spec, i + 1)
            r.append(("l", float(a.replace("cm", ""))))
            continue
        if c in "lcr":
            r.append((c, None))
        i += 1
    return r


class Tabla:
    """filas: lista de listas de celdas {runs, tipo, dos, abarca}; tipo: '', 'hueco' o 'dato'."""

    def __init__(self, filas, cols, cab, gruesas=(), titulo=None):
        self.filas, self.cols, self.cab, self.gruesas, self.titulo = filas, cols, cab, set(gruesas), titulo


def celda(t):
    t = t.strip()
    c = {"runs": [], "tipo": "", "dos": False, "abarca": 1, "al": None}
    m = re.match(r"\\(hueco|huecodos|relleno|multicolumn)(?=\{)", t)
    if not m:
        c["runs"] = texto(t, {}, "tex")
        return c
    a, i = grupo(t, m.end())
    if m.group(1) in ("hueco", "huecodos"):
        c.update(tipo="hueco", dos=m.group(1) == "huecodos")
    elif m.group(1) == "relleno":
        c.update(tipo="dato", runs=texto(grupo(t, i)[0], {}, "tex"))
    else:
        al, i = grupo(t, i)
        c.update(abarca=int(a), al=columnas(al)[0][0], runs=texto(grupo(t, i)[0], {}, "tex"))
    return c


def tabla_tex(t):
    spec, i = grupo(t, t.index("{", t.index("tabular}") + 7))
    cuerpo = t[i:t.rindex("\\end{tabular}")]
    filas, cab, gruesas, pend = [], 0, [], False
    for f in parte(cuerpo, "\\\\"):
        reglas = re.findall(r"\\(toprule|midrule|bottomrule|fina|gruesa)", f)
        f = re.sub(r"\\(toprule|midrule|bottomrule|fina|gruesa)", "", f).strip()
        if "midrule" in reglas and not cab:
            cab = len(filas)
        if "gruesa" in reglas:
            pend = True
        if not f:
            continue
        if pend:
            gruesas.append(len(filas))
            pend = False
        filas.append([celda(c) for c in parte(f, "&")])
    return Tabla(filas, columnas(spec), cab or 1, gruesas)


def tabla_org(lineas, alin, titulo):
    filas = [[{"runs": texto(c.strip()), "tipo": "", "dos": False, "abarca": 1, "al": None}
              for c in re.split(r"\|(?![^$]*\|T)", ln.strip().strip("|"))] for ln in lineas if not ln.startswith("|-")]
    cols = columnas(alin) if alin else [("l", None)] * len(filas[0])
    return Tabla(filas, cols, 1, (), titulo)


# ---------------------------------------------------------------- lectura del org
def lista_org(lineas):
    items, num = [], bool(re.match(r"\d+\.", lineas[0]))
    for ln in lineas:
        m = re.match(r"(?:-|\d+\.)\s+(.*)", ln)
        if m:
            items.append(m.group(1))
        else:
            items[-1] += " " + ln.strip()
    return {"tipo": "lista", "num": num, "items": [texto(x) for x in items]}


def bloques_tex(t, tam):
    """Bloque '#+begin_export latex' -> bloques."""
    t = re.sub(r"(?<!\\)%[^\n]*\n\s*", "", t + "\n")
    m = re.search(r"\\begin\{columns\}.*?\n(.*?)\\end\{columns\}", t, re.S)
    if m:
        cols = re.findall(r"\\begin\{column\}\{[^}]*\}(.*?)\\end\{column\}", m.group(1), re.S)
        return (bloques_tex(t[:m.start()], tam) + [{"tipo": "columnas", "cols": [bloques_tex(c, "footnotesize") for c in cols]}]
                + (bloques_tex(t[m.end():], tam) if t[m.end():].strip() else []))
    for p in (r"\\vspace\*?\{[^}]*\}", r"\\setlength\{[^}]*\}\{[^}]*\}", r"\\renewcommand\{[^}]*\}\{[^}]*\}",
              r"\\makebox\[\\textwidth\]\[c\]", r"\\(begin|end)\{center\}"):
        t = re.sub(p, "", t)
    t = re.sub(r"\\fontsize\{[^}]*\}\{[^}]*\}\\selectfont", r"\\scriptsize ", t)
    t, atomos = expande(t), []

    def atomo(b):
        atomos.append(b)
        return f"\\par\x00{len(atomos) - 1}\x00\\par "
    t = re.sub(r"\\includegraphics\[width=([\d.]*)\\textwidth\]\{\./g/([^}]*)\}",
               lambda m: atomo({"tipo": "imagen", "f": m.group(2), "w": float(m.group(1))}), t)
    while "\\begin{tabular}" in t:
        i = t.index("\\begin{tabular}")
        j = t.index("\\end{tabular}", i) + len("\\end{tabular}")
        tam_t = "scriptsize" if "\\scriptsize" in t[max(0, i - 40):i] else "footnotesize"
        t = t[:i] + atomo({"tipo": "tabla", "t": tabla_tex(t[i:j]), "tam": tam_t}) + t[j:]
    t = re.sub(r"\\\[(.*?)\\\]", lambda m: atomo({"tipo": "formula", "runs": formula(m.group(1)), "tam": tam}), t, flags=re.S)
    r, local, hondo = [], None, 0
    for p in re.split(r"\\par(?![A-Za-z])|\n\s*\n", t):
        a = re.search("\x00(\\d+)\x00", p)
        if a:
            b = atomos[int(a.group(1))]
            r.append({**b, "tam": tam} if b["tipo"] == "formula" else b)
            continue
        p = " ".join(p.split())
        m = re.match(r"(\{?)\s*\\(%s)\b" % "|".join(TAMANOS), p)
        este = local or tam
        if m:
            este = m.group(2)
            if not m.group(1):
                tam = este
            elif p.count("{") > p.count("}"):   # el grupo sigue en los párrafos siguientes
                local, hondo = este, 0
        if local:
            hondo += p.count("{") - p.count("}")
            if hondo <= 0:
                local = None
        limpio = re.sub(r"\\(%s)\b\s*" % "|".join(TAMANOS), "", p)
        if re.sub(r"[{}\s]", "", limpio):
            if limpio.count("{") != limpio.count("}"):
                limpio = limpio[1:] if limpio.startswith("{") else limpio[:limpio.rindex("}")] if "}" in limpio else limpio
            r.append({"tipo": "parrafo", "runs": texto(limpio, {}, "tex"), "tam": este})
    return r


def formula(s):
    s = " ".join(s.split()).replace("\\scriptsize", "")
    r = mates(s, {})
    if ancho_texto(r, CUERPO["footnotesize"]) > ANCHO - .3:      # larga: salto de línea en el hueco (\quad)
        r = [("\n", e) if t.strip() == "" and len(t) >= 4 else (t, e) for t, e in r]
    return r


def bloques_org(lineas, tam="normalsize"):
    r, i, alin, ancho, titulo = [], 0, None, .9, None
    while i < len(lineas):
        ln = lineas[i].rstrip()
        baja = ln.strip().lower()
        if not baja or baja in ("\\bigskip", "\\vfill") or baja.startswith("\\vspace"):
            i += 1
        elif ln.strip().lstrip("\\") in TAMANOS:
            tam = ln.strip().lstrip("\\")
            i += 1
        elif baja == ":properties:":
            while lineas[i].strip().lower() != ":end:":
                i += 1
            i += 1
        elif baja.startswith("#+attr_latex:"):
            m = re.search(r":align (.*?)(?= :placement| :booktabs|$)", ln)
            alin = m.group(1) if m else alin
            m = re.search(r":width ([\d.]*)\\textwidth", ln)
            ancho = float(m.group(1) or 1) if m else ancho
            i += 1
        elif baja.startswith("#+caption:"):
            titulo = ln.split(":", 1)[1].strip()
            i += 1
        elif baja.startswith("#+beamer: \\tableofcontents"):
            r.append({"tipo": "indice"})
            i += 1
        elif baja.startswith("#+begin_export latex") or baja.startswith("#+begin_tcolorbox"):
            fin = baja.split()[0].replace("begin", "end")
            j = next(k for k in range(i, len(lineas)) if lineas[k].strip().lower().startswith(fin))
            dentro = lineas[i + 1:j]
            r += (bloques_tex("\n".join(dentro), tam) if "export" in baja
                  else [{"tipo": "caja", "b": bloques_org(dentro, tam)}])
            i = j + 1
        elif ln.startswith("[[./g/"):
            r.append({"tipo": "imagen", "f": ln[6:-2], "w": ancho})
            i += 1
        elif ln.startswith("|"):
            j = i
            while j < len(lineas) and lineas[j].startswith("|"):
                j += 1
            r.append({"tipo": "tabla", "t": tabla_org(lineas[i:j], alin, titulo), "tam": tam})
            i, alin, titulo = j, None, None
        elif re.match(r"(-|\d+\.)\s", ln):
            j = i + 1
            while j < len(lineas) and (re.match(r"(-|\d+\.)\s", lineas[j]) or lineas[j].startswith("  ")):
                j += 1
            crudo = "\n".join(lineas[i:j])
            for k, x in enumerate(re.split(r"\s*\\\[(.*?)\\\]\n?", crudo, flags=re.S)):
                if x.strip():
                    r.append({"tipo": "formula", "runs": formula(x), "tam": tam} if k % 2
                             else {**lista_org(x.strip().split("\n")), "tam": tam})
            i = j
        else:
            j = i
            while j < len(lineas) and lineas[j].strip() and not re.match(r"(#\+|\||\[\[|- |\d+\. )", lineas[j]):
                j += 1
            j = max(j, i + 1)
            p = " ".join(x.strip() for x in lineas[i:j])
            m = re.match(r"\\(%s)\b\s*" % "|".join(TAMANOS), p)
            este = m.group(1) if m else tam
            r.append({"tipo": "parrafo", "runs": texto(p[m.end():] if m else p), "tam": este})
            i = j
    return r


def lee_org():
    """[(clase, título, bloques, notas)]: portada, portadillas y diapositivas, en el orden del PDF."""
    t = ORG.read_text(encoding="utf-8")
    meta = dict(re.findall(r"(?m)^#\+(TITLE|DATE):[ \t]*(.*)$", t))
    pags = [("portada", meta["TITLE"], [meta["DATE"]], [])]
    nsec = 0
    secc = notas_seccion()
    for p in re.split(r"(?m)^(?=\*{1,2} )", t)[1:]:
        cab, _, cuerpo = p.partition("\n")
        titulo = re.sub(r"@@latex:.*?@@\s*", "", cab).lstrip("* ").strip()
        if cab.startswith("* "):
            pags.append(("seccion", titulo, [], secc[nsec]))
            nsec += 1
            continue
        m = re.search(r"(?s)#\+begin_notes\n(.*?)#\+end_notes", cuerpo)
        notas = lista_org(m.group(1).strip().split("\n"))["items"] if m else []
        notas = [x for x in notas if not plano(x).startswith("Detalle técnico")]      # avisos solo para LaTeX
        cuerpo = re.sub(r"(?s)#\+begin_notes\n.*?#\+end_notes", "", cuerpo)
        lineas = [x for x in cuerpo.split("\n") if not re.match(r"# ", x)]
        pags.append(("normal", titulo, bloques_org(lineas), notas))
    return pags


def notas_seccion():
    t = NOTAS.read_text(encoding="utf-8")
    return [[texto(" ".join(x.split()), {}, "tex") for x in re.split(r"\\item\s", b)[1:]]
            for b in re.findall(r"\\gdef\\notastexto\{\\begin\{itemize\}(.*?)\\end\{itemize\}\}", t, re.S)]


# ---------------------------------------------------------------- estimación de alturas
def ancho_texto(runs, pt):
    """Ancho aproximado, en pulgadas (Arial)."""
    n = 0
    for t, e in runs:
        k = .66 if e.get("sub") or e.get("sup") else 1
        n += k * sum(.28 if c in " \u00a0.,;:il|()[]'!-" else .72 if c.isupper() or c in "mw%×=+−≈≠" else .53 for c in t)
    return n * pt / 72


def lineas_de(runs, pt, w):
    """Líneas que ocupa un texto en un ancho w: reparte las palabras como el programa de presentaciones."""
    total = 0
    trozos = [[]]
    for t, e in runs:
        for k, x in enumerate(t.split("\n")):
            if k:
                trozos.append([])
            trozos[-1].append((x, e))
    for renglon in trozos:
        palabras, nueva = [], True
        for t, e in renglon:
            for x in re.split("( +)", t):
                if not x:
                    continue
                if x.isspace():
                    nueva = True
                elif nueva or not palabras:
                    palabras.append(ancho_texto([(x, e)], pt))
                    nueva = False
                else:
                    palabras[-1] += ancho_texto([(x, e)], pt)
        n, usado, hueco = 1, 0.0, .28 * pt / 72
        for a in palabras:
            a *= 1.03
            if usado and usado + hueco + a > w:
                n, usado = n + 1, a
            else:
                usado += (hueco if usado else 0) + a
        total += n
    return total


def anchos_tabla(t, pt, disponible):
    """Anchos de columna, en pulgadas."""
    n = len(t.cols)
    w, minimo, corto = [0.0] * n, [.5] * n, [.5] * n
    for f in t.filas:
        k = 0
        for c in f:
            if c["abarca"] == 1 and k < n:
                pide = .62 if c["tipo"] == "hueco" else ancho_texto(c["runs"], pt) * 1.06 + .2
                if t.cols[k][1]:
                    pide = t.cols[k][1] / 2.54 * 2.15
                palabras = plano(c["runs"]).split() or [""]
                minimo[k] = max(minimo[k], max(ancho_texto([(x, {})], pt) for x in palabras) * 1.12 + .16)
                if len(plano(c["runs"])) <= 15:
                    corto[k] = max(corto[k], ancho_texto(c["runs"], pt) * 1.08 + .17)
                w[k] = max(w[k], pide, minimo[k])
            k += c["abarca"]
    total = sum(w)
    sin_partir = [max(a, b) for a, b in zip(minimo, corto)]
    if sum(sin_partir) <= disponible:
        minimo = sin_partir
        w = [max(a, b) for a, b in zip(w, minimo)]
        total = sum(w)
    if total > disponible:                      # se encogen las que tienen margen, sin partir palabras
        margen = [w[i] - minimo[i] for i in range(n)]
        parte_ = min(1, (total - disponible) / (sum(margen) or 1))
        w = [w[i] - margen[i] * parte_ for i in range(n)]
    return w


def alturas_tabla(t, pt, w):
    r = []
    for f in t.filas:
        k, h = 0, 1
        for c in f:
            ancho = sum(w[k:k + c["abarca"]]) - .16
            h = max(h, lineas_de(c["runs"], pt, max(ancho, .3)))
            k += c["abarca"]
        r.append(h * pt * 1.2 / 72 + .085)
    return r


def altura(b, s, w=ANCHO):
    """Altura estimada de un bloque con la letra a escala s."""
    pt = CUERPO.get(b.get("tam", "normalsize"), 20) * s
    if b["tipo"] in ("parrafo", "formula"):
        return lineas_de(b["runs"], pt, w - .1) * pt * 1.2 / 72 + .06
    if b["tipo"] == "lista":
        return sum(lineas_de(x, pt, w - .5) * pt * 1.2 / 72 + pt * .32 / 72 for x in b["items"]) + .06
    if b["tipo"] == "indice":
        return 3.6
    if b["tipo"] == "caja":
        return sum(altura(x, s, w - .3) for x in b["b"]) + .22
    if b["tipo"] == "tabla":
        t = b["t"]
        return sum(alturas_tabla(t, pt, anchos_tabla(t, pt, w))) + (.38 if t.titulo else 0)
    if b["tipo"] == "columnas":
        return max(sum(altura(x, s, w/2 - .15) + SEP for x in c) for c in b["cols"])
    raise ValueError(b["tipo"])


# ---------------------------------------------------------------- escritura
def color(el, hexa):
    etree.SubElement(etree.SubElement(el, qn("a:solidFill")), qn("a:srgbClr")).set("val", hexa)


def escribe(par, runs, pt, base=None, negrita=False):
    for t, e in runs:
        if t == "\n":
            par.add_line_break()
            continue
        if not t:
            continue
        r = par.add_run()
        r.text = t
        f = r.font
        r._r.get_or_add_rPr().set("lang", "es-ES")
        f.size = Pt(round(pt, 1))
        f.name = "Courier New" if e.get("mono") else None
        f.italic = True if e.get("i") else None
        f.bold = True if e.get("b") or negrita else None
        f.color.rgb = ROJO if e.get("red") else base or TINTA
        if e.get("sub") or e.get("sup"):
            r._r.get_or_add_rPr().set("baseline", "-25000" if e.get("sub") else "30000")


def vineta(par, pt, num=False):
    pPr = par._p.get_or_add_pPr()
    sangria = Pt(pt * (1.45 if num else 1.1))
    pPr.set("marL", str(sangria))
    pPr.set("indent", str(-sangria))
    c = etree.SubElement(pPr, qn("a:buClr"))
    etree.SubElement(c, qn("a:srgbClr")).set("val", "000099")
    if num:
        f = etree.SubElement(pPr, qn("a:buFont"))
        f.set("typeface", "+mj-lt")
        etree.SubElement(pPr, qn("a:buAutoNum")).set("type", "arabicPeriod")
    else:
        f = etree.SubElement(pPr, qn("a:buFont"))
        f.set("typeface", "Arial")
        etree.SubElement(pPr, qn("a:buChar")).set("char", "•")


def rellena(tf, bloques, s):
    """Escribe párrafos, fórmulas y listas en un marco de texto."""
    primero = True
    for b in bloques:
        pt = CUERPO.get(b.get("tam", "normalsize"), 20) * s
        for x in b["items"] if b["tipo"] == "lista" else [b["runs"]]:
            p = tf.paragraphs[0] if primero else tf.add_paragraph()
            primero = False
            if b["tipo"] == "lista":
                p.space_after = Pt(pt * .32)
                vineta(p, pt, b["num"])
            else:
                p._p.get_or_add_pPr().set("marL", "0")
                p._p.get_or_add_pPr().set("indent", "0")
                etree.SubElement(p._p.get_or_add_pPr(), qn("a:buNone"))
                p.space_after = Pt(3)
            p.alignment = PP_ALIGN.CENTER if b["tipo"] == "formula" else PP_ALIGN.LEFT
            escribe(p, x, pt)


def marco(sh, m=.05):
    tf = sh.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(m)
    tf.margin_top = tf.margin_bottom = Inches(.03)
    tf.vertical_anchor = MSO_ANCHOR.TOP
    return tf


def borde(tcPr, lado, hexa, pt):
    ln = etree.SubElement(tcPr, qn(f"a:{lado}"))
    if hexa is None:
        ln.set("w", "0")
        etree.SubElement(ln, qn("a:noFill"))
    else:
        ln.set("w", str(int(pt * 12700)))
        color(ln, hexa)


def pon_tabla(sl, b, s, x, y, w):
    t = b["t"]
    pt = CUERPO[b["tam"]] * s
    if t.titulo:
        tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(.34))
        p = marco(tb).paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        escribe(p, texto(t.titulo), pt)
        y += .38
    anchos = anchos_tabla(t, pt, w)
    altos = alturas_tabla(t, pt, anchos)
    nf, nc = len(t.filas), len(t.cols)
    gf = sl.shapes.add_table(nf, nc, Inches(x + (w - sum(anchos))/2), Inches(y), Inches(sum(anchos)), Inches(sum(altos)))
    tb = gf.table
    tblPr = tb._tbl.tblPr
    for a in ("firstRow", "bandRow"):
        tblPr.set(a, "0")
    tblPr.find(qn("a:tableStyleId")).text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"    # sin estilo ni cuadrícula
    for i, a in enumerate(anchos):
        tb.columns[i].width = Inches(a)
    for i, a in enumerate(altos):
        tb.rows[i].height = Inches(a)
    for i, f in enumerate(t.filas):
        k = 0
        for c in f:
            if k >= nc:
                break
            ce = tb.cell(i, k)
            if c["dos"] and i + 1 < nf:
                ce.merge(tb.cell(i + 1, k))
            elif c["abarca"] > 1:
                ce.merge(tb.cell(i, min(nc, k + c["abarca"]) - 1))
            ce.margin_left = ce.margin_right = Inches(.07)
            ce.margin_top = ce.margin_bottom = Inches(.03)
            ce.vertical_anchor = MSO_ANCHOR.TOP if any(a for _, a in t.cols) else MSO_ANCHOR.MIDDLE
            p = ce.text_frame.paragraphs[0]
            al = "c" if c["tipo"] else c["al"] or t.cols[k][0]
            p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[al]
            escribe(p, c["runs"], pt, negrita=i < t.cab)
            if not c["runs"]:
                p.font.size = Pt(round(pt, 1))
            k += c["abarca"]
    for i in range(nf):                         # bordes: se ponen a todas las celdas, también las combinadas
        for k in range(nc):
            tcPr = tb.cell(i, k)._tc.get_or_add_tcPr()
            c = t.filas[i][k] if k < len(t.filas[i]) and not any(x["abarca"] > 1 for x in t.filas[i][:k]) else None
            dos_arriba = i > 0 and k < len(t.filas[i - 1]) and t.filas[i - 1][k]["dos"]
            casilla = (c and c["tipo"]) or dos_arriba
            arriba = ("000000", 1.5) if i == 0 else ("000000", 1) if i == t.cab or i in t.gruesas else \
                (None, 0) if i < t.cab else ("BFBFBF", .5)
            abajo = ("000000", 1.5) if i == nf - 1 else ("000000", 1) if i + 1 == t.cab or i + 1 in t.gruesas else \
                (None, 0) if i + 1 < t.cab else ("BFBFBF", .5)
            if casilla:
                for l in ("lnL", "lnR"):
                    borde(tcPr, l, BORDE_HUECO, .75)
                borde(tcPr, "lnT", *(arriba if arriba[0] == "000000" else (BORDE_HUECO, .75)))
                borde(tcPr, "lnB", *(abajo if abajo[0] == "000000" else (BORDE_HUECO, .75)))
            else:
                borde(tcPr, "lnL", None, 0)
                borde(tcPr, "lnR", None, 0)
                borde(tcPr, "lnT", *arriba)
                borde(tcPr, "lnB", *abajo)
            if dos_arriba or (c and c["tipo"] == "hueco"):
                color(tcPr, "F5F5FF")
            else:
                etree.SubElement(tcPr, qn("a:noFill"))
    return y + sum(altos)


def pon_bloque(sl, b, s, x, y, w, cuerpo=None):
    """Coloca un bloque y devuelve la y siguiente.  cuerpo: marcador de contenido que se aprovecha."""
    if b["tipo"] == "tabla":
        return pon_tabla(sl, b, s, x, y, w)
    if b["tipo"] == "columnas":
        fin = y
        for k, c in enumerate(b["cols"]):
            yy = y
            for z in c:
                yy = pon_bloque(sl, z, s, x + k*(w/2 + .1), yy, w/2 - .1) + SEP
            fin = max(fin, yy)
        return fin - SEP
    h = altura(b, s, w)
    if b["tipo"] == "caja":
        sh = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        sh.adjustments[0] = min(.08, .08/h)
        sh.fill.solid()
        sh.fill.fore_color.rgb = FONDO_CAJA
        sh.line.color.rgb = AZUL
        sh.line.width = Pt(.75)
        sh.shadow.inherit = False
        tf = marco(sh, .14)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        rellena(tf, b["b"], s)
        return y + h
    if cuerpo is not None:
        sh = cuerpo
        sh.left, sh.top, sh.width, sh.height = Inches(x), Inches(y), Inches(w), Inches(h)
    else:
        sh = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    rellena(marco(sh), [b], s)
    return y + h


def numero(sl):
    """Copia en la diapositiva el marcador del número de página."""
    for sh in sl.slide_layout.placeholders:
        if sh.placeholder_format.type is not None and "SLIDE_NUMBER" in str(sh.placeholder_format.type):
            el = parse_xml(etree.tostring(sh._element))
            el.nvSpPr.cNvPr.set("id", str(max(int(x) for x in sl.shapes._spTree.xpath("//@id") if x.isdigit()) + 1))
            sl.shapes._spTree.append(el)


def notas(sl, items):
    if not items:
        return
    tf = sl.notes_slide.notes_text_frame
    for i, runs in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(4)
        for t, e in runs:
            if t:
                r = p.add_run()
                r.text = t
                r.font.size = Pt(11)
                r.font.bold = True if e.get("red") or e.get("b") else None
                r.font.italic = True if e.get("i") else None
                if e.get("sub") or e.get("sup"):
                    r._r.get_or_add_rPr().set("baseline", "-25000" if e.get("sub") else "30000")


def prepara_plantilla(prs):
    """Patrón: banda granate, títulos granates a la izquierda y letra Arial en todo el tema."""
    m = prs.slide_master
    tema = m.part.part_related_by(RT.THEME)
    x = tema._blob.decode("utf-8")
    x = re.sub(r'(<a:(?:major|minor)Font>\s*<a:latin typeface=")[^"]*', r"\g<1>" + FUENTE, x)
    x = re.sub(r"(<a:accent1><a:srgbClr val=\")[0-9A-F]{6}", r"\g<1>0B6FB8", x)
    x = re.sub(r"(<a:accent2><a:srgbClr val=\")[0-9A-F]{6}", r"\g<1>990000", x)
    tema._blob = x.encode("utf-8")
    ns = 'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    banda = parse_xml(
        f'<p:sp {ns}><p:nvSpPr><p:cNvPr id="900" name="Banda"/><p:cNvSpPr/><p:nvPr userDrawn="1"/></p:nvSpPr><p:spPr>'
        f'<a:xfrm><a:off x="0" y="0"/><a:ext cx="{prs.slide_width}" cy="{Inches(.2)}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:solidFill><a:srgbClr val="990000"/></a:solidFill><a:ln><a:noFill/></a:ln>'
        '</p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="es-ES"/></a:p></p:txBody></p:sp>')
    m.shapes._spTree.insert(2, banda)
    est = m._element.find(qn("p:txStyles")).find(qn("p:titleStyle")).find(qn("a:lvl1pPr"))
    est.set("algn", "l")
    d = est.find(qn("a:defRPr"))
    d.set("sz", "2800")
    for h in d.findall(qn("a:solidFill")):
        d.remove(h)
    f = etree.Element(qn("a:solidFill"))
    etree.SubElement(f, qn("a:srgbClr")).set("val", "990000")
    d.insert(0, f)
    for capa in [m] + [prs.slide_layouts[i] for i in (1, 5)]:
        for sh in capa.placeholders:
            if "TITLE" in str(sh.placeholder_format.type):
                sh.left, sh.top, sh.width, sh.height = Inches(.35), Inches(.3), Inches(9.3), Inches(.8)
                sh.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    for capa in [m] + list(prs.slide_layouts):
        for sh in capa.placeholders:
            if "SLIDE_NUMBER" in str(sh.placeholder_format.type):
                sh.left, sh.top, sh.width, sh.height = Inches(8.9), Inches(7.13), Inches(.9), Inches(.3)


def titulo(sl, t):
    sl.shapes.title.text = t
    n = ancho_texto([(t, {})], 28)
    if n > 9:
        for r in sl.shapes.title.text_frame.paragraphs[0].runs:
            r.font.size = Pt(max(20, int(28 * 9 / n)))


def diapositiva(prs, tit, bloques, secciones):
    con_lista = next((b for b in bloques if b["tipo"] == "lista"), None)
    indice = bloques and bloques[0]["tipo"] == "indice"
    sl = prs.slides.add_slide(prs.slide_layouts[1 if con_lista or indice else 5])
    titulo(sl, tit)
    cuerpo = sl.placeholders[1] if con_lista or indice else None
    if indice:
        cuerpo.left, cuerpo.top, cuerpo.width, cuerpo.height = Inches(IZQ), Inches(1.6), Inches(ANCHO), Inches(4.4)
        rellena(marco(cuerpo), [{"tipo": "lista", "num": True, "items": [texto(x) for x in secciones]}], 1)
        for p in cuerpo.text_frame.paragraphs:
            p.space_after = Pt(14)
        return sl, None
    alto = ABAJO - ARRIBA
    imagenes = [b for b in bloques if b["tipo"] == "imagen"]
    resto = [b for b in bloques if b["tipo"] != "imagen"]
    huecos = SEP * max(0, len(bloques) - 1)
    s = 1.0
    while True:                                 # la letra se reduce hasta que todo cabe
        h_texto = sum(altura(b, s) for b in resto) + huecos
        libre = alto - h_texto
        if imagenes:
            b = imagenes[0]
            from PIL import Image
            wpx, hpx = Image.open(RAIZ/"g"/(pathlib.Path(b["f"]).stem + ".png")).size
            quiere = min(b["w"], 1.02) * ANCHO * hpx / wpx
            if libre >= min(quiere, .62 * alto) or s < .72:
                h_img = min(quiere, libre)
                w_img = h_img * wpx / hpx
                break
        elif libre >= 0 or s < .5:
            break
        s -= .03
    usado = h_texto + (h_img if imagenes else 0)
    y = ARRIBA + min(.55, max(0, (alto - usado) * .3))
    if s < .62:
        print(f"  Aviso: letra pequeña ({s:.2f}) en «{tit}»")
    for b in bloques:
        if b["tipo"] == "imagen":
            im = sl.shapes.add_picture(str(RAIZ/"g"/(pathlib.Path(b["f"]).stem + ".png")),
                                       Inches(IZQ + (ANCHO - w_img)/2), Inches(y), Inches(w_img), Inches(h_img))
            im._element.nvPicPr.cNvPr.set("descr", tit)             # texto alternativo
            y += h_img + SEP
        else:
            y = pon_bloque(sl, b, s, IZQ, y, ANCHO, cuerpo if b is con_lista else None) + SEP
    return sl, s


def caja_titulo(t, y, tono):
    """Título de la portada y de las portadillas: recuadro gris, centrado."""
    t.left, t.top, t.width, t.height = Inches(.9), Inches(y), Inches(8.2), Inches(1.7)
    t.fill.solid()
    t.fill.fore_color.rgb = RGBColor(0xE4, 0xE4, 0xE4)
    t.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    for p in t.text_frame.paragraphs:
        p.alignment = PP_ALIGN.CENTER
        for r in p.runs:
            r.font.color.rgb, r.font.size = tono, Pt(30)


def main():
    odp = SALIDA.with_suffix(".odp")
    ya = [f.name for f in (SALIDA, odp) if f.exists()]
    if ya and "--sobrescribir" not in sys.argv:
        sys.exit(f"Ya existe {' y '.join(ya)}. Si nadie lo ha retocado a mano, repite con --sobrescribir.")
    abiertos = [f.name for f in (SALIDA, odp) if (RAIZ/f".~lock.{f.name}#").exists()]
    if abiertos:
        sys.exit(f"{' y '.join(abiertos)} está abierto en LibreOffice: ciérralo y repite. No se ha cambiado nada.")
    lee_macros()
    pags = lee_org()
    prs = Presentation()
    prepara_plantilla(prs)
    secciones = [t for c, t, _, _ in pags if c == "seccion"]
    sin_anexo = [t for t in secciones if not t.startswith("Anexo")]
    for clase, tit, bl, no in pags:
        if clase == "portada":
            sl = prs.slides.add_slide(prs.slide_layouts[0])
            sl.shapes.title.text = tit
            caja_titulo(sl.shapes.title, 1.9, ROJO)
            sl.placeholders[1].text = "\n".join(bl)
            for p in sl.placeholders[1].text_frame.paragraphs:
                p.font.size, p.alignment = Pt(20), PP_ALIGN.CENTER
                p.font.color.rgb = TINTA
        elif clase == "seccion":
            sl = prs.slides.add_slide(prs.slide_layouts[5])
            sl.shapes.title.text = tit
            caja_titulo(sl.shapes.title, 2.7, AZUL)
        else:
            sl, _ = diapositiva(prs, tit, bl, sin_anexo)
        if clase != "portada":
            numero(sl)
        notas(sl, no)
    prs.core_properties.title = pags[0][1]
    prs.core_properties.author = prs.core_properties.last_modified_by = ""
    prs.core_properties.language = "es-ES"
    prs.save(SALIDA)
    print(f"OK     {SALIDA.name}: {len(pags)} diapositivas")
    with tempfile.TemporaryDirectory() as tmp:  # perfil propio: funciona aunque LibreOffice esté abierto
        subprocess.run(["soffice", f"-env:UserInstallation=file://{tmp}/perfil", "--headless", "--convert-to", "odp",
                        "--outdir", tmp, str(SALIDA)], capture_output=True, timeout=300)
        nuevo = pathlib.Path(tmp)/odp.name
        if not nuevo.exists():
            sys.exit(f"FALLO  no se ha generado {odp.name} (¿está instalado LibreOffice?)")
        shutil.copyfile(nuevo, odp)
    print(f"OK     {odp.name}")


if __name__ == "__main__":
    main()

#!/bin/sh
# Exporta los .org del Tema 8.  Uso: sh T8_exporta.sh [ficheros.org]
# - Ficha y guía: PDF.
# - Presentación: PDF para alumnos (sin notas) y T8_presentacion_notas.pdf para el
#   profesor (notas del orador en una segunda pantalla, a la derecha).
# La versión editable (pptx y odp) sale de T8_editable.sh; la de imprimir las notas, de
# T8_imprime_notas.sh, que usa T8_presentacion.tex: por eso ese .tex no se borra.
# Las figuras se generan antes con T8_figuras.sh.
# Avisa y termina con error si algún fichero no se genera o queda sin actualizar.
cd "$(dirname "$0")" || exit 1
[ $# -eq 0 ] && set -- T8_ficha_cuaderno.org T8_guia_profesor.org T8_presentacion.org
fallos=0
comprueba() {  # comprueba fichero marca salida
  if [ -f "$1" ] && [ "$1" -nt "$2" ]; then
    echo "OK     $1"
  else
    echo "FALLO  $1 no se ha generado. Salida:"; echo "$3" | tail -25; fallos=1
  fi
}
for f in "$@"; do
  case $f in *presentacion*) fun=org-beamer-export-to-pdf ;; *) fun=org-latex-export-to-pdf ;; esac
  base="${f%.org}"; marca=$(mktemp)
  log=$(emacs --batch --eval "(progn (require 'org) (require 'ox-beamer) (setq org-confirm-babel-evaluate nil))" \
        "$f" -f "$fun" 2>&1)
  comprueba "$base.pdf" "$marca" "$log"
  echo "$log" | grep -iE "produced with errors|undefined|unresolved" | sed 's/^/       /'
  case $f in *presentacion*)
    # Versión del profesor, con las notas del orador
    log=""
    for i in 1 2; do
      log=$(pdflatex -interaction=nonstopmode -jobname="${base}_notas" \
            "\\def\\connotas{}\\input{$base.tex}" 2>&1)
    done
    comprueba "${base}_notas.pdf" "$marca" "$log"
    echo "$log" | grep "NOTA LARGA" | sed 's/^/       /'   # notas que no caben ni a 6 pt
    for e in aux log nav out snm toc vrb; do rm -f "${base}_notas.$e"; done
    rm -f "${base}"_notas.*.vrb ;;
  esac
  # Limpieza: copias de seguridad y .tex intermedios (si algo ha fallado, el .tex se conserva)
  rm -f "$base.tex~"
  case $f in *presentacion*) ;; *) [ "$base.pdf" -nt "$marca" ] && rm -f "$base.tex" ;; esac
  rm -f "$marca"
done
exit $fallos

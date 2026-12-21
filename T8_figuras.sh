#!/bin/sh
# Compila las figuras TikZ (g/tikz/fig_*.tex); los flujos comparten g/tikz/T8_flujo.tex.
# Deja en g/ cada figura en PDF (para beamer) y en PNG (para la copia PowerPoint).
# Las curvas del levamisol (g/fig_colon_km*, fig_colon_tasas) salen de T8_figuras_colon.R.
# Uso: sh T8_figuras.sh [nombres sin extensión, p. ej. fig_causalidad]
cd "$(dirname "$0")" || exit 1
raiz=$(pwd); tmp=$(mktemp -d); fallos=0
if [ $# -eq 0 ]; then
  set -- $(cd g/tikz && ls fig_*.tex | sed 's/\.tex$//')
fi
for n in "$@"; do
  if TEXINPUTS="$raiz/g/tikz:" pdflatex -interaction=nonstopmode -halt-on-error \
       -output-directory="$tmp" "$raiz/g/tikz/$n.tex" >"$tmp/$n.salida" 2>&1; then
    cp "$tmp/$n.pdf" "g/$n.pdf"
    pdftocairo -png -r 250 -singlefile "g/$n.pdf" "g/$n"
    echo "OK     g/$n.pdf"
  else
    echo "FALLO  g/$n.pdf:"; grep -A3 '^!' "$tmp/$n.log" | head -12; fallos=1
  fi
done
# La captura del artículo (g/Levo_title.png) no se distribuye; si falta, se dibuja una ficha con sus datos
if [ ! -f g/Levo_title.png ]; then
  if TEXINPUTS="$raiz/g/tikz:" pdflatex -interaction=nonstopmode -halt-on-error \
       -output-directory="$tmp" "$raiz/g/tikz/Levo_title.tex" >/dev/null 2>&1; then
    pdftocairo -png -r 300 -singlefile "$tmp/Levo_title.pdf" g/Levo_title
    echo "OK     g/Levo_title.png (ficha del artículo)"
  else
    echo "FALLO  g/Levo_title.png"; fallos=1
  fi
fi
rm -rf "$tmp"
exit $fallos

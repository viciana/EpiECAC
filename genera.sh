#!/bin/sh
# Genera todo el material a partir de las fuentes: figuras, PDF y versión editable.
# Uso: sh genera.sh            (la primera vez tarda uno o dos minutos y necesita internet)
#      sh genera.sh --rapido   (sin la versión editable en pptx y odp)
cd "$(dirname "$0")" || exit 1
falta=
for p in pdflatex emacs Rscript pdftocairo; do command -v $p >/dev/null || falta="$falta $p"; done
[ "$1" = --rapido ] || for p in python3 soffice; do command -v $p >/dev/null || falta="$falta $p"; done
if [ -n "$falta" ]; then echo "Faltan programas:$falta. Mira el apartado «Requisitos» de README.md"; exit 1; fi
fallo() { echo "Interrumpido: $1"; exit 1; }

echo "1. Figuras";  sh T8_figuras.sh || fallo "figuras TikZ"
Rscript --vanilla T8_figuras_colon.R || fallo "curvas de supervivencia (¿está el paquete survival de R?)"
echo "2. PDF";      sh T8_exporta.sh || fallo "exportación a PDF"
[ "$1" = --rapido ] && exit 0
echo "3. Versión editable"
if [ -f T8_presentacion_editable.pptx ] || [ -f T8_presentacion_editable.odp ]; then
  echo "       Ya existe y no se rehace, por si está retocada a mano. Para rehacerla: sh T8_editable.sh --sobrescribir"
else
  sh T8_editable.sh || fallo "versión editable"
fi

#!/bin/sh
# Prepara las notas del orador para imprimir: A4 apaisado, dos páginas por hoja, una debajo de otra.
# Uso: sh T8_imprime_notas.sh [-b] [-p páginas] [-e escala] [-o salida.pdf] [entrada.pdf]
#   -b           notas con fondo blanco, para ahorrar tóner (recompila T8_presentacion.tex)
#   -p 2-62      solo esas páginas (también 2-24,43-62); sin -p, todas
#   -e 0.94      escala: 1 llena la hoja; bájala si la impresora corta los bordes
#   -o salida    por defecto, <entrada>_A4.pdf
# Ejemplo, sin portada ni anexo y con fondo blanco:  sh T8_imprime_notas.sh -b -p 2-62
# A doble cara:  lp -o media=A4 -o sides=two-sided-short-edge <salida>   (se pasa como un libro)
#                con two-sided-long-edge se pasa hacia arriba, como un calendario
cd "$(dirname "$0")" || exit 1
blanco=0; paginas=-; escala=0.94; salida=
while getopts bp:e:o:h op; do
  case $op in
    b) blanco=1 ;; p) paginas=$OPTARG ;; e) escala=$OPTARG ;; o) salida=$OPTARG ;;
    *) sed -n '2,11s/^# \{0,1\}//p' "$0"; exit 1 ;;
  esac
done
shift $((OPTIND - 1))
entrada=${1:-T8_presentacion_notas.pdf}
[ -n "$salida" ] || salida="$(basename "$entrada" .pdf)_A4.pdf"
command -v pdfjam >/dev/null || { echo "Falta pdfjam: sudo apt install texlive-extra-utils"; exit 1; }
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

if [ $blanco -eq 1 ]; then
  [ $# -eq 0 ] || { echo "-b solo vale para las notas de T8_presentacion: no des fichero de entrada"; exit 1; }
  [ -f T8_presentacion.tex ] && [ ! T8_presentacion.org -nt T8_presentacion.tex ] ||
    { echo "T8_presentacion.tex no está al día: ejecuta antes  sh T8_exporta.sh T8_presentacion.org"; exit 1; }
  for i in 1 2; do
    pdflatex -interaction=nonstopmode -output-directory="$tmp" -jobname=notas \
      '\def\connotas{}\def\notasblancas{}\input{T8_presentacion.tex}' >"$tmp/salida.txt" 2>&1
  done
  entrada="$tmp/notas.pdf"
  [ -f "$entrada" ] || { echo "No se han podido compilar las notas:"; tail -20 "$tmp/salida.txt"; exit 1; }
fi
[ -f "$entrada" ] || { echo "No existe $entrada"; exit 1; }

# --nup 1x2: una columna y dos filas; --delta: hueco entre las dos; --frame: recuadro fino
if pdfjam --quiet --a4paper --landscape --nup 1x2 --scale "$escala" --delta '0mm 3mm' --frame true \
     --outfile "$salida" -- "$entrada" "$paginas"; then
  echo "OK     $salida: $(pdfinfo "$salida" | awk '/^Pages/{print $2}') caras A4"
else
  echo "FALLO  no se ha generado $salida"; exit 1
fi

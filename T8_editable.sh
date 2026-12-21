#!/bin/sh
# Versión editable de la presentación: T8_presentacion_editable.pptx y .odp
# Uso: sh T8_editable.sh [--sobrescribir]     (detalles, en T8_editable.py)
# La primera vez instala python-pptx en .venv_pptx, dentro del proyecto (necesita internet).
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv_pptx/bin/python ]; then
  echo "Preparando python-pptx (solo la primera vez)..."
  { python3 -m venv .venv_pptx && .venv_pptx/bin/pip -q install python-pptx; } ||
    { echo "No se ha podido instalar. En Debian hace falta: sudo apt install python3-venv"; rm -rf .venv_pptx; exit 1; }
fi
exec .venv_pptx/bin/python T8_editable.py "$@"

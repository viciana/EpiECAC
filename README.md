# Estudios experimentales: ensayos clínicos aleatorizados

Material para un seminario práctico de 3 horas (con una versión de 2) de Epidemiología e Investigación
en Salud, en el Grado en Medicina. Incluye la presentación, una ficha con plantillas para el alumnado
y una guía para el profesorado que no ha preparado el material.

El seminario trabaja dos ejemplos:

1. **Ensayo de Córdoba (simulación):** falta de adherencia y pérdidas de seguimiento; intención de tratar
   y por protocolo.
2. **Cáncer de colon tras resección quirúrgica (caso real):** censura, tasas por tramos, Kaplan-Meier y NNT.

Este repositorio contiene **solo las fuentes**. Los PDF y la versión editable se generan con un script.

> **Atención:** la guía y las notas del orador contienen las soluciones de los ejercicios.

## Cómo generar el material

```sh
sh genera.sh
```

| Fichero que se obtiene | Para qué |
|---|---|
| `T8_presentacion.pdf` | Presentación para proyectar (67 diapositivas) |
| `T8_presentacion_notas.pdf` | La misma, con las notas del orador a la derecha |
| `T8_ficha_cuaderno.pdf` | Ficha del alumno: enunciados y plantillas (4 páginas) |
| `T8_guia_profesor.pdf` | Guía del profesor (11 páginas) |
| `T8_presentacion_editable.pptx`, `.odp` | Versión editable, para PowerPoint y LibreOffice |

Para imprimir las notas, dos por hoja en A4 apaisado y con fondo blanco:

```sh
sh T8_imprime_notas.sh -b
```

## Requisitos

Probado en Debian 12. En Debian o Ubuntu:

```sh
sudo apt install emacs-nox texlive-latex-extra texlive-pictures texlive-fonts-recommended \
     texlive-lang-spanish texlive-extra-utils r-base-core r-cran-survival poppler-utils \
     fonts-texgyre python3-venv libreoffice-impress
```

La versión editable usa `python-pptx`, que `T8_editable.sh` instala la primera vez en `.venv_pptx`, dentro
de esta carpeta.

## Qué hay en cada fichero

| Fuente | Contenido |
|---|---|
| `T8_presentacion.org` | Diapositivas y notas del orador (bloques `notes`) |
| `T8_ficha_cuaderno.org` | Ficha del alumno |
| `T8_guia_profesor.org` | Guía del profesor |
| `T8_tablas.tex` | Estilo de las tablas y plantillas de los ejercicios, comunes a los tres documentos |
| `T8_notas.tex` | Notas de las portadillas y ajuste automático del tamaño de las notas |
| `myconfbeamer.org` | Configuración de Beamer |
| `g/tikz/` | Figuras en TikZ |
| `T8_figuras_colon.R` | Curvas de supervivencia y tasas |
| `T8_comprueba.R`, `T8_comprueba_colon.R` | Recalculan todas las cifras de los ejercicios |

## Si quieres modificar algo

- Cambia el `.org` correspondiente y ejecuta `sh T8_exporta.sh T8_presentacion.org` (o la ficha o la guía).
- La guía y las notas citan las diapositivas por su número (D30, D57...). Si añades o quitas alguna,
  hay que actualizarlas.
- Si cambias una cifra, comprueba que cuadra: `Rscript T8_comprueba.R` y `Rscript T8_comprueba_colon.R`.
- Si una nota no cabe en su página, `T8_exporta.sh` avisa con «NOTA LARGA».

## Datos y fuentes

- Ejemplo 1: datos simulados para el seminario.
- Ejemplo 2: datos `colon` del paquete [`survival`](https://cran.r-project.org/package=survival) de R.
  Ensayo original: Moertel CG et al. *N Engl J Med* 1990;322:352-8
  ([doi:10.1056/NEJM199002083220602](https://doi.org/10.1056/NEJM199002083220602)). Informe final: *Ann Intern Med*
  1995;122:321-6.
- La diapositiva «El artículo» muestra una ficha con sus datos. La captura de la primera página no se
  distribuye por derechos de autor: si tienes acceso, guárdala como `g/Levo_title.png` y vuelve a
  generar los PDF.
- Diagrama de flujo adaptado de [CONSORT 2025](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11995449/).

## Licencia

[GNU General Public License v3.0](LICENSE).

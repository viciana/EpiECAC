## T8. Estudios experimentales: comprueba las cifras de la ficha, la guía
## y la presentación.
## Uso:  Rscript --vanilla T8_comprueba.R
## Las del levamisol están en T8_comprueba_colon.R.

medidas <- function(a, n1, b, n0, txt) {
  R1 <- a/n1; R0 <- b/n0; RR <- R1/R0; RRA <- R0 - R1
  eeRR  <- sqrt(1/a - 1/n1 + 1/b - 1/n0)
  eeRRA <- sqrt(R1*(1-R1)/n1 + R0*(1-R0)/n0)
  cat(sprintf("\n%s: %d/%d frente a %d/%d\n", txt, a, n1, b, n0))
  cat(sprintf("  R1=%.1f%%  R0=%.1f%%\n", 100*R1, 100*R0))
  cat(sprintf("  RR=%.2f (IC95%% %.2f-%.2f)  RRR=%.1f%%\n", RR,
              RR*exp(-1.96*eeRR), RR*exp(1.96*eeRR), 100*(1-RR)))
  cat(sprintf("  RRA=%.1f puntos (IC95%% %.1f a %.1f)  NNT=%.1f\n", 100*RRA,
              100*(RRA-1.96*eeRRA), 100*(RRA+1.96*eeRRA), 1/RRA))
}

cat("=== Ejercicio 1.1. Ensayo ideal ===")
medidas(50, 500, 100, 500, "CardioProtectX")
l1 <- 50/475; l0 <- 100/450      # fallecidos: medio año de promedio
cat(sprintf("  PT: 475 y 450.  Tasas por 100 p-a: %.1f y %.1f.  RR_lambda=%.2f\n", 100*l1, 100*l0, l1/l0))
cat(sprintf("  V1=%.3f  V0=%.3f  OR=%.2f\n", 50/450, 100/400, (50/450)/(100/400)))

## Ejercicios 1.2 y 1.3. Regla de la simulación: cada paciente tiene el riesgo del
## tratamiento que RECIBE (20 % control, 10 % tratamiento). Las pérdidas siguen con el
## tratamiento asignado, se reparten por igual a lo largo del año (medio año de
## promedio) y no dependen del pronóstico. Muertes = riesgo * (personas - pérdidas/2).
riesgo <- c(`0` = .20, `1` = .10)
escenario <- function(n00, n01, C0, n10, n11, C1) {
  muertes <- function(n, C, t) riesgo[[t]] * (n + C - C/2)
  d <- data.frame(itinerario = c("n00", "n01", "C0", "n11", "n10", "C1"),
                  rama = c(0, 0, 0, 1, 1, 1), recibe = c(0, 1, 0, 1, 0, 1),
                  personas = c(n00, n01, C0, n11, n10, C1),
                  mueren = c(muertes(n00, C0, "0"), muertes(n01, 0, "1"), 0,
                             muertes(n11, C1, "1"), muertes(n10, 0, "0"), 0))
  perdida <- d$itinerario %in% c("C0", "C1")
  stopifnot(all(abs(d$mueren - round(d$mueren)) < 1e-9))       # cifras enteras
  d$sobreviven <- ifelse(perdida, 0, d$personas - d$mueren)
  d$PT <- d$sobreviven + (d$personas - d$sobreviven)/2
  d
}
efecto <- function(R1, R0, txt)
  cat(sprintf("  %-22s R1=%5.1f%%  R0=%5.1f%%  RR=%.2f  RRA=%5.1f  NNT=%.1f\n", txt,
              100*R1, 100*R0, R1/R0, 100*(R0 - R1), 1/(R0 - R1)))
analiza <- function(d) {
  print(transform(d, mueren = ifelse(itinerario %in% c("C0", "C1"), NA, mueren),
                  sobreviven = ifelse(itinerario %in% c("C0", "C1"), NA, sobreviven)), row.names = FALSE)
  efecto(sum(d$mueren[d$rama == 1])/500, sum(d$mueren[d$rama == 0])/500, "Ingenuo")
  porTasas <- function(s1, s0, txt) {
    l <- sapply(list(s1, s0), function(s) sum(d$mueren[s])/sum(d$PT[s]))
    cat(sprintf("  %-22s muertes %g y %g; PT %g y %g; tasas por 100 p-a %.1f y %.1f; RR_lambda=%.2f\n", txt,
                sum(d$mueren[s1]), sum(d$mueren[s0]), sum(d$PT[s1]), sum(d$PT[s0]), 100*l[1], 100*l[2], l[1]/l[2]))
    efecto(1 - exp(-l[1]), 1 - exp(-l[2]), "")
  }
  porTasas(d$rama == 1, d$rama == 0, "ITT")
  porTasas(d$rama == 1 & d$recibe == 1, d$rama == 0 & d$recibe == 0, "Por protocolo")
  porTasas(d$recibe == 1, d$recibe == 0, "Según lo recibido")
}
balanceado    <- escenario(n00 = 440, n01 = 20, C0 = 40, n10 =  20, n11 = 440, C1 =  40)
desbalanceado <- escenario(n00 = 470, n01 = 10, C0 = 20, n10 = 100, n11 = 300, C1 = 100)
cat("\n=== Ejercicio 1.2. Flujos balanceados ===\n");    analiza(balanceado)
cat("\n=== Ejercicio 1.3. Flujos desbalanceados ===\n"); analiza(desbalanceado)
cat("  Sin pérdidas, la ITT daría (verdad de la simulación):\n")
efecto((20*.2 + 480*.1)/500,  (480*.2 + 20*.1)/500, "balanceado")
efecto((100*.2 + 400*.1)/500, (490*.2 + 10*.1)/500, "desbalanceado")

cat("\n=== Anexo. Qué hacer con las pérdidas (caso desbalanceado, ITT) ===\n")
efecto(55/500, 117/500, "Mejor caso")     # mueren las 20 pérdidas de G0, ninguna de G1
efecto(155/500, 97/500, "Peor caso")      # mueren las 100 pérdidas de G1, ninguna de G0
## Imputación: al perdido a mitad de año le queda medio año de riesgo.
resto <- function(R) (R/2)/(1 - R/2)
cat(sprintf("  Riesgo en el medio año restante: control %.1f%%, tratado %.1f%%; muertes imputadas %.1f y %.1f\n",
            100*resto(.2), 100*resto(.1), 20*resto(.2), 100*resto(.1)))
efecto((55 + 5)/500, (97 + 2)/500, "Imputado")

## Comprobación con una simulación paciente a paciente (tasa constante en el año)
set.seed(8); N <- 2e6
sim <- function(pC, pCambia, rama) {
  cambia <- runif(N) < pCambia; recibe <- ifelse(cambia, 1 - rama, rama)
  muerte <- rexp(N, -log(1 - riesgo[as.character(recibe)]))
  cens <- ifelse(!cambia & runif(N) < pC/(1 - pCambia), runif(N), 1)
  list(d = muerte < cens, pt = pmin(muerte, cens), ad = !cambia)
}
s0 <- sim(.02, .02, 0); s1 <- sim(.20, .20, 1)     # parecido al desbalanceado
R <- function(l) 1 - exp(-l)
cat("\n=== Simulación paciente a paciente (2 millones por rama), desbalanceado ===\n")
efecto(mean(s1$d), mean(s0$d), "Ingenuo")
efecto(R(sum(s1$d)/sum(s1$pt)), R(sum(s0$d)/sum(s0$pt)), "ITT")
efecto(R(sum(s1$d[s1$ad])/sum(s1$pt[s1$ad])), R(sum(s0$d[s0$ad])/sum(s0$pt[s0$ad])), "Por protocolo")

cat("\n=== Ejercicio 1.4. Cambian de rama sobre todo los más graves ===\n")
## En cada rama, 100 graves (riesgo 60 % sin tratar) y 400 no graves (10 %); el fármaco
## reduce el riesgo a la mitad en todos.  Mismos cambios que en el 1.3, sin pérdidas.
g <- data.frame(grupo = c("n11", "n10", "n00", "n01"), rama = c(1, 1, 0, 0), T = c(1, 0, 0, 1),
                graves = c(40, 60, 90, 10), leves = c(360, 40, 400, 0))
g <- transform(g, personas = graves + leves, m.graves = graves*.6/(1 + T), m.leves = leves*.1/(1 + T))
g <- transform(g, mueren = m.graves + m.leves, pct.graves = round(100*graves/personas), riesgo = round(100*(m.graves + m.leves)/personas, 1))
print(g, row.names = FALSE)
stopifnot(tapply(g$personas, g$rama, sum) == 500, tapply(g$graves, g$rama, sum) == 100, g$mueren == round(g$mueren))
r <- function(f) sum(g$mueren[f])/sum(g$personas[f])
efecto(r(g$rama == 1), r(g$rama == 0), "ITT")
efecto(r(g$grupo == "n11"), r(g$grupo == "n00"), "Por protocolo")
efecto(r(g$T == 1), r(g$T == 0), "Según lo recibido")
cat("  PP por gravedad, RR: graves", with(g, (m.graves/graves)[1]/(m.graves/graves)[3]), "; no graves", with(g, (m.leves/leves)[1]/(m.leves/leves)[3]), "\n")

## Ejemplo 2 (levamisol): sus cifras se comprueban en T8_comprueba_colon.R
cat(sprintf("\n=== Notas del levamisol (artículo de 1990) ===\n  Dejan el tratamiento: Lev+5-FU 136/457=%.0f%%; Lev 24/310=%.0f%%\n",
            100*136/457, 100*24/310))

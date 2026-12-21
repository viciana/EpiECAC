## T8. Ejemplo 2 (levamisol): comprueba todas sus cifras.
## Uso:  Rscript --vanilla T8_comprueba_colon.R
## Datos: survival::colon (fallecimientos, etype == 2; 929 pacientes en estadio C). Tiempo en semanas.
library(survival)
anual <- 52
d <- subset(survival::colon, etype == 2); d$sem <- d$time/7
sf <- survfit(Surv(sem, status) ~ rx, d); ramas <- levels(d$rx)
S <- function(a, f = sf) summary(f, times = a*anual, extend = TRUE)$surv
co <- function(x, k = 1) formatC(x, format = "f", digits = k)
stopifnot(nrow(d) == 929, table(d$rx) == c(315, 310, 304), tapply(d$status, d$rx, sum) == c(168, 161, 123))

cat("=== Seguimiento ===\n")
cen <- d$sem[d$status == 0]
cat(sprintf("  Vivos: %d; seguimiento más corto y más largo de un vivo: %.0f y %.0f semanas\n", length(cen), min(cen), max(cen)))
cat(sprintf("  Censurados antes de 4, 5 y 7 años: %d, %d y %d de 929\n", sum(cen < 4*anual), sum(cen < 5*anual), sum(cen < 7*anual)))
cat("  Mediana de seguimiento de los vivos, años:", co(median(cen)/anual), "\n")

cat("\n=== Datos: seis primeros identificadores ===\n")
print(d[order(d$id), c("id", "rx", "time", "sem", "status")][1:8, ], row.names = FALSE, digits = 4)

cat("\n=== Características al inicio (%) y supervivencia a 5 años ===\n")
rasgos <- list(Hombres = d$sex == 1, "Más de 4 ganglios" = d$node4 == 1, "Bien diferenciado" = d$differ == 1,
               "Pobremente diferenciado" = d$differ == 3,
               "Invade estructuras vecinas" = d$extent == 4)
cat("  Edad mediana:", tapply(d$age, d$rx, median), "\n")
for (n in names(rasgos)) { x <- rasgos[[n]]
  cat(sprintf("  %-27s %s | vivos sí %.0f, no %.0f\n", n, paste(co(100*tapply(x, d$rx, mean, na.rm = TRUE), 0), collapse = " "),
              100*S(5, survfit(Surv(sem, status) ~ 1, d, subset = which(x))), 100*S(5, survfit(Surv(sem, status) ~ 1, d, subset = which(!x))))) }

cat("  Sin dato de diferenciación (fuera del porcentaje):", sum(is.na(d$differ)), "\n")

cat("\n=== 2.1. Contar o excluir a los censurados ===\n")
for (a in c(5, 7)) { H <- a*anual; cat("  A", a, "años\n"); r <- NULL
  for (i in 1:3) { x <- d[d$rx == ramas[i], ]
    m <- sum(x$status == 1 & x$sem <= H); c0 <- sum(x$status == 0 & x$sem < H); v <- nrow(x) - m - c0
    r <- rbind(r, c(m/nrow(x), m/(m + v), 1 - S(a)[i]))
    cat(sprintf("   %-8s n=%d mueren=%d censurados=%d vivos=%d | a) %.1f b) %.1f KM %.1f | todos mueren %.0f\n",
                ramas[i], nrow(x), m, c0, v, 100*m/nrow(x), 100*m/(m + v), 100*(1 - S(a)[i]), 100*(m + c0)/nrow(x))) }
  cat("   RR Lev+5-FU: a)", co(r[3, 1]/r[1, 1], 2), " b)", co(r[3, 2]/r[1, 2], 2), " KM", co(r[3, 3]/r[1, 3], 2), "\n") }

cat("\n=== 2.2. Tasas por año de seguimiento ===\n")
sp <- survSplit(Surv(sem, status) ~ rx + id, d, cut = (1:7)*anual, episode = "ano"); sp$pt <- (sp$sem - sp$tstart)/anual
D <- xtabs(status ~ ano + rx, sp); P <- xtabs(pt ~ ano + rx, sp); L <- D/P; tot <- colSums(D)/colSums(P)
print(cbind(D, round(P), round(100*L, 1))); cat("  Total:", colSums(D), round(colSums(P)), co(100*tot), "\n")
cat("  RR_lambda global:", co(tot/tot[1], 2), "\n")
for (a in c(3, 5)) { suma <- colSums(round(100*L[1:a, ], 1))
  cat(sprintf("  %d años: suma de tasas %s | por tramos S=%s | tasa única S=%s | KM S=%s\n", a, paste(co(suma), collapse = " "),
      paste(co(100*exp(-suma/100)), collapse = " "), paste(co(100*exp(-round(100*tot, 1)/100*a)), collapse = " "), paste(co(100*S(a)), collapse = " "))) }
R5 <- 1 - exp(-colSums(L[1:5, ])); cat("  Por tramos, 5 años, RR:", co(R5/R5[1], 2), "\n")

cat("\n=== Ampliación de la curva: grupo control ===\n")
o <- d[d$rx == "Obs", ]; k <- survfit(Surv(sem, status) ~ 1, o)
k <- data.frame(sem = k$time, seguimiento = k$n.risk, mueren = k$n.event, censuras = k$n.censor, S = round(100*k$surv, 2))
print(subset(k, sem <= 26 & mueren > 0), row.names = FALSE); cat("  Censuras hasta la semana 26:", sum(k$censuras[k$sem <= 26]), "\n")
print(subset(k, sem >= 264 & sem <= 272), row.names = FALSE); print(subset(k, sem > 360 & mueren > 0), row.names = FALSE)

cat("\n=== 2.3. Leer la curva ===\n")
for (a in c(3, 5, 7)) { s <- S(a); s2 <- round(s, 2)
  for (v in list(s, s2)) { R <- 1 - v; l <- -log(v)/a
    cat(sprintf("  %d años S=%s | RR=%s RRR=%.0f%% RRA=%s NNT=%s | tasa media %s RRl=%s\n", a, paste(co(100*v), collapse = " "),
        paste(co(R[2:3]/R[1], 2), collapse = " "), 100*(1 - R[3]/R[1]), paste(co(100*(R[1] - R[2:3])), collapse = " "),
        paste(co(1/(R[1] - R[2:3])), collapse = " "), paste(co(100*l), collapse = " "), paste(co(l[2:3]/l[1], 2), collapse = " "))) } }
q <- quantile(sf, .5)$quantile; cat("  Medianas, semanas:", co(q), "; años:", co(q/anual), "\n")
cx <- summary(coxph(Surv(sem, status) ~ rx, d))$conf.int; print(round(cx[, c(1, 3, 4)], 2))
ic <- summary(sf, times = 5*anual); cat("  IC 95 % de S(5):", paste0(co(100*ic$lower), "-", co(100*ic$upper)), "\n")
ic <- summary(sf, times = 8*anual); cat("  IC 95 % de S(8):", paste0(co(100*ic$lower), "-", co(100*ic$upper)), "\n")
